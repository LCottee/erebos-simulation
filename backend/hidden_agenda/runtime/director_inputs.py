"""Builds the Storyteller's `DirectorInputs` from the true world state and the event log (docs/06 §A5b).

The Storyteller (pacing director) lives in the `director` package, which is not allowed to import
`sim`. This module is the one place that reads the world on its behalf and summarises it: where the
player is and what they can see, how long since anything happened, which event cards could fire,
and which act targets are still unmet.
"""

import itertools

from hidden_agenda.content_schemas.models import DeckCard, StorytellerTemplate
from hidden_agenda.director.deck import card_span
from hidden_agenda.director.models import DirectorInputs, PendingInfo
from hidden_agenda.epistemics.conditions import EvalContext, condition_leaves, evaluate
from hidden_agenda.epistemics.models import CulpritCap, KnowledgeAdded, RecordSeenAdded
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.models import Event
from hidden_agenda.sim.rules.legal import legal_actions
from hidden_agenda.sim.truth_source import TruthSource

GONE_STATUSES = {"dead", "departed"}
UNEVENTFUL = {"move", "wait"}
CULPRIT_SLOT = "culprit"
THREAT_KIND = "threat"
BROKEN_TYPE = "commitment_broken"
PLAYER_TOKEN = "player"


def eval_context(
    ctx: RunContext, owner: str, bindings: dict[str, str] | None = None
) -> EvalContext:
    """Returns a context for evaluating conditions against the truth, from `owner`'s point of view.

    Args:
        owner: The actor the condition is about (what `self` refers to).
        bindings: Ids for the condition's named slots, by slot name (e.g. `target` to an actor id).
    """
    source = TruthSource(state=ctx.state, events=ctx.events)
    return EvalContext(owner=owner, bindings=bindings or {}, player_id=ctx.player_id, source=source)


def card_binding(ctx: RunContext, card: DeckCard) -> dict[str, str] | None:
    """Finds values for an event card's slots under which its `requires` condition holds in truth.

    Candidates are tried in sorted order and the first fitting binding is returned. An unbound card
    whose condition passes returns `{}`; None means nothing fits and the card cannot fire now.
    """
    world = ctx.state.world
    candidates_per_slot: list[list[str]] = []
    for name in sorted(card.bind):
        spec = card.bind[name]
        excluded = ctx.player_id if spec.not_ == PLAYER_TOKEN else spec.not_
        if spec.kind == "actor":
            pool = [
                a
                for a in sorted(world.actors)
                if world.actors[a].status not in GONE_STATUSES and a != excluded
            ]
        elif spec.kind == "item":
            pool = [
                i
                for i in sorted(world.items)
                if not world.items[i].destroyed and spec.item_kind in {None, world.items[i].kind}
            ]
        else:
            pool = sorted(world.locations)
        candidates_per_slot.append(pool)
    for combination in itertools.product(*candidates_per_slot):
        binding = dict(zip(sorted(card.bind), combination, strict=True))
        if card.requires is None or evaluate(
            card.requires, eval_context(ctx, ctx.player_id, binding)
        ):
            return binding
    return None


def evidence_for(ctx: RunContext) -> dict[str, int]:
    """Counts the evidence items (and red herrings) the player has found or read, per actor they implicate."""
    if ctx.truth is None:
        return {}
    known = build_known_world(ctx.state, ctx.player_id, ctx.incident)
    read = {seen.record_id for seen in ctx.state.minds.records_seen.get(ctx.player_id, [])}
    counts: dict[str, int] = {}
    for node in [*ctx.truth.evidence, *ctx.truth.red_herrings]:
        if node.artifact in known.item_holders or node.artifact in read:
            counts[node.implicates] = counts.get(node.implicates, 0) + 1
    return counts


def culprit_cap(ctx: RunContext) -> CulpritCap | None:
    """Returns the cap on NPC belief that the true culprit is guilty (Storyteller power S4), or None once it has lifted.

    The cap stops NPCs solving the mystery without the player. It applies until game time
    `cap_lifts_t`, or until the player holds evidence implicating the culprit, whichever comes first.
    """
    story = ctx.tuning.storyteller
    culprit = ctx.truth.roles.get(CULPRIT_SLOT) if ctx.truth is not None else None
    if (
        culprit is None
        or ctx.state.world.t >= story.cap_lifts_t
        or evidence_for(ctx).get(culprit, 0)
    ):
        return None
    return CulpritCap(culprit=culprit, ceiling=story.npc_culprit_cap, exempt=ctx.player_id)


def progress_tokens(ctx: RunContext) -> set[str]:
    """Returns the ids whose discovery counts as player progress: the incident's item and scene, and all evidence."""
    tokens: set[str] = set()
    if ctx.incident is not None:
        tokens |= {ctx.incident.item, ctx.incident.scene}
    if ctx.truth is not None:
        tokens |= {node.artifact for node in [*ctx.truth.evidence, *ctx.truth.red_herrings]}
    return tokens


def is_progress(ctx: RunContext, event: Event, tokens: set[str]) -> bool:
    """Checks whether the event gave the player a record or a fact that touches one of the progress `tokens`."""
    facts = ctx.state.minds.facts
    for change in event.changes:
        if (
            isinstance(change, RecordSeenAdded)
            and change.actor == ctx.player_id
            and change.seen.record_id in tokens
        ):
            return True
        if isinstance(change, KnowledgeAdded) and change.actor == ctx.player_id:
            fact = facts.get(change.entry.fact_id)
            if fact is not None and {fact.prop.subject, fact.prop.object} & tokens:
                return True
    return False


def last_times(ctx: RunContext, start_t: int) -> tuple[int, int, int, dict[str, int]]:
    """Scans the event log for the pacing timestamps the Storyteller needs.

    Returns:
        The game times of the last NPC contact with the player, the player's last progress and the
        last notable NPC action (each `start_t` if none yet), and when the player last saw each NPC act.
    """
    player = ctx.player_id
    tokens = progress_tokens(ctx)
    contact = progress = action = start_t
    seen: dict[str, int] = {}
    for event in ctx.events:
        npc = event.actor is not None and event.actor != player
        perceived = any(p.actor == player for p in event.perceived_by)
        if npc and perceived:
            seen[event.actor or ""] = event.t
            if event.intent_id is not None or player in event.targets:
                contact = event.t
        if npc and event.outcome == "success" and event.type not in UNEVENTFUL:
            action = event.t
        if is_progress(ctx, event, tokens):
            progress = event.t
    return contact, progress, action, seen


def act_bounds(ctx: RunContext) -> tuple[int, list[str]]:
    """Returns the game time the current act ends and the ids of its act targets that do not hold yet.

    The day is split into three acts at `storyteller.act2_t` and `act3_t`; act targets are story
    beats the Storyteller wants to have happened by the end of each act.
    """
    world = ctx.state.world
    story = ctx.tuning.storyteller
    act = 1 if world.t < story.act2_t else 2 if world.t < story.act3_t else 3
    ends = {1: story.act2_t, 2: story.act3_t}.get(act, world.deadline_t)
    truth = eval_context(ctx, ctx.player_id)
    unmet = [
        t.id for t in ctx.content.act_targets if t.act == act and not evaluate(t.condition, truth)
    ]
    return ends, unmet


def act_option_counts(ctx: RunContext, unmet: list[str], npcs: list[str]) -> dict[str, int]:
    """Counts, per NPC, the legal options that would advance one of the unmet act targets."""
    defs = act_target_defs(ctx, unmet)
    counts: dict[str, int] = {}
    for actor in npcs:
        known = build_known_world(ctx.state, actor, ctx.incident)
        counts[actor] = sum(
            1 for option in legal_actions(ctx.rules(), actor, known) if option.def_id in defs
        )
    return counts


def act_target_defs(ctx: RunContext, unmet: list[str]) -> set[str]:
    """Returns the action definition ids whose events the unmet act targets' conditions count."""
    targets = [target for target in ctx.content.act_targets if target.id in unmet]
    return {
        leaf.type
        for target in targets
        for leaf, _ in condition_leaves(target.condition)
        if leaf.type is not None and leaf.type in ctx.content.actions
    }


def fitting_templates(
    ctx: RunContext, actor: str, templates: list[StorytellerTemplate]
) -> list[str]:
    """Returns the ids of the situational objective templates the Storyteller could give the actor now.

    A template fits when its condition holds for the actor and the actor does not already have its
    objective. None fit once the actor holds `cognition.max_situational_objectives` situational objectives.
    """
    held = ctx.state.world.objectives.get(actor, [])
    situational = sum(
        1
        for objective in held
        if ctx.content.objectives[objective.objective_id].kind == "situational"
    )
    if situational >= ctx.tuning.cognition.max_situational_objectives:
        return []
    owned = {objective.objective_id for objective in held}
    truth = eval_context(ctx, actor)
    return [t.id for t in templates if t.objective_id not in owned and evaluate(t.condition, truth)]


def eligible_cards(ctx: RunContext) -> list[str]:
    """Returns the drawn event cards that could fire next tick.

    A card is eligible if it has not fired, lapsed, been queued or been dealt yet, next tick falls
    inside its time window, and its condition binds now.
    """
    world = ctx.state.world
    deck = world.deck
    done = {*deck.fired, *deck.lapsed, *deck.queued}
    next_t = world.t + ctx.tuning.rules.tick_min
    eligible: list[str] = []
    for card_id in deck.drawn:
        card = ctx.content.deck.get(card_id)
        if card is None or card_id in done or card_id in deck.dealt:
            continue
        start, end = card_span(card, world.deadline_t, ctx.tuning)
        if start <= next_t and world.t <= end and card_binding(ctx, card) is not None:
            eligible.append(card_id)
    return eligible


def channel_rooms(ctx: RunContext) -> set[str]:
    """Returns the rooms the player has a channel on: the room they are in, rooms they watch on camera and
    rooms they can hear.
    """
    world = ctx.state.world
    cameras = {loc.camera: loc.id for loc in world.locations.values() if loc.camera is not None}
    rooms = {world.actors[ctx.player_id].location, *world.player_channels.audio}
    return rooms | {
        cameras[camera] for camera in world.player_channels.cameras if camera in cameras
    }


def build_director_inputs(
    ctx: RunContext, pending: list[PendingInfo] | None = None
) -> DirectorInputs:
    """Returns the Storyteller's summary of the run at the current tick.

    Args:
        pending: This tick's not-yet-resolved NPC proposals, needed only for the hold step.
    """
    world = ctx.state.world
    story = ctx.tuning.storyteller
    start_t = ctx.tuning.rules.start_t
    player = world.actors[ctx.player_id]
    npcs = sorted(
        a
        for a, actor in world.actors.items()
        if a != ctx.player_id and actor.status not in GONE_STATUSES
    )
    channels = channel_rooms(ctx)
    talk = world.conversation
    talk_at = (
        None
        if talk is None
        else player.location
        if talk.channel == "in_person"
        else world.actors[talk.partner].location
    )
    contact, progress, action, seen = last_times(ctx, start_t)
    recent = world.t - story.open_thread_min
    threads = {
        other
        for e in ctx.events
        if e.t >= recent and e.actor is not None
        for other in (
            [*e.targets]
            if e.actor == ctx.player_id
            else [e.actor]
            if ctx.player_id in e.targets
            else []
        )
        if other in world.actors and other != ctx.player_id
    }
    open_objectives = {
        a for a in npcs if any(o.status == "open" for o in world.objectives.get(a, []))
    }
    adrift = [
        a
        for a in npcs
        if world.objectives.get(a) and a not in open_objectives and world.actors[a].status == "free"
    ]
    act_ends, unmet = act_bounds(ctx)
    warn = act_ends - world.t <= story.act_warning_min
    free_npcs = [world.actors[a] for a in npcs if world.actors[a].status == "free"]
    return DirectorInputs(
        t=world.t,
        start_t=start_t,
        deadline_t=world.deadline_t,
        culprit=ctx.truth.roles.get(CULPRIT_SLOT) if ctx.truth is not None else None,
        player=ctx.player_id,
        player_location=player.location,
        player_channels=sorted(channels),
        player_in_person=[player.location],
        npc_locations={a: world.actors[a].location for a in npcs},
        pending=pending or [],
        player_in_conversation_at=talk_at,
        player_warned_by={
            w.attacker for w in world.warnings if world.t - w.t <= story.warning_valid_min
        },
        player_status=player.status,
        player_suspicion=player.suspicion,
        player_evidence_for=evidence_for(ctx),
        open_threads=sorted(threads),
        npcs_adrift=adrift,
        npcs_with_objectives=sorted(open_objectives),
        open_threats=sum(
            1 for c in world.commitments.values() if c.kind == THREAT_KIND and c.status == "open"
        ),
        broken_commitments=sum(1 for e in ctx.events if e.type == BROKEN_TYPE and e.t >= recent),
        mean_npc_stress=sum(a.stress for a in free_npcs) / len(free_npcs) if free_npcs else 0.0,
        radio_up=world.flags.radio_up,
        eligible_cards=eligible_cards(ctx),
        opportunity_kinds={c.id: c.kind for c in ctx.content.deck.values() if c.kind is not None},
        act_targets_unmet=unmet,
        act_option_counts=act_option_counts(ctx, unmet, sorted(open_objectives))
        if warn and unmet
        else {},
        act_ends_t=act_ends,
        seat_order=sorted(world.actors, key=lambda a: world.actors[a].seat_order),
        last_contact_t=contact,
        last_player_progress_t=progress,
        last_npc_action_t=action,
        last_seen_t=seen,
        player_core_failed=any(
            o.status == "failed" and ctx.content.objectives[o.objective_id].kind == "core"
            for o in world.objectives.get(ctx.player_id, [])
        ),
        player_templates=fitting_templates(ctx, ctx.player_id, ctx.content.player_templates),
        npc_templates={a: fitting_templates(ctx, a, ctx.content.npc_templates) for a in adrift},
        deck=world.deck,
        state=world.director,
    )
