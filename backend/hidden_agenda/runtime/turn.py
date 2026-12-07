"""Runs the tick loop, the only code that advances game time and drives event commits (docs/02 §7).

Game time moves in fixed ticks (`rules.tick_min` minutes) and only when the player acts. In one tick
the clock moves, the actors' proposed actions resolve in band order (each is validated, then
executed), perception runs on every committed event, and then the minds steps update what
characters believe (assertions, inference, memories), followed by commitments, relationships,
objectives and the Storyteller. An attack on the player pauses the tick until the player reacts.
"""

import asyncio
import math
from typing import cast

from hidden_agenda.core.models import (
    ActionParams,
    EndReason,
    PendingReaction,
    Proposal,
    ReactionAction,
)
from hidden_agenda.epistemics.beliefs import apply_assertions
from hidden_agenda.epistemics.inference import run_inference
from hidden_agenda.epistemics.models import (
    AssertionAdded,
    LogFact,
    MemoryAdded,
    MindChange,
    MindsInput,
    RecordSeenAdded,
)
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.objectives.resolution import resolve_objectives
from hidden_agenda.runtime.cognition import TickPlan, new_intention, plan_tick
from hidden_agenda.runtime.committing import commit, commit_perceived, system_event
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import culprit_cap
from hidden_agenda.runtime.exchange import heard_records, render_exchange_prose
from hidden_agenda.runtime.ids import next_id
from hidden_agenda.runtime.memory import memory_changes, reflection_changes
from hidden_agenda.runtime.models import AdvanceOptions, TickResult
from hidden_agenda.runtime.plea import pleaded
from hidden_agenda.runtime.storyteller import fire_queued, hold_step, post_tick_step
from hidden_agenda.runtime.views import build_known_world, perceived_events
from hidden_agenda.scenario.anomalies import ANOMALIES
from hidden_agenda.sim.derived import door_between, human_id, meeting_present
from hidden_agenda.sim.meeting import meeting_step
from hidden_agenda.sim.models import (
    ActorActivity,
    AttackCooldown,
    ChannelsSet,
    CommitmentChanged,
    ConversationProseSet,
    CooldownSet,
    Event,
    Favour,
    FavourChanged,
    IntentionSet,
    LeverageChanged,
    MeetingChanged,
    ObjectiveChanged,
    PausedTick,
    Perception,
    PlayerChannels,
    ReactionChanged,
    StateChange,
    TickPaused,
    ValidationResult,
)
from hidden_agenda.sim.rules.common import PENDING_EVENT, Pending
from hidden_agenda.sim.rules.legal import is_offered
from hidden_agenda.sim.rules.validate import (
    STARTED_SUFFIX,
    execute,
    failure_event,
    finishes_activity,
    validate,
)
from hidden_agenda.sim.tick import (
    BANDS,
    boarding_changes,
    clock_step,
    due_activities,
    resolution_order,
)
from hidden_agenda.sim.truth_source import TruthSource
from hidden_agenda.social.commitments import evaluate_commitments
from hidden_agenda.social.leverage import new_leverage
from hidden_agenda.social.relationships import apply_relationship_rules

GONE_STATUSES = {"dead", "departed"}
BOARD_TYPE = "board"
FAVOUR_EARNING = "promise"
COMMAND_TYPE = "command"
RUN_ENDED_TYPE = "run_ended"
MEETING_EXTRA_TICKS = 4
REACT_DEF = "react"
MEMORIES_TYPE = "memories_added"
REFLECTION_TYPE = "reflection"
INTERRUPTED_TYPE = "action_interrupted"
STATION_AUDIO = "@station_audio"
MOVE_DEF = "move"
PROSE_TYPE = "conversation_prose"
VOTE_OVERRIDE_TYPE = "vote_override"
REACTION_STOPPED = "the target got away"
HELP_ARRIVED = "help arrived"
MEETING_ANSWERS = {
    "nominate": {"nominate", "no_confidence", "pass_turn", "address_room", "veto", "adjourn"},
    "vote": {"vote", "pass_turn"},
    "address": {"address_room", "pass_turn"},
}


async def overheard_prose(ctx: RunContext, gateway: Gateway, events: list[Event]) -> None:
    """Writes and commits the spoken prose of each NPC-to-NPC exchange among `events` that the player heard live."""
    for event, record in heard_records(ctx, events):
        prose = await render_exchange_prose(ctx, gateway, record)
        system_event(ctx, PROSE_TYPE, [ConversationProseSet(record_id=record.id, prose=prose)], [event.id])


def run_proposal(ctx: RunContext, proposal: Proposal) -> list[Event]:
    """Validates and executes one proposal, commits its events and runs perception on each.

    A proposal the actor would not have been offered (judged from its own knowledge) fails, unless it
    completes an action already in progress. A failed proposal commits a failure event. The proposal
    gets an `action:` id first if it has none.
    """
    if proposal.id is None:
        proposal = proposal.model_copy(update={"id": next_id(ctx.runtime.counters, "action")})
    action_span = ctx.tracer.start_span(
        ctx.active_trace,
        f"action:{proposal.def_id}",
        as_type="tool",
        parent=ctx.active_tick_span,
        attributes={
            "ha.actor": proposal.actor,
            "ha.action_def": proposal.def_id,
            "ha.params": proposal.params.model_dump(mode="json"),
            "ha.source": proposal.source,
        },
    )
    rules = ctx.rules()
    known = build_known_world(ctx.state, proposal.actor, ctx.incident)
    if finishes_activity(rules, proposal) or is_offered(rules, proposal, known):
        result = validate(rules, proposal)
    else:
        result = ValidationResult(ok=False, reason="not offered")
    events = execute(rules, proposal) if result.ok else [failure_event(rules, proposal, result)]
    committed = commit_perceived(ctx, events)
    ctx.tracer.end_span(
        action_span,
        output={
            "ha.validation": {"ok": result.ok, "reason": result.reason},
            "ha.event_ids": [event.id for event in committed],
        },
        attributes={
            "ha.validation_ok": result.ok,
            "ha.validation_reason": result.reason,
            "ha.event_ids": [event.id for event in committed],
        },
    )
    if committed:
        events_span = ctx.tracer.start_span(
            ctx.active_trace,
            "events.commit",
            as_type="event",
            parent=action_span,
            attributes={
                "ha.event_ids": [event.id for event in committed],
                "ha.causes": sorted({cause for event in committed for cause in event.causes}),
                "ha.intent_ids": [event.intent_id for event in committed if event.intent_id is not None],
            },
        )
        ctx.tracer.end_span(events_span, output={"ha.event_ids": [event.id for event in committed]})
    return committed


def run_instant(ctx: RunContext, proposal: Proposal) -> list[Event]:
    """Runs an instant action without advancing time.

    Resolves an instant action (one that takes no game time) between ticks, without moving the clock
    or running the minds steps (docs/04 §11). It is caused by the latest event in the log.
    """
    causes = [ctx.events[-1].id] if ctx.events else []
    return run_proposal(ctx, proposal.model_copy(update={"causes": [*proposal.causes, *causes]}))


def minds_input(ctx: RunContext, tick_events: list[Event]) -> MindsInput:
    """Builds the input for the minds steps from this tick's events, without exposing the true world.

    It holds each living actor's `KnownWorld`, the events as each witness perceived them, and the
    log records each actor read this tick (with the subject replaced where the reader misread it).
    """
    state = ctx.state
    actors = [a for a in sorted(state.world.actors) if state.world.actors[a].status not in GONE_STATUSES]
    logs = {record.id: record for record in state.world.logs}
    records: dict[str, list[LogFact]] = {}
    changes = (change for event in tick_events for change in event.changes)
    for change in changes:
        if not isinstance(change, RecordSeenAdded) or change.seen.record_id not in logs:
            continue
        prop = logs[change.seen.record_id].prop
        prop = (
            prop.model_copy(update={"subject": change.seen.swapped_actor})
            if change.seen.swapped_actor is not None
            else prop
        )
        records.setdefault(change.actor, []).append(LogFact(record_id=change.seen.record_id, prop=prop))
    return MindsInput(
        t=state.world.t,
        events=perceived_events(tick_events, state.minds),
        minds=state.minds,
        known={a: build_known_world(state, a, ctx.incident) for a in actors},
        records_read=records,
        persuasion={a: state.world.actors[a].skills.persuasion for a in actors},
        culprit_cap=culprit_cap(ctx),
    )


def minds_step(ctx: RunContext, tick_events: list[Event]) -> list[Event]:
    """Runs the minds steps for this tick's events and commits one event for each step that changed something.

    The steps are: belief updates from what characters told each other (assertions), a
    `caught_lying` event for each lie a listener caught, rule-based inference, and new memories.

    Returns:
        The committed events, in order.
    """
    committed: list[Event] = []
    asserted = apply_assertions(minds_input(ctx, tick_events), ctx.tuning.belief)
    causes = [e.id for e in tick_events if any(isinstance(c, AssertionAdded) for c in e.changes)]
    if asserted.changes:
        committed.append(system_event(ctx, "beliefs_updated", list(asserted.changes), causes))
    for lie in asserted.caught:
        event = Event(
            id=PENDING_EVENT,
            t=ctx.state.world.t,
            type="caught_lying",
            actor=lie.speaker,
            targets=[lie.listener],
            causes=causes,
            perceived_by=[Perception(actor=lie.listener, channel="told")],
        )
        committed.append(commit(ctx, event))
    implicating = sorted(key for key, definition in ctx.content.item_properties.items() if definition.implicates)
    inferred: list[MindChange] = run_inference(
        minds_input(ctx, tick_events),
        ctx.content.inference_rules,
        implicating,
        ctx.tuning.belief,
        ctx.tuning.rules.tick_min,
    )
    if inferred:
        sources = [e.id for e in tick_events if e.perceived_by or e.changes]
        committed.append(system_event(ctx, "inference", list(inferred), sources))
    remembered = memory_changes(ctx, tick_events)
    if remembered:
        sources = sorted({c.memory.event_ids[0] for c in remembered if isinstance(c, MemoryAdded)})
        committed.append(system_event(ctx, MEMORIES_TYPE, remembered, sources))
    return committed


def social_step(ctx: RunContext, tick_events: list[Event], tick_id: str) -> list[Event]:
    """Runs the social steps for this tick and returns the events they committed.

    Evaluates open commitments (a kept promise earns the promiser a favour), finds new leverage
    (secrets one character can now use against another), then applies the relationship rules to
    everything perceived this tick.
    """
    committed: list[Event] = []
    for outcome in evaluate_commitments(ctx.state, tick_events, tick_id, ctx.player_id):
        commitment = outcome.commitment
        changes: list[StateChange] = [CommitmentChanged(commitment=commitment)]
        if commitment.status == "kept" and commitment.kind == FAVOUR_EARNING:
            favour = Favour(
                id=next_id(ctx.runtime.counters, "favour"),
                creditor=commitment.debtor,
                debtor=commitment.creditor,
            )
            changes.append(FavourChanged(favour=favour))
        event = Event(
            id=PENDING_EVENT,
            t=ctx.state.world.t,
            type=outcome.event_type,
            actor=commitment.debtor,
            targets=[commitment.creditor],
            causes=outcome.causes,
            changes=changes,
            perceived_by=[Perception(actor=a, channel="told") for a in outcome.perceived_by],
        )
        committed.append(commit(ctx, event))
    new_cards = new_leverage(ctx.state.world, ctx.state.minds, ctx.content.secrets)
    if new_cards:
        gained: list[StateChange] = [
            LeverageChanged(leverage=card.model_copy(update={"id": next_id(ctx.runtime.counters, "lev")}))
            for card in new_cards
        ]
        causes = sorted({e.id for e in tick_events if e.perceived_by or e.changes})
        committed.append(system_event(ctx, "leverage_gained", gained, causes))
    deltas = apply_relationship_rules(
        perceived_events([*tick_events, *committed], ctx.state.minds),
        ctx.content.relationship_rules,
    )
    if deltas:
        causes = sorted({e.id for e in [*tick_events, *committed] if e.perceived_by})
        committed.append(system_event(ctx, "relationships_updated", list(deltas), causes))
    return committed


def meeting_running(ctx: RunContext) -> bool:
    """Checks whether a meeting the player attends is past its assembly phase and not paused waiting for the player."""
    world = ctx.state.world
    meeting = world.meeting
    if meeting is None or meeting.phase in {"assembling", "ended"} or world.paused_tick is not None:
        return False
    return human_id(world) in meeting_present(world)


def objectives_step(ctx: RunContext, tick_id: str) -> bool:
    """Processes deadline boarding and objective end conditions.

    Boards the relief aircraft at the deadline, resolves objectives against the truth and ends the
    run when an end condition holds (docs/01 §3).

    When the run ends, objectives that only resolve at the end are settled too.

    Returns:
        True if the run ended this tick.
    """
    world = ctx.state.world
    if world.t >= world.deadline_t:
        system_event(ctx, BOARD_TYPE, boarding_changes(world), [tick_id])
    source = TruthSource(state=ctx.state, events=ctx.events)
    outcomes = resolve_objectives(source, ctx.content.objectives, ctx.player_id, at_end=False)
    reason = end_check(ctx, decisive=any(o.ends_run for o in outcomes))
    if reason is not None:
        resolved = {(o.actor, o.objective_id) for o in outcomes}
        final = resolve_objectives(source, ctx.content.objectives, ctx.player_id, at_end=True)
        outcomes += [o for o in final if (o.actor, o.objective_id) not in resolved]
    changes: list[StateChange] = [
        ObjectiveChanged(actor=o.actor, objective_id=o.objective_id, status=o.status, resolved_by_event=tick_id)
        for o in outcomes
    ]
    if changes:
        system_event(ctx, "objectives_resolved", changes, [tick_id])
    if reason is not None:
        system_event(ctx, RUN_ENDED_TYPE, [], [tick_id])
        ctx.runtime.ended = True
        ctx.runtime.end_reason = reason
    return reason is not None


def end_check(ctx: RunContext, decisive: bool) -> EndReason | None:
    """Returns the end condition that holds now, or None.

    Checked in order: the player's death, the deadline (player boarded or stranded), the player
    leaving early, a decisive objective resolving, and too few free NPCs left on the station.
    """
    world = ctx.state.world
    status = world.actors[ctx.player_id].status
    if status == "dead":
        return "you_died"
    if world.t >= world.deadline_t:
        return "deadline" if status == "departed" else "stranded"
    if status == "departed":
        return "player_departed"
    if decisive:
        return "decisive_objective"
    free = [a for a in world.actors.values() if a.id != ctx.player_id and a.status == "free"]
    return "station_collapse" if len(free) < ctx.tuning.rules.min_free_npcs else None


def commit_intentions(ctx: RunContext, plan: TickPlan, tick_id: str) -> dict[str, str | None]:
    """Commits the plan's reflections, vote overrides and intention changes as events.

    Returns:
        Each actor's current intention id, or None where its intention has expired. Events the
        actor causes this tick record that id as their `intent_id`.
    """
    world = ctx.state.world
    ttl = ctx.tuning.cognition.intention_ttl_min
    for note in plan.reflections:
        changes = reflection_changes(ctx, note.actor, note.reflection, note.memories)
        if changes:
            system_event(ctx, REFLECTION_TYPE, changes, [tick_id])
    meeting = world.meeting
    if plan.votes and meeting is not None and meeting.current is not None:
        overrides = meeting.current.overrides | {v.voter: v.yes for v in plan.votes}
        current = meeting.current.model_copy(update={"overrides": overrides})
        system_event(
            ctx,
            VOTE_OVERRIDE_TYPE,
            [MeetingChanged(meeting=meeting.model_copy(update={"current": current}))],
            [tick_id],
        )
    for update in plan.intentions:
        intention = new_intention(update, next_id(ctx.runtime.counters, "intent"), world.t, ttl)
        change = IntentionSet(actor=update.actor, intention=intention)
        event = Event(
            id=PENDING_EVENT,
            t=world.t,
            type="intention_set",
            actor=update.actor,
            causes=[tick_id],
            changes=[change],
        )
        commit(ctx, event)
    return {actor: (i.id if i.expires_t > world.t else None) for actor, i in world.intentions.items()}


def step_tick(ctx: RunContext, command: Proposal | None = None, plan: TickPlan | None = None) -> TickResult:
    """Runs one tick and returns its result.

    Args:
        command: The player's proposal, if any. It is logged first as a `command` event, which
            becomes the cause of the tick.
        plan: What NPC cognition decided for this tick (proposals, intention changes and so on).
        ctx: The active run or rule context.
    """
    start = len(ctx.events)
    ctx.active_tick_span = ctx.tracer.start_span(
        ctx.active_trace,
        f"tick:{ctx.state.world.t}",
        as_type="span",
        attributes={
            "ha.tick": ctx.state.world.t,
            "ha.game_time": ctx.state.world.t,
        },
    )
    roots: list[str] = []
    if command is not None:
        logged = Event(
            id=PENDING_EVENT,
            t=ctx.state.world.t,
            type=COMMAND_TYPE,
            actor=command.actor,
            text=command.def_id,
        )
        roots = [commit(ctx, logged).id]
    paused = ctx.state.world.paused_tick
    answered: str | None = None
    if paused is not None and paused.reason == "meeting_turn":
        answering_defs = MEETING_ANSWERS.get(paused.awaiting or "", set())
        answered = paused.awaiting if command is not None and command.def_id in answering_defs else None
        system_event(ctx, "meeting_turn_taken", [TickPaused(paused=None)], roots)
    previous = next((e.id for e in reversed(ctx.events) if e.type == "tick"), None)
    tick = clock_step(ctx.state.world, ctx.tuning.rules)
    tick = commit(ctx, tick.model_copy(update={"causes": roots or ([previous] if previous else [])}))
    world = ctx.state.world
    if ctx.truth is not None:
        anomaly_events = ANOMALIES[ctx.truth.anomaly.id].tick(ctx.rules(), ctx.truth.anomaly)
        commit_perceived(ctx, [e.model_copy(update={"causes": [tick.id]}) for e in anomaly_events])
    intents = commit_intentions(ctx, plan, tick.id) if plan is not None else {}
    fire_queued(ctx, tick.id)
    hook_span = ctx.tracer.start_span(
        ctx.active_trace,
        "hook:fire_queued",
        as_type="span",
        parent=ctx.active_tick_span,
        attributes={"ha.rule_id": "fire_queued"},
    )
    ctx.tracer.end_span(hook_span)
    proposals = due_activities(world)
    busy = {p.actor for p in proposals}
    scripted = {s.actor for s in ctx.scripts if s.at_t == world.t}
    proposals += [
        p.model_copy(update={"intent_id": intents.get(p.actor)})
        for p in (plan.proposals if plan is not None else [])
        if p.actor not in busy and p.actor not in scripted
    ]
    proposals += [
        Proposal(
            actor=s.actor,
            def_id=s.def_id,
            params=s.params,
            intent_id=None,
            rationale=None,
            causes=[],
            source="script",
        )
        for s in ctx.scripts
        if s.at_t == world.t and s.actor not in busy
    ]
    if command is not None:
        proposals.append(command)
    proposals = hold_step(ctx, held_attack_proposals(ctx, proposals), tick.id)
    ordered = [
        p.model_copy(update={"causes": [*p.causes, tick.id, *roots]}) for p in resolution_order(ctx.rules(), proposals)
    ]
    return resolve_tick(ctx, ordered, tick.id, answered, start)


def resolve_tick(
    ctx: RunContext, proposals: list[Proposal], tick_id: str, answered: str | None, start: int
) -> TickResult:
    """Resolves the tick's proposals in order, then runs the meeting, minds, social, objective and Storyteller steps.

    An attack on the player that passes validation pauses the tick instead (docs/04 §16): the rest
    of the proposals wait in `World.paused_tick` until the player reacts.

    Args:
        proposals: The proposals in resolution order.
        tick_id: The id of this tick's `tick` event.
        answered: The meeting prompt the player's command answered, if any.
        start: Index in the event log where this tick's events begin.
        ctx: The active run or rule context.
    """
    world = ctx.state.world
    held = {r.attack_proposal.id for r in world.pending_reactions if world.paused_tick is None}
    for index, proposal in enumerate(proposals):
        if proposal.id in held:
            run_held_attack(ctx, proposal)
        elif opens_reaction(ctx, proposal):
            open_reaction(ctx, proposal, proposals[index + 1 :], tick_id)
            ctx.runtime.rng_states = ctx.rolls.states()
            result = TickResult(t=world.t, event_ids=[e.id for e in ctx.events[start:]], ended=False)
            if ctx.active_tick_span is not None:
                ctx.tracer.end_span(ctx.active_tick_span, output=result.model_dump(mode="json"))
                ctx.active_tick_span = None
            return result
        else:
            run_proposal(ctx, proposal)
    steps = meeting_step(ctx.rules(), answered, Pending())
    commit_perceived(ctx, [e.model_copy(update={"causes": [tick_id]}) for e in steps])
    acted = [e for e in ctx.events[start:] if e.actor is not None]
    minds_span = ctx.tracer.start_span(
        ctx.active_trace,
        "minds_step",
        as_type="span",
        parent=ctx.active_tick_span,
    )
    caught_lies = [e for e in minds_step(ctx, acted) if e.actor is not None]
    ctx.tracer.end_span(
        minds_span,
        output={"ha.caught_lies": [event.id for event in caught_lies]},
    )
    social_span = ctx.tracer.start_span(
        ctx.active_trace,
        "social_step",
        as_type="span",
        parent=ctx.active_tick_span,
    )
    social_step(ctx, [*acted, *caught_lies], tick_id)
    ctx.tracer.end_span(social_span)
    objectives_span = ctx.tracer.start_span(
        ctx.active_trace,
        "objectives_step",
        as_type="evaluator",
        parent=ctx.active_tick_span,
    )
    ended = objectives_step(ctx, tick_id)
    ctx.tracer.end_span(
        objectives_span,
        output={"ha.ended": ended},
        attributes={"ha.ended": ended},
    )
    if not ended:
        post_tick_step(ctx, tick_id)
    ctx.runtime.rng_states = ctx.rolls.states()
    result = TickResult(t=world.t, event_ids=[e.id for e in ctx.events[start:]], ended=ended)
    if ctx.active_tick_span is not None:
        ctx.tracer.end_span(
            ctx.active_tick_span,
            output=result.model_dump(mode="json"),
            attributes={
                "ha.event_ids": [event_id for event_id in result.event_ids],
                "ha.ended": ended,
            },
        )
        ctx.active_tick_span = None
    return result


def opens_reaction(ctx: RunContext, proposal: Proposal) -> bool:
    """Checks whether a proposal is a new attack on the player that the attacker was offered and that validates."""
    definition = ctx.content.actions[proposal.def_id]
    rules = ctx.rules()
    if not definition.reaction or proposal.params.target != ctx.player_id or finishes_activity(rules, proposal):
        return False
    known = build_known_world(ctx.state, proposal.actor, ctx.incident)
    return is_offered(rules, proposal, known) and validate(rules, proposal).ok


def open_reaction(ctx: RunContext, proposal: Proposal, remaining: list[Proposal], tick_id: str) -> None:
    """Pauses the tick on an attack on the player and opens the player's reaction window.

    The player may flee to any adjacent room whose door they do not believe is locked, or whose
    lock their access opens. `remaining` holds the proposals that resolve after the reaction.
    """
    world = ctx.state.world
    if proposal.id is None:
        proposal = proposal.model_copy(update={"id": next_id(ctx.runtime.counters, "action")})
    player_room = world.actors[ctx.player_id].location
    known = build_known_world(ctx.state, ctx.player_id, ctx.incident)
    access = world.actors[ctx.player_id].access
    flee = [
        neighbour
        for neighbour in sorted(world.locations[player_room].adjacent)
        if (door := door_between(world, player_room, neighbour)) is None
        or not known.door_locked.get(door.id, False)
        or door.required_access in access
    ]
    reaction = PendingReaction(
        attack_proposal=proposal,
        attacker=proposal.actor,
        action=cast(ReactionAction, proposal.def_id),
        location=player_room,
        flee_destinations=flee,
    )
    band = BANDS.index(ctx.content.actions[proposal.def_id].band)
    paused = PausedTick(reason="reaction", band=band, remaining=remaining, tick_id=tick_id)
    changes: list[StateChange] = [
        ReactionChanged(pending=[*world.pending_reactions, reaction]),
        TickPaused(paused=paused),
    ]
    system_event(ctx, "reaction_opened", changes, [tick_id])


def resume_tick(ctx: RunContext, react: Proposal) -> TickResult:
    """Resolves the player's reaction to a pending attack, then finishes the paused tick.

    If the reaction fails, the attack goes ahead; if it succeeds, the attack fails. Any other outcome
    leaves the attack pending (for example, after calling for help it is held for responders).
    """
    world = ctx.state.world
    paused = world.paused_tick
    if paused is None or not world.pending_reactions:
        return TickResult(t=world.t, event_ids=[], ended=False)
    attack = world.pending_reactions[0].attack_proposal
    tick_id = paused.tick_id or ""
    start = next((i for i, e in enumerate(ctx.events) if e.id == tick_id), len(ctx.events))
    react = react.model_copy(update={"causes": [*react.causes, tick_id]})
    [answer, *_] = run_proposal(ctx, react)
    if answer.outcome == "failure":
        run_proposal(ctx, attack)
    elif answer.outcome == "success":
        commit(
            ctx,
            failure_event(ctx.rules(), attack, ValidationResult(ok=False, reason=REACTION_STOPPED)),
        )
    return resolve_tick(ctx, paused.remaining, tick_id, None, start)


def held_attack_proposals(ctx: RunContext, proposals: list[Proposal]) -> list[Proposal]:
    """Restores attacks held for a player reaction window.

    Adds the attacks held back by the player's `call_for_help`, and moves for the responders to the
    player's room, to this tick's proposals.

    A responder's or attacker's own proposal is replaced by the move or the attack.
    """
    world = ctx.state.world
    if world.paused_tick is not None or not world.pending_reactions:
        return proposals
    moving: dict[str, Proposal] = {}
    attacks: list[Proposal] = []
    for reaction in world.pending_reactions:
        attacks.append(reaction.attack_proposal)
        for responder in reaction.responders:
            if world.actors[responder].location != reaction.location:
                moving[responder] = Proposal(
                    actor=responder, def_id=MOVE_DEF, params=ActionParams(location=reaction.location),
                    intent_id=None, rationale=None, causes=[], source="reactive",
                )  # fmt: skip
    attackers = {a.actor for a in attacks}
    kept = [p for p in proposals if p.actor not in moving and p.actor not in attackers]
    return [*kept, *moving.values(), *attacks]


def run_held_attack(ctx: RunContext, attack: Proposal) -> None:
    """Resolves an attack that was held for a tick after a call for help.

    If a free responder is now in the room, the attack fails and the attacker gets a cooldown on the
    player; otherwise it runs as normal.
    """
    world = ctx.state.world
    reaction = next(r for r in world.pending_reactions if r.attack_proposal.id == attack.id)
    other_reactions = [r for r in world.pending_reactions if r.attack_proposal.id != attack.id]
    system_event(ctx, "reaction_closed", [ReactionChanged(pending=other_reactions)], attack.causes)
    attack_room = world.actors[attack.actor].location
    blocked = any(
        world.actors[responder].location == attack_room and world.actors[responder].status == "free"
        for responder in reaction.responders
    )
    if not blocked:
        run_proposal(ctx, attack)
        return
    failed = failure_event(ctx.rules(), attack, ValidationResult(ok=False, reason=HELP_ARRIVED))
    until = world.t + ctx.tuning.lethal.attack_cooldown_min
    cooldown = CooldownSet(cooldown=AttackCooldown(attacker=attack.actor, target=ctx.player_id, until_t=until))
    commit_perceived(ctx, [failed.model_copy(update={"changes": [*failed.changes, cooldown]})])


def has_held_attack(ctx: RunContext) -> bool:
    """Checks whether an attack is held a tick for responders, in which case the clock keeps running on its own."""
    world = ctx.state.world
    return world.paused_tick is None and bool(world.pending_reactions)


def find_interruption(ctx: RunContext, actor_id: str, events: list[Event], def_id: str | None = None) -> Event | None:
    """Returns the first event that should interrupt what the actor is doing, or None.

    That is an event made by someone else, perceived by the actor, whose action is listed in the
    `interruptible_by` of the actor's current activity, either by action definition id or, for
    station-wide announcements, as `@station_audio` (docs/08 §6).

    Args:
        def_id: Use this action definition's list instead of the current activity's (a conversation
            passes `converse`).
        actor_id: The actor id.
        ctx: The active run or rule context.
        events: The events to inspect.
    """
    activity = ctx.state.world.actors[actor_id].activity
    source_def = def_id or (activity.action_def_id if activity is not None else None)
    if source_def is None:
        return None
    listed = ctx.content.actions[source_def].interruptible_by
    for event in events:
        event_def = ctx.content.actions.get(event.type.removesuffix(STARTED_SUFFIX))
        audio = event_def is not None and event_def.perception_scope == "station_audio" and STATION_AUDIO in listed
        heard = event.actor != actor_id and any(p.actor == actor_id for p in event.perceived_by)
        if heard and (audio or (event_def is not None and event_def.id in listed)):
            return event
    return None


def interrupt_activity(ctx: RunContext, actor_id: str, cause: str) -> int:
    """Stops the actor's current activity early and returns the game minutes it had left.

    An action defined with `partial: proportional` completes now with an effect in proportion to the
    time spent (docs/04 §5); any other action just stops and applies nothing.
    """
    world = ctx.state.world
    activity = world.actors[actor_id].activity
    if activity is None:
        return 0
    refunded = max(0, activity.ends_t - world.t)
    if ctx.content.actions[activity.action_def_id].partial == "proportional":
        run_proposal(ctx, Proposal(
            id=activity.action_id, actor=actor_id, def_id=activity.action_def_id, params=activity.params,
            intent_id=activity.intent_id, rationale=None, causes=[cause], source=activity.source,
        ))  # fmt: skip
    if world.actors[actor_id].activity is not None:
        changes: list[StateChange] = [ActorActivity(actor=actor_id, activity=None)]
        if any(effect.effect == "set_channels" for effect in ctx.content.actions[activity.action_def_id].effects):
            changes.append(ChannelsSet(channels=PlayerChannels()))
        system_event(ctx, INTERRUPTED_TYPE, changes, [cause])
    return refunded


async def advance(
    ctx: RunContext,
    minutes: int,
    command: Proposal | None = None,
    gateway: Gateway | None = None,
    options: AdvanceOptions | None = None,
) -> list[TickResult]:
    """Advances the run by whole ticks, waiting for each tick's NPC decisions before running it.

    This is the entry point for every player action that takes time.

    Args:
        ctx: The live run context.
        minutes: Game minutes to advance; rounded up to whole ticks, at least one.
        command: The player's proposal, resolved in the first tick. A `react` command resumes a
            tick paused on an attack.
        gateway: The LLM gateway; None runs NPCs on reactive and routine rules only.
        options: Extra proposals, an early-stop callback and precomputed strategist answers.

    Returns:
        One result per tick run. Stops early if the run ends, a tick pauses on an attack, or
        `stop_when` says so. While a meeting the player attends is running, or an attack is held for
        responders, extra ticks run on their own until the player's turn (docs/08 §2).
    """
    tick_min = ctx.tuning.rules.tick_min
    results: list[TickResult] = []
    controls = options or AdvanceOptions()
    hour_blocks = max(1, math.ceil(minutes / 60))
    model_deadline = asyncio.get_running_loop().time() + (ctx.tuning.latency.advance_wall_cap_s * hour_blocks)
    action_name = command.def_id if command is not None else "tick"
    ctx.active_trace = ctx.tracer.start_trace(
        ctx.run_id,
        f"advance:{action_name}",
        {
            "ha.action_def": action_name,
            "ha.actor": command.actor if command is not None else ctx.player_id,
            "ha.minutes": minutes,
        },
    )
    try:
        for tick_index in range(max(1, -(-minutes // tick_min))):
            if ctx.runtime.ended:
                break
            paused = ctx.state.world.paused_tick
            if paused is not None and paused.reason == "reaction":
                if tick_index == 0 and command is not None and command.def_id == REACT_DEF:
                    results.append(resume_tick(ctx, await pleaded(ctx, gateway, command)))
                    continue
                break
            first = tick_index == 0
            plan_gateway = gateway if asyncio.get_running_loop().time() < model_deadline else None
            plan = await plan_tick(
                ctx,
                plan_gateway,
                busy={p.actor for p in controls.extra} if first else set(),
                speculated=controls.speculated if first else None,
            )
            if tick_index == 0 and controls.extra:
                speakers = {p.actor for p in controls.extra}
                kept = [p for p in plan.proposals if p.actor not in speakers]
                plan = plan.model_copy(update={"proposals": [*kept, *controls.extra]})
            before = len(ctx.events)
            results.append(step_tick(ctx, command if tick_index == 0 else None, plan))
            if gateway is not None and asyncio.get_running_loop().time() < model_deadline:
                await overheard_prose(ctx, gateway, ctx.events[before:])
            await asyncio.sleep(0)
            if controls.stop_when is not None and controls.stop_when(ctx.events[before:]):
                return results
    finally:
        ctx.tracer.end_trace(
            ctx.active_trace,
            output={"ha.tick_results": [result.model_dump(mode="json") for result in results]},
        )
        ctx.active_trace = None
    limit = ctx.tuning.meeting.max_floor_min // tick_min + MEETING_EXTRA_TICKS
    for _ in range(limit):
        if ctx.runtime.ended or not (meeting_running(ctx) or has_held_attack(ctx)):
            break
        results.append(step_tick(ctx, None, await plan_tick(ctx, gateway)))
    return results
