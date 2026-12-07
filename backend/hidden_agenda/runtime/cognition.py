"""Decides every NPC's action for the next tick, waiting on the LLM where a strategic decision is due.

NPCs normally act on cheap rules (reactive responses and daily routine). When enough has happened to
them (salience, docs/03 §3), an NPC gets a strategic decision: a `strategist` LLM call that picks one
of its legal options and updates its private intention. Every NPC decides against the same
start-of-tick state (docs/03 §8.5), and results are applied in actor order, so the outcome does not
depend on which LLM call finished first. Calls made during the tick are at the priority the tick
waits on; `speculate` can run them earlier at a lower priority while the player is reading.
"""

import asyncio
from functools import partial

from pydantic import BaseModel

from hidden_agenda.agents.decisions import chosen_option, invalid_choice_reason, to_proposal
from hidden_agenda.agents.follow import follow_through_option
from hidden_agenda.agents.models import Reflection, StrategicDecision
from hidden_agenda.agents.options import score_options, shown_options
from hidden_agenda.agents.runtime import fallback_option, option_proposal, strategist_messages
from hidden_agenda.agents.talker import guard_say
from hidden_agenda.core.models import ActionOption, Intention, Memory, Proposal
from hidden_agenda.director.models import StrategicJobPriority
from hidden_agenda.director.policy import strategic_job_priority
from hidden_agenda.epistemics.models import KnowledgeView
from hidden_agenda.llm.budget import bucket_for, can_spend, charge_call
from hidden_agenda.llm.cassette import request_hash
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import (
    P1_BLOCKING,
    P2_SPECULATIVE,
    BudgetState,
    CallResult,
    LlmRequest,
    RequestSpec,
)
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import channel_rooms
from hidden_agenda.runtime.exchange import resolve_exchanges
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.memory import ask_reflector, reflection_input
from hidden_agenda.runtime.models import (
    CognitionAnswers,
    CognitionState,
    CognitionWork,
    ExchangeBatch,
    Speculation,
)
from hidden_agenda.runtime.salience import classify, objective_entities_of, trigger_salience
from hidden_agenda.runtime.views import perceived_events
from hidden_agenda.runtime.vote import VoteOverride, vote_overrides
from hidden_agenda.sim.derived import meeting_present
from hidden_agenda.telemetry.models import TraceHandle

AWAKE = {"free", "detained", "restrained"}
NO_CHOICE = "none"
FOLLOWUP_RATIONALE = "follow-through"
FOLLOWUP_TRIGGER = "Your last step is done or failed: decide the next one"


class IntentionUpdate(BaseModel):
    """A change to an NPC's private intention requested by a strategic decision.

    Attributes:
        text: The new intention sentence, or None.
        targets: Ids of the people or things the intention is about.
        drop: True to clear the NPC's intention instead of setting one.
    """

    actor: str
    text: str | None
    targets: list[str] = []
    drop: bool = False


class ReflectionNote(BaseModel):
    """A reflector answer waiting to be committed, together with the memories it summarised."""

    actor: str
    reflection: Reflection
    memories: list[Memory]


class TickPlan(BaseModel):
    """Everything NPC cognition decided for one tick: proposals, intention changes, reflections and vote overrides."""

    proposals: list[Proposal] = []
    intentions: list[IntentionUpdate] = []
    reflections: list[ReflectionNote] = []
    votes: list[VoteOverride] = []


def thinking_actors(ctx: RunContext) -> list[str]:
    """Returns the NPCs that may decide something this tick, sorted by id.

    These are LLM-controlled NPCs that are awake, not busy with a longer action, not talking to the
    player, and not seated in a meeting past its assembly phase (the meeting rules act for them).
    """
    world = ctx.state.world
    partner = world.conversation.partner if world.conversation else None
    meeting = world.meeting
    seated = set(meeting_present(world)) if meeting and meeting.phase not in {"assembling", "ended"} else set()
    return [
        actor.id
        for actor in sorted(world.actors.values(), key=lambda a: a.id)
        if actor.controller == "llm"
        and actor.status in AWAKE
        and actor.activity is None
        and actor.id != partner
        and actor.id not in seated
    ]


def update_salience(ctx: RunContext, actor_id: str, since_t: int) -> CognitionState:
    """Returns the NPC's scheduling state with the salience of events it perceived since `since_t` added (docs/03 §3).

    Also sets the urgent flag if any trigger has an urgent cause, and keeps the last five notable
    trigger descriptions and their entity ids for the next prompt. Does not store the result.
    """
    tuning = ctx.tuning
    state = ctx.runtime.cognition.get(actor_id, CognitionState())
    recent = [e for e in ctx.events if e.t >= since_t and any(p.actor == actor_id for p in e.perceived_by)]
    objective_entities = objective_entities_of(ctx, actor_id)
    triggers = [
        trigger
        for perceived in perceived_events(recent, ctx.state.minds)
        if perceived.perceiver == actor_id and (trigger := classify(perceived, actor_id, ctx)) is not None
    ]
    total = state.salience + sum(trigger_salience(t, objective_entities, tuning.salience) for t in triggers)
    urgent = state.urgent or any(t.cause in tuning.cognition.urgent_causes for t in triggers)
    noted = [t for t in triggers if t.cause != "routine"] or triggers[-3:]
    return state.model_copy(
        update={
            "salience": total,
            "urgent": urgent,
            "triggers": [*state.triggers, *(t.text for t in noted)][-5:],
            "trigger_entities": sorted({*state.trigger_entities, *(e for t in noted for e in t.entities)}),
        }
    )


def strategic_due(state: CognitionState, t: int, ctx: RunContext) -> bool:
    """Checks whether an NPC may make a strategic decision at game time `t`.

    It may when `cognition.max_gap_min` minutes have passed since its last one, or when there is a
    reason (salience over the threshold, an urgent trigger, or a follow-through due) and the shortest
    minimum gap for those reasons has passed.
    """
    cognition = ctx.tuning.cognition
    last = state.last_strategic_t
    since = t - last if last is not None else cognition.max_gap_min
    if since >= cognition.max_gap_min:
        return True
    gaps = [cognition.min_gap_min]
    gaps += [cognition.urgent_gap_min] if state.urgent else []
    gaps += [cognition.followup_gap_min] if state.followup_due else []
    wanted = state.urgent or state.followup_due or state.salience >= cognition.strategic_threshold
    return wanted and since >= min(gaps)


def option_order(ctx: RunContext, actor_id: str, size: int) -> list[int]:
    """Draws a random order for the options shown in one decision, from the NPC's own seeded random stream.

    Shuffling stops the model learning that the first option is always the best one.
    """
    return [int(i) for i in ctx.rolls.agent_stream(actor_id).permutation(size)]


def shown_options_for(ctx: RunContext, view: KnowledgeView) -> list[ActionOption]:
    """Returns the options shown for one NPC decision.

    Scores the NPC's legal options and returns up to `options.max_shown` of them (pinned first, then the best)
    in a seeded random order.
    """
    content = ctx.content
    tags: dict[str, list[str]] = {d.id: list(d.utility.tags) for d in content.actions.values()}
    scored = score_options(view, tags, ctx.tuning.utility, ctx.tuning.rolls.notice_base)
    size = ctx.tuning.options.max_shown
    return shown_options(scored, size, option_order(ctx, view.actor, size))


def strategist_request(ctx: RunContext, view: KnowledgeView, shown: list[ActionOption]) -> LlmRequest:
    """Builds the strategist LLM request for one NPC's decision, at the priority the tick waits on."""
    persona = ctx.content.characters[view.actor]
    return build_request(
        RequestSpec(
            profile="strategist",
            sampling=ctx.content.llm.profiles["strategist"],
            priority=P1_BLOCKING,
            actor=view.actor,
            t=view.known.t,
            budget_kind="strategic",
        ),
        strategist_messages(view, persona, ctx.content, shown),
        StrategicDecision,
    )


async def ask_strategist(
    ctx: RunContext,
    gateway: Gateway,
    view: KnowledgeView,
    shown: list[ActionOption],
    speculated: dict[str, Speculation] | None = None,
) -> CallResult[StrategicDecision]:
    """Runs one strategist call, capped at `latency.commit_cap_s` seconds.

    If a speculative answer exists for a byte-identical request, that answer is committed to the
    recording and used instead of a new call.
    """
    request = strategist_request(ctx, view, shown)
    ready = (speculated or {}).get(view.actor)
    if (
        ready is not None
        and ready.key == request_hash(request, gateway.model_id)
        and gateway.cassette.commit(ready.key)
    ):
        if ready.trace_id and ctx.active_tick_span is not None:
            ctx.tracer.link(
                ctx.active_tick_span,
                ready.trace_id,
                {"ha.used_speculation": True, "ha.actor": view.actor},
            )
        return ready.result
    player_room = ctx.state.world.actors[ctx.player_id].location
    timeout_s = (
        ctx.tuning.latency.colocated_commit_cap_s
        if view.known.me.location == player_room
        else ctx.tuning.latency.commit_cap_s
    )
    return await gateway.call(
        request,
        StrategicDecision,
        check=lambda d: invalid_choice_reason(d, shown),
        timeout_s=timeout_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
        parent_span=ctx.active_actor_spans.get(view.actor),
    )


async def speculate(ctx: RunContext, gateway: Gateway) -> dict[str, Speculation]:
    """Runs the next tick's due strategist calls early, at a lower priority, while the player reads (docs/03 §8.2).

    Nothing in the run changes: salience is computed but not stored, and the NPC random streams are
    restored after drawing the option orders. The answers are recorded as uncommitted; they are only
    used if the real tick builds exactly the same request.

    Returns:
        The speculative answers, by NPC id.
    """
    t = ctx.state.world.t
    saved = ctx.rolls.states()
    jobs: list[tuple[str, LlmRequest, list[ActionOption], TraceHandle]] = []
    for actor_id in thinking_actors(ctx):
        state = update_salience(ctx, actor_id, t)
        if not strategic_due(state, t, ctx):
            continue
        view = build_knowledge_view(ctx, actor_id, state, t)
        shown = shown_options_for(ctx, view)
        request = strategist_request(ctx, view, shown).model_copy(
            update={"priority": P2_SPECULATIVE, "speculative": True}
        )
        trace = ctx.tracer.start_trace(
            ctx.run_id,
            f"speculative:{actor_id}",
            {"ha.actor": actor_id, "ha.speculative": True, "ha.game_time": t},
        )
        jobs.append((actor_id, request, shown, trace))
    ctx.rolls.restore(saved)
    results = await asyncio.gather(
        *(
            gateway.call(
                r,
                StrategicDecision,
                check=partial(invalid_choice_reason, shown=shown),
                run_id=ctx.run_id,
                trace=trace,
            )
            for _, r, shown, trace in jobs
        )
    )
    for _, _, _, trace in jobs:
        ctx.tracer.end_trace(trace, output={"ha.speculative": "unused_until_used"})
    return {
        actor_id: Speculation(
            key=request_hash(request, gateway.model_id),
            result=result,
            trace_id=trace.trace_id,
        )
        for (actor_id, request, _, trace), result in zip(jobs, results, strict=True)
    }


def fallback_proposal(ctx: RunContext, view: KnowledgeView) -> Proposal | None:
    """Returns the rule-based proposal for an NPC: a reactive response if one applies, else its routine, else None."""
    persona = ctx.content.characters[view.actor]
    option, source = fallback_option(view, persona, ctx.content, ctx.state.world.actors[view.actor].location)
    return option_proposal(view, option, source, None) if option is not None else None


def decision_outcome(
    ctx: RunContext,
    view: KnowledgeView,
    shown: list[ActionOption],
    result: CallResult[StrategicDecision],
) -> tuple[Proposal | None, IntentionUpdate | None, str]:
    """Turns a strategist result into a proposal, an optional intention update and the chosen option's label.

    If the call failed or chose no valid option, the rule-based proposal is used and the label is `NO_CHOICE`.
    """
    decision = result.value
    option = chosen_option(decision, shown) if decision is not None else None
    if decision is None:
        return fallback_proposal(ctx, view), None, NO_CHOICE
    update = None
    if decision.intention is not None:
        targets = [target for target in decision.intention_targets if target in view.names]
        update = IntentionUpdate(
            actor=view.actor,
            text=decision.intention or None,
            targets=targets,
            drop=not decision.intention,
        )
    if option is None:
        return fallback_proposal(ctx, view), update, NO_CHOICE
    definition = ctx.content.actions[option.def_id]
    proposal = to_proposal(view, decision, option, definition.text_param is not None, ctx.content)
    text = proposal.params.text
    if text is not None and definition.text_param is not None and definition.text_param.guard_secrets:
        patterns = [pattern for secret in view.secrets for pattern in ctx.content.secrets[secret.id].keywords]
        deflect = ctx.content.characters[view.actor].deflect_lines
        guarded, _ = guard_say(text, patterns, deflect[0] if deflect else "")
        proposal = proposal.model_copy(update={"params": proposal.params.model_copy(update={"text": guarded})})
    return proposal, update, option.label


def current_budget(ctx: RunContext) -> BudgetState:
    """Returns the LLM call budget for the time bucket containing the current tick, starting a new bucket if needed."""
    start = ctx.tuning.rules.start_t
    current = ctx.runtime.budget or BudgetState(bucket_start=start)
    return bucket_for(current, ctx.state.world.t, start)


def strategic_job_order(ctx: RunContext, jobs: list[str], views: dict[str, KnowledgeView]) -> list[str]:
    """Sorts NPCs due a strategic decision into the order the budget serves them (Storyteller power S11, docs/06 §A5).

    NPCs the Storyteller prioritised come first, then the rest by S11 rank: urgency, follow-through,
    how long since the player saw them act, salience, whether their intention targets the player, and
    whether they are in a room the player is watching. Ties go by actor id.
    """
    watched = channel_rooms(ctx)
    world = ctx.state.world
    priority = world.director.priority

    def rank(actor: str) -> float:
        state = ctx.runtime.cognition[actor]
        intention = views[actor].intention
        return strategic_job_priority(
            StrategicJobPriority(
                urgent=state.urgent,
                followup=state.followup_due,
                debt=ctx.runtime.spotlight_debt.get(actor, 0),
                salience=state.salience,
                targets_player=intention is not None and ctx.player_id in intention.targets,
                watched=world.actors[actor].location in watched,
            ),
            ctx.tuning.storyteller,
        )

    return sorted(jobs, key=lambda a: (a not in priority, -rank(a), a))


def prepare_cognition(ctx: RunContext, gateway: Gateway | None, tier: str) -> CognitionWork:
    """Builds the views, affordable calls and reflection work for one tick."""
    t = ctx.state.world.t
    budget = current_budget(ctx)
    caps = getattr(ctx.tuning.budget, tier)
    views: dict[str, KnowledgeView] = {}
    jobs: list[str] = []
    for actor_id in thinking_actors(ctx):
        state = update_salience(ctx, actor_id, t)
        ctx.runtime.cognition[actor_id] = state
        views[actor_id] = build_knowledge_view(ctx, actor_id, state, t)
        view_span = ctx.tracer.start_span(
            ctx.active_trace,
            "view.build",
            as_type="retriever",
            parent=ctx.active_tick_span,
            attributes={
                "ha.actor": actor_id,
                "ha.view_id": f"knowledge:{actor_id}:{t}",
                "ha.perceived_count": len(views[actor_id].perceived),
                "ha.timeline_count": len(views[actor_id].timeline),
                "ha.secret_count": len(views[actor_id].secrets),
                "ha.memory_count": len(views[actor_id].memories),
            },
        )
        ctx.tracer.end_span(view_span)
        if gateway is not None and strategic_due(state, t, ctx):
            jobs.append(actor_id)
    affordable: list[str] = []
    for actor_id in strategic_job_order(ctx, jobs, views):
        if can_spend(budget, "strategic", caps):
            affordable.append(actor_id)
            budget = charge_call(budget, "strategic", 0)
            state = ctx.runtime.cognition[actor_id]
            view = views[actor_id]
            ctx.active_actor_spans[actor_id] = ctx.tracer.start_span(
                ctx.active_trace,
                f"npc:{actor_id}",
                as_type="agent",
                parent=ctx.active_tick_span,
                attributes={
                    "ha.actor": actor_id,
                    "ha.intention": view.intention.model_dump(mode="json") if view.intention is not None else None,
                    "ha.salience": state.salience,
                    "ha.cognition_due": strategic_due(state, t, ctx),
                },
            )
    reflecting: dict[str, list[Memory]] = {}
    if gateway is not None:
        for actor_id in sorted(views):
            memories = reflection_input(ctx, actor_id, ctx.runtime.cognition[actor_id], t)
            if memories and can_spend(budget, "reflection", caps):
                reflecting[actor_id] = memories
                budget = charge_call(budget, "reflection", 0)
                ctx.runtime.cognition[actor_id] = ctx.runtime.cognition[actor_id].model_copy(
                    update={"last_reflection_t": t}
                )
    shown = {actor: shown_options_for(ctx, views[actor]) for actor in affordable}
    for actor, options in shown.items():
        options_span = ctx.tracer.start_span(
            ctx.active_trace,
            "options.build",
            as_type="retriever",
            parent=ctx.active_actor_spans.get(actor),
            attributes={
                "ha.actor": actor,
                "ha.option_ids": [option.option_id for option in options],
                "ha.option_count": len(options),
            },
        )
        ctx.tracer.end_span(
            options_span,
            output={"ha.options": [option.model_dump(mode="json") for option in options]},
        )
    return CognitionWork(
        views=views,
        budget=budget,
        affordable=affordable,
        reflecting=reflecting,
        shown=shown,
    )


async def answer_cognition(
    ctx: RunContext,
    gateway: Gateway,
    work: CognitionWork,
    speculated: dict[str, Speculation] | None,
) -> CognitionAnswers:
    """Runs all strategic and reflection calls selected for one tick."""
    strategic, reflected = await asyncio.gather(
        asyncio.gather(
            *(
                ask_strategist(ctx, gateway, work.views[actor], work.shown[actor], speculated)
                for actor in work.affordable
            )
        ),
        asyncio.gather(
            *(ask_reflector(ctx, gateway, work.views[actor], memories) for actor, memories in work.reflecting.items())
        ),
    )
    return CognitionAnswers(
        strategic=dict(zip(work.affordable, strategic, strict=True)),
        reflected=dict(zip(work.reflecting, reflected, strict=True)),
    )


def apply_cognition_answers(
    ctx: RunContext,
    work: CognitionWork,
    answers: CognitionAnswers,
    plan: TickPlan,
) -> BudgetState:
    """Turns model answers into proposals and updates the cognition budget."""
    t = ctx.state.world.t
    budget = work.budget
    for actor_id, reflection_answer in answers.reflected.items():
        budget = charge_call(budget, "free", reflection_answer.tokens_out)
        if reflection_answer.value is not None:
            plan.reflections.append(
                ReflectionNote(
                    actor=actor_id,
                    reflection=reflection_answer.value,
                    memories=work.reflecting[actor_id],
                )
            )
    for actor_id, view in work.views.items():
        strategic_answer = answers.strategic.get(actor_id)
        if strategic_answer is None:
            proposal = follow_through(ctx, view) or fallback_proposal(ctx, view)
        else:
            proposal, update, label = decision_outcome(ctx, view, work.shown[actor_id], strategic_answer)
            budget = charge_call(budget, "free", strategic_answer.tokens_out)
            record_choice(ctx, actor_id, t, label)
            if update is not None:
                plan.intentions.append(update)
        if proposal is not None:
            plan.proposals.append(proposal)
        npc_span = ctx.active_actor_spans.pop(actor_id, None)
        if npc_span is not None:
            ctx.tracer.end_span(
                npc_span,
                output={
                    "ha.proposal": proposal.model_dump(mode="json") if proposal is not None else None,
                    "ha.choice": (
                        strategic_answer.value.model_dump(mode="json")
                        if strategic_answer is not None and strategic_answer.value is not None
                        else None
                    ),
                },
            )
    return budget


async def plan_tick(
    ctx: RunContext,
    gateway: Gateway | None,
    tier: str = "min",
    busy: set[str] | None = None,
    speculated: dict[str, Speculation] | None = None,
) -> TickPlan:
    """Decides every thinking NPC's proposal for the next tick.

    NPCs due a strategic decision get one if the budget allows; the rest follow through on their last
    plan or fall back to rules. Due reflections, NPC-to-NPC exchanges and meeting vote overrides are
    resolved here too. Updates each NPC's scheduling state and the stored budget.

    Args:
        ctx: The live run context, at the end of the previous tick.
        gateway: The LLM gateway, or None to use rule-based cognition only.
        tier: The budget tier name from `tuning.budget`.
        busy: Actors whose proposal for this tick is already decided (a conversation reply);
            their queued proposals keep waiting.
        speculated: Answers computed ahead by `speculate`; used only for an identical request.
    """
    work = prepare_cognition(ctx, gateway, tier)
    answers = (
        await answer_cognition(ctx, gateway, work, speculated)
        if gateway is not None
        else CognitionAnswers(strategic={}, reflected={})
    )
    plan = TickPlan()
    budget = apply_cognition_answers(ctx, work, answers, plan)
    waiting = busy or set()
    for queued in ctx.runtime.queued:
        if queued.actor not in waiting and queued.actor not in answers.strategic:
            plan.proposals = [*(p for p in plan.proposals if p.actor != queued.actor), queued]
    ctx.runtime.queued = [q for q in ctx.runtime.queued if q.actor in waiting]
    if gateway is not None:
        plan.proposals, budget = await resolve_exchanges(
            ctx,
            gateway,
            ExchangeBatch(proposals=plan.proposals, views=work.views),
            budget,
            tier,
        )
        plan.votes = await vote_overrides(ctx, gateway)
        gateway.cassette.discard()
    ctx.runtime.budget = budget
    return plan


def follow_through(ctx: RunContext, view: KnowledgeView) -> Proposal | None:
    """Returns the NPC's next step toward its intention after its last planned action finished or failed (docs/03 §3.1).

    Returns None if the NPC is not following a plan. If there is no clear next step, or the NPC has
    already taken `followup_max_chain` steps, it stops following and a follow-through strategic
    decision is queued instead (when it still has an intention).
    """
    state = ctx.runtime.cognition[view.actor]
    if not state.following:
        return None
    cognition = ctx.tuning.cognition
    option = None
    if view.intention is not None and state.followup_chain < cognition.followup_max_chain:
        tags: dict[str, list[str]] = {d.id: list(d.utility.tags) for d in ctx.content.actions.values()}
        scored = score_options(view, tags, ctx.tuning.utility, ctx.tuning.rolls.notice_base)
        targets = view.intention.targets
        option = follow_through_option(view.known, targets, scored, ctx.content.locations, cognition.followup_margin)
    if option is None:
        due = view.intention is not None
        reason = [FOLLOWUP_TRIGGER] if due else []
        ctx.runtime.cognition[view.actor] = state.model_copy(
            update={
                "following": False,
                "followup_due": due,
                "triggers": [*state.triggers, *reason][-5:],
            }
        )
        return None
    ctx.runtime.cognition[view.actor] = state.model_copy(update={"followup_chain": state.followup_chain + 1})
    proposal = option_proposal(view, option, "strategic", FOLLOWUP_RATIONALE)
    return proposal.model_copy(update={"source": "strategic"})


def record_choice(ctx: RunContext, actor_id: str, t: int, label: str) -> None:
    """Resets the NPC's salience and triggers after a strategic decision at game time `t`.

    Remembers the chosen option's label so the next prompt can discourage repeating it, and starts
    follow-through unless no option was chosen.
    """
    state = ctx.runtime.cognition[actor_id]
    ctx.runtime.cognition[actor_id] = state.model_copy(
        update={
            "salience": 0.0,
            "urgent": False,
            "last_strategic_t": t,
            "followup_chain": 0,
            "following": label != NO_CHOICE,
            "followup_due": False,
            "last_choices": [*state.last_choices, label][-2:],
            "triggers": [],
            "trigger_entities": [],
        }
    )


def new_intention(update: IntentionUpdate, intent_id: str, t: int, ttl: int) -> Intention | None:
    """Builds the intention an update sets, or returns None if the update clears it.

    Args:
        intent_id: The id for the new intention, e.g. `intent:4`.
        t: The current game time.
        ttl: How many game minutes the intention lasts before it expires.
        update: The intended update returned by cognition.
    """
    if update.drop or update.text is None:
        return None
    return Intention(
        id=intent_id,
        actor=update.actor,
        text=update.text,
        targets=update.targets,
        t=t,
        expires_t=t + ttl,
    )
