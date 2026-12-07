"""Produces the NPC's side of each exchange in a conversation with the player (docs/03 §6).

The reply comes from a `talker` LLM call at the highest priority (player conversation). While it
streams, only the decoded `say` text is forwarded to the client, and the last
`talker.stream_holdback_chars` characters are held back so that a guarded secret keyword can be cut
before the player ever sees it (§6.3).
"""

from collections.abc import Callable

from hidden_agenda.agents.models import ConversationTurn, TalkReplyRules
from hidden_agenda.agents.talker import (
    TalkInput,
    TalkOutcome,
    TranscriptEntry,
    check_talker_reply,
    disclosure_modes,
    talker_messages,
)
from hidden_agenda.content_schemas.loader import CREDITOR_TOKEN
from hidden_agenda.core.models import ActionParams, Demand, Proposal, Relationship
from hidden_agenda.epistemics.topics import topic_key
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P0_CONVERSATION, RequestSpec
from hidden_agenda.llm.streaming import FieldStreamer, HoldbackStreamer
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.exchange import bound_demand
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.demands import demand_fits, demand_menu
from hidden_agenda.sim.derived import entity_names
from hidden_agenda.sim.rules.legal import is_offered

SayTokenSink = Callable[[str], None]
PRESSED_EVADES = 2


def talk_input(ctx: RunContext, player_text: str) -> TalkInput:
    """Builds the talker input for the NPC the player is talking to.

    It decides per secret how the NPC may handle it this turn (its disclosure mode). Once the player
    has pressed the same topic `PRESSED_EVADES` times, cover stories turn into evasions.

    Raises:
        ValueError: If no conversation is open.
    """
    world = ctx.state.world
    conversation = world.conversation
    if conversation is None:
        msg = "no open conversation"
        raise ValueError(msg)
    partner = conversation.partner
    view = build_knowledge_view(
        ctx, partner, ctx.runtime.cognition.get(partner, CognitionState()), conversation.started_t
    )
    keywords = {secret_id: definition.keywords for secret_id, definition in ctx.content.secrets.items()}
    modes = disclosure_modes(view, player_text, keywords, ctx.tuning.disclosure)
    times_pressed = conversation.topics_asked.get(topic_key(entity_names(world), player_text), 0)
    if times_pressed >= PRESSED_EVADES:
        modes = {secret_id: "evade" if mode == "cover" else mode for secret_id, mode in modes.items()}
    if any("incident_theft" in secret.tags and modes.get(secret.id) != "reveal" for secret in view.secrets):
        view = view.model_copy(update={"intention": None})
    return TalkInput(
        view=view,
        persona=ctx.content.characters[partner],
        player_text=player_text,
        transcript=[
            TranscriptEntry(speaker=world.actors[line.speaker].name, text=line.text) for line in conversation.transcript
        ],
        patience=conversation.patience,
        modes=modes,
    )


def canned_reply(_talk: TalkInput, lines: list[str], end: bool, emotion: str) -> TalkOutcome:
    """Returns a reply written by rules instead of the LLM: the first given voice line, or "..." if there is none."""
    return TalkOutcome(say=lines[0] if lines else "...", emotion=emotion, end=end)


async def npc_reply(
    ctx: RunContext, gateway: Gateway | None, player_text: str, on_say: SayTokenSink | None
) -> TalkOutcome:
    """Gets the NPC's reply to the player's line.

    An NPC out of patience (and not afraid of the player) ends the conversation with an exit line.
    Without a gateway, or if the talker call fails, the NPC answers with a stall line.

    Args:
        ctx: The live run context, with an open conversation.
        gateway: The LLM gateway, or None to play with rules only.
        player_text: What the player just said.
        on_say: Called with each new piece of the reply's `say` text as it streams in.
    """
    talk = talk_input(ctx, player_text)
    talk_trace = ctx.tracer.start_trace(
        ctx.run_id,
        f"talk:{talk.view.actor}",
        {
            "ha.actor": talk.view.actor,
            "ha.player_text_length": len(player_text),
            "ha.game_time": ctx.state.world.t,
        },
    )
    afraid = talk.view.relationships.get(ctx.player_id, Relationship()).fear >= ctx.tuning.disclosure.reveal_fear
    if talk.patience <= 0 and not afraid:
        outcome = canned_reply(talk, talk.persona.exit_lines, end=True, emotion="frown")
        ctx.tracer.end_trace(talk_trace, output={"ha.outcome": "exit"})
        return outcome
    if gateway is None:
        outcome = canned_reply(talk, talk.persona.stall_lines, end=False, emotion="neutral")
        ctx.tracer.end_trace(talk_trace, output={"ha.outcome": "rules_only"})
        return outcome
    examples = talk.persona.example_lines
    example = examples[len(talk.transcript) % len(examples)] if examples else ""
    content = ctx.content
    messages = talker_messages(content.prompts["talker"], talk, ctx.tuning.prompt, ctx.tuning.talker, example)
    request = build_request(
        RequestSpec(
            profile="talker",
            sampling=content.llm.profiles["talker"],
            priority=P0_CONVERSATION,
            actor=talk.view.actor,
            t=ctx.state.world.t,
        ),
        messages,
        ConversationTurn,
    )
    streamer = FieldStreamer("say")
    keywords = {secret_id: definition.keywords for secret_id, definition in content.secrets.items()}
    blocked = [
        keyword for secret_id, mode in talk.modes.items() if mode != "reveal" for keyword in keywords.get(secret_id, [])
    ]
    holdback = HoldbackStreamer(ctx.tuning.talker.stream_holdback_chars, blocked)

    def forward(raw: str) -> None:
        text = holdback.feed(streamer.feed(raw))
        if text and on_say is not None:
            on_say(text)

    result = await gateway.call(
        request,
        ConversationTurn,
        timeout_s=ctx.tuning.latency.p0_timeout_s,
        on_token=forward,
        run_id=ctx.run_id,
        trace=talk_trace,
    )
    if result.value is None:
        outcome = canned_reply(talk, talk.persona.stall_lines, end=False, emotion="neutral")
        ctx.tracer.end_trace(talk_trace, output={"ha.outcome": "fallback"})
        return outcome
    outcome = check_talker_reply(
        result.value,
        talk,
        keywords,
        content,
        TalkReplyRules(
            leave_below=ctx.tuning.talker.leave_below,
            accept_words=content.prompts["talker"].accept_words,
            refuse_words=content.prompts["talker"].refuse_words,
        ),
    )
    tail = "" if outcome.slipped else holdback.flush()
    if tail and on_say is not None:
        on_say(tail)
    ctx.tracer.end_trace(
        talk_trace,
        output={"ha.outcome": "reply", "ha.end": outcome.end},
    )
    return outcome


def fulfilling_proposal(ctx: RunContext, actor_id: str, demand: Demand, creditor: str) -> Proposal | None:
    """Returns the action that meets a demand, if one is legal for the actor right now, else None (docs/04 §6).

    Args:
        actor_id: The NPC who agreed to the demand.
        demand: What was asked for, e.g. to give an item.
        creditor: The actor the demand is owed to.
        ctx: The active run or rule context.
    """
    known = build_known_world(ctx.state, actor_id, ctx.incident)
    rules = ctx.rules()
    for definition in sorted(ctx.content.actions.values(), key=lambda d: d.id):
        if definition.fulfils is None or definition.fulfils.kind != demand.kind:
            continue
        bind = definition.fulfils.bind
        values = {
            param: creditor if source == CREDITOR_TOKEN else getattr(demand, source) for param, source in bind.items()
        }
        proposal = Proposal(
            actor=actor_id, def_id=definition.id, params=ActionParams.model_validate(values),
            intent_id=None, rationale=None, causes=[], source="reactive",
        )  # fmt: skip
        if None not in values.values() and is_offered(rules, proposal, known):
            return proposal
    return None


def exchange_proposals(ctx: RunContext, player_say: Proposal, outcome: TalkOutcome) -> tuple[Proposal, list[Proposal]]:
    """Turns one conversation exchange into proposals for the tick.

    Returns the player's `say` proposal, updated with the claims the NPC understood, and the NPC's
    reply proposals. The first request of the player's that the NPC accepted and that is on the
    player's demand menu is attached to the reply as its demand (the executor turns it into a
    commitment). If the NPC can meet it straight away, the fulfilling action is queued for the
    NPC's next free tick.
    """
    world = ctx.state.world
    partner = world.conversation.partner if world.conversation else ""
    menu = demand_menu(world, ctx.player_id, build_known_world(ctx.state, ctx.player_id, ctx.incident))
    bound = [
        d for ref in outcome.accepted if (d := bound_demand(ref, menu)) is not None and demand_fits(world, d, partner)
    ]
    demand = bound[0] if bound else None
    heard = player_say.params.model_copy(update={"claims": outcome.player_claims})
    reply = Proposal(
        actor=partner,
        def_id="say",
        params=heard.model_copy(update={"text": outcome.say, "claims": outcome.npc_claims, "demand": demand}),
        intent_id=None,
        rationale=None,
        causes=[],
        source="strategic",
    )
    fulfilling_action = fulfilling_proposal(ctx, partner, demand, ctx.player_id) if demand is not None else None
    if fulfilling_action is not None:
        ctx.runtime.queued.append(fulfilling_action)
    return player_say.model_copy(update={"params": heard}), [reply]
