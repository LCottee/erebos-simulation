"""Resolves conversations between two NPCs as structured exchanges, writing prose only when needed (docs/03 §7).

An exchange runs in steps: each NPC privately states what it wants from the talk (one `negotiator`
call each), questions are answered by a rule, any request, offer or threat gets one response call
from the other NPC, and spoken prose is rendered lazily. Each negotiator call sees only its own
NPC's `KnowledgeView`. The result travels on the `converse` proposal as an `ExchangePlan`, and the
action's executor writes it to the world. Prose is only rendered when the player heard the exchange
live (in the room, or through a bug or eavesdropping) or when the debrief asks for it.
"""

import asyncio
from typing import Literal, get_args

from hidden_agenda.agents.decisions import known_proposition
from hidden_agenda.agents.exchange import answer_ask, demand_text
from hidden_agenda.agents.models import ConversationIntent, ExchangeProse, ExchangeResponse
from hidden_agenda.agents.prompts import PromptKit, render_messages
from hidden_agenda.core.models import (
    ConversationRecord,
    Demand,
    DemandKind,
    DemandRef,
    ExchangePlan,
    Proposal,
    Proposition,
    PropositionRef,
    ProseLine,
    PublicConversationRecord,
    PublicLine,
)
from hidden_agenda.epistemics.models import KnowledgeView
from hidden_agenda.llm.budget import can_spend, charge_call
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P1_BLOCKING, BudgetState, CallResult, ChatMessage, RequestSpec
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState, ExchangeBatch, NegotiatorTask
from hidden_agenda.sim.demands import demand_menu
from hidden_agenda.sim.models import ConversationRecorded, Event

NEGOTIATOR = "negotiator"
RESPOND = "respond"
SCRIPTWRITER = "scriptwriter"
EXCHANGE_DEF = "converse"
HUMAN = "human"
EVASION = "evasion"
HEARD_VIA: dict[str, Literal["live_audio", "bug", "recording"]] = {
    "sight": "live_audio",
    "audio": "bug",
}
DEMAND_LINES = ("request", "offer", "threaten")


def task_fields(ctx: RunContext, partner: KnowledgeView | str, view: KnowledgeView) -> dict[str, str]:
    """Builds fields shared by negotiator tasks.

    Returns the prompt placeholders both negotiator tasks share: the partner's name and id, and the
    allowed demand kinds and predicates.

    Args:
        partner: The other NPC, as its view or its actor id.
        view: The view of the NPC the prompt is for.
        ctx: The active run or rule context.
    """
    partner_id = partner if isinstance(partner, str) else partner.actor
    return {
        "partner": view.names.get(partner_id, partner_id),
        "partner_id": partner_id,
        "demands": ", ".join(get_args(DemandKind)),
        "predicates": ", ".join(sorted(ctx.content.predicates)),
    }


async def ask_negotiator[T: ConversationIntent | ExchangeResponse](
    ctx: RunContext,
    gateway: Gateway,
    view: KnowledgeView,
    task: NegotiatorTask[T],
) -> CallResult[T]:
    """Makes one negotiator call for one participant, which the coming tick waits for.

    The task asks for an opening intent when it has no `heard` text, or a response when it does.
    """
    template = ctx.content.prompts[NEGOTIATOR]
    kit = PromptKit(ctx.content.characters[view.actor], ctx.tuning.prompt, ctx.tuning.odds, [])
    fields = task_fields(ctx, task.partner, view) | {"heard": task.heard or ""}
    task_text = template.alt_tasks[RESPOND] if task.heard is not None else None
    messages = render_messages(template, view, kit, task_text, fields)
    request = build_request(
        RequestSpec(
            profile=NEGOTIATOR,
            sampling=ctx.content.llm.profiles[NEGOTIATOR],
            priority=P1_BLOCKING,
            actor=view.actor,
            t=view.known.t,
            budget_kind="exchanges",
        ),
        messages,
        task.output,
    )
    return await gateway.call(
        request,
        task.output,
        timeout_s=ctx.tuning.latency.commit_cap_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )


def bound_demand(ref: DemandRef | None, menu: list[Demand]) -> Demand | None:
    """Returns the menu demand that matches every field of the model's reference, or None if none does."""
    if ref is None:
        return None
    wanted = ref.model_dump()
    return next((d for d in menu if all(getattr(d, key) == value for key, value in wanted.items())), None)


def claim_props(
    refs: list[PropositionRef],
    view: KnowledgeView,
    ctx: RunContext,
) -> list[Proposition]:
    """Converts model claim references to known propositions.

    Converts the model's claim references to propositions, dropping any that name an entity the speaker
    does not know or an unlisted predicate.
    """
    return [prop for ref in refs if (prop := known_proposition(ref, set(view.names), ctx.content)) is not None]


async def resolve_exchange(
    ctx: RunContext, gateway: Gateway, proposal: Proposal, me: KnowledgeView, them: KnowledgeView
) -> Proposal:
    """Resolves one NPC-to-NPC exchange and returns the `converse` proposal with its `ExchangePlan` attached.

    `me` is the NPC who started the conversation and `them` its partner. If any call fails, that
    side shares nothing, asks nothing and refuses everything.
    """
    world = ctx.state.world
    opening: tuple[CallResult[ConversationIntent], CallResult[ConversationIntent]] = await asyncio.gather(
        ask_negotiator(
            ctx,
            gateway,
            me,
            NegotiatorTask(partner=them.actor, output=ConversationIntent),
        ),
        ask_negotiator(
            ctx,
            gateway,
            them,
            NegotiatorTask(partner=me.actor, output=ConversationIntent),
        ),
    )
    intents = [result.value or ConversationIntent(goal="") for result in opening]
    lines: list[PublicLine] = []
    touchy: list[int] = []
    for speaker, intent in ((me, intents[0]), (them, intents[1])):
        lines += [
            PublicLine(speaker=speaker.actor, act="share", prop=p)
            for p in claim_props([s.prop for s in intent.share], speaker, ctx)
        ]
    for asker, answerer, intent in ((me, them, intents[0]), (them, me, intents[1])):
        for ask in claim_props(intent.ask, asker, ctx):
            reply = answer_ask(answerer, ask, asker.actor, ctx.tuning.disclosure)
            lines.append(PublicLine(speaker=asker.actor, act="ask", prop=ask))
            if reply.touchy:
                touchy.append(len(lines))
            act = "evade" if reply.prop is None else "answer"
            lines.append(PublicLine(speaker=answerer.actor, act=act, prop=reply.prop))
            if act == "evade":
                raise_salience(ctx, asker.actor)
    asked = {
        "request": bound_demand(intents[0].request, demand_menu(world, me.actor, me.known)),
        "offer": bound_demand(intents[0].offer, demand_menu(world, them.actor, me.known)),
        "threaten": bound_demand(intents[0].threat, demand_menu(world, me.actor, me.known)),
    }
    made = [PublicLine(speaker=me.actor, act=act, demand=d) for act, d in asked.items() if d is not None]
    lines += made
    if made or touchy:
        heard = (
            "; ".join(f"{line.act} {demand_text(them, line.demand)}" for line in made)
            or "a question you would rather avoid"
        )
        response = (
            await ask_negotiator(
                ctx,
                gateway,
                them,
                NegotiatorTask(partner=me.actor, output=ExchangeResponse, heard=heard),
            )
        ).value
        decision = response.decision if response is not None else "refuse"
        if made:
            lines.append(PublicLine(speaker=them.actor, act="accept" if decision == "accept" else "refuse"))
        answer = known_proposition(response.answer, set(them.names), ctx.content) if response is not None else None
        if decision == "answer" and answer is not None and touchy:
            lines[touchy[0]] = PublicLine(speaker=them.actor, act="answer", prop=answer)
    plan = ExchangePlan(goals={me.actor: intents[0].goal, them.actor: intents[1].goal}, lines=lines)
    return proposal.model_copy(update={"params": proposal.params.model_copy(update={"exchange": plan})})


def raise_salience(ctx: RunContext, actor_id: str) -> None:
    """Raises the asker's salience by `salience.base.evasion` after its question was evaded."""
    state = ctx.runtime.cognition.get(actor_id)
    if state is not None:
        bump = ctx.tuning.salience.base[EVASION]
        ctx.runtime.cognition[actor_id] = state.model_copy(update={"salience": state.salience + bump})


async def resolve_exchanges(
    ctx: RunContext,
    gateway: Gateway,
    batch: ExchangeBatch,
    budget: BudgetState,
    caps_tier: str,
) -> tuple[list[Proposal], BudgetState]:
    """Resolves every NPC-to-NPC `converse` proposal this tick that the exchange budget allows.

    Args:
        batch: This tick's proposals and the knowledge views already built for its actors.
        budget: The LLM budget for the current time bucket.
        caps_tier: The budget tier name from `tuning.budget`, e.g. `min`.

        ctx: The active run or rule context.
        gateway: The language-model gateway.

    Returns:
        The proposals with resolved exchanges substituted in place, and the updated budget.
    """
    proposals, views = batch.proposals, batch.views
    actors = ctx.state.world.actors
    caps = getattr(ctx.tuning.budget, caps_tier)
    chosen: list[int] = []
    for index, proposal in enumerate(proposals):
        target = proposal.params.target or ""
        npc_pair = proposal.def_id == EXCHANGE_DEF and target in actors and proposal.actor in views
        if (
            npc_pair
            and HUMAN not in {actors[proposal.actor].controller, actors[target].controller}
            and can_spend(budget, "exchanges", caps)
        ):
            chosen.append(index)
            budget = charge_call(budget, "exchanges", 0)
    t = ctx.state.world.t
    for target in sorted({proposals[i].params.target or "" for i in chosen} - set(views)):
        views[target] = build_knowledge_view(ctx, target, ctx.runtime.cognition.get(target, CognitionState()), t)
    resolved = await asyncio.gather(
        *(
            resolve_exchange(
                ctx,
                gateway,
                proposals[i],
                views[proposals[i].actor],
                views[proposals[i].params.target or ""],
            )
            for i in chosen
        )
    )
    result = list(proposals)
    for index, proposal in zip(chosen, resolved, strict=True):
        result[index] = proposal
    return result, budget


def public_record(record: ConversationRecord) -> PublicConversationRecord:
    """Returns what a listener could have heard: the lines in order, without sincerity or private decisions."""
    return PublicConversationRecord(
        id=record.id, participants=record.participants, location=record.location, channel=record.channel,
        t_start=record.t_start, lines=record.lines, prose=record.prose,
    )  # fmt: skip


def heard_records(ctx: RunContext, events: list[Event]) -> list[tuple[Event, ConversationRecord]]:
    """Returns the NPC exchanges recorded in these events that the player heard live (in person or through a bug)."""
    return [
        (event, change.record)
        for event in events
        for change in event.changes
        if isinstance(change, ConversationRecorded)
        and any(p.actor == ctx.player_id and p.channel in HEARD_VIA for p in event.perceived_by)
    ]


def line_words(line: PublicLine, names: dict[str, str]) -> str:
    """Renders one public exchange line as plain words using public names, e.g. "share: Hale took ERB-7"."""
    prop = line.prop
    said = ""
    if prop is not None:
        parts = [
            names.get(prop.subject, prop.subject),
            prop.predicate.replace("_", " "),
            names.get(prop.object or "", prop.object or ""),
        ]
        said = ("not " if prop.negated else "") + " ".join(word for word in parts if word)
    demand = line.demand
    targets = (demand.target, demand.item, demand.secret, demand.access_tag) if demand else ()
    wanted = (
        f"{demand.kind.replace('_', ' ')} {' '.join(names.get(entity, entity) for entity in targets if entity)}"
        if demand
        else ""
    )
    return f"{line.act}: {said or wanted.strip()}".rstrip(": ")


def public_names(ctx: RunContext) -> dict[str, str]:
    """Returns the names anyone on the station uses, by id: crew, rooms and items."""
    world = ctx.state.world
    return (
        {actor.id: actor.name for actor in world.actors.values()}
        | {loc.id: loc.name for loc in world.locations.values()}
        | {item.id: item.name for item in world.items.values()}
    )


def scene_messages(ctx: RunContext, record: PublicConversationRecord, goals: dict[str, str]) -> list[ChatMessage]:
    """Builds the scriptwriter prompt from the public record, both NPCs' goals and their public personas only."""
    template = ctx.content.prompts[SCRIPTWRITER]
    names = public_names(ctx)
    personas = [ctx.content.characters[actor_id] for actor_id in record.participants]
    bodies = {
        "people": "\n".join(
            f"{a} ({p.name}, {p.public_role}). Voice: {p.voice.strip()}"
            for a, p in zip(record.participants, personas, strict=True)
        ),
        "goals": "\n".join(f"{names[a]}: {goals.get(a, '') or 'nothing in particular'}" for a in record.participants),
        "exchange": "\n".join(f"{names[line.speaker]}: {line_words(line, names)}" for line in record.lines)
        or "Small talk.",
    }
    parts = [f"{template.headers[name]}\n{bodies[name]}" for name in template.sections]
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join([*parts, template.task.strip()])),
    ]


def template_prose(ctx: RunContext, record: PublicConversationRecord) -> list[ProseLine]:
    """Returns the fallback scene: one canned spoken line per public line, from the scriptwriter file's templates."""
    names = public_names(ctx)
    line_templates = ctx.content.prompts[SCRIPTWRITER].alt_tasks
    prose: list[ProseLine] = []
    for line in record.lines:
        words = line_words(line, names).partition(": ")[2]
        prose.append(ProseLine(speaker=line.speaker, text=line_templates[line.act].format(prop=words, demand=words)))
    return prose


async def render_exchange_prose(
    ctx: RunContext, gateway: Gateway, record: ConversationRecord, priority: int = P1_BLOCKING
) -> list[ProseLine]:
    """Returns the scene's spoken lines written by the scriptwriter, or the template lines if the call fails.

    Args:
        record: The recorded exchange.
        priority: The LLM queue priority; defaults to the level for calls the tick loop waits on.
        ctx: The active run or rule context.
        gateway: The language-model gateway.
    """
    public = public_record(record)
    participants = set(record.participants)
    request = build_request(
        RequestSpec(
            profile=SCRIPTWRITER,
            sampling=ctx.content.llm.profiles[SCRIPTWRITER],
            priority=priority,
            actor=None,
            t=ctx.state.world.t,
        ),
        scene_messages(ctx, public, {}),
        ExchangeProse,
    )
    result = await gateway.call(
        request,
        ExchangeProse,
        check=lambda p: next(
            (f"unknown speaker {line.speaker}" for line in p.lines if line.speaker not in participants),
            None,
        ),
        timeout_s=ctx.tuning.latency.commit_cap_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )
    if result.value is None:
        return template_prose(ctx, public)
    return [ProseLine(speaker=line.speaker, text=line.text) for line in result.value.lines]
