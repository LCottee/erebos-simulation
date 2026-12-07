"""Reads what the player says aloud to a whole room as structured claims (docs/03 §6, §9).

When the player addresses a room (for example in a meeting) rather than one NPC, an `interpreter`
LLM call turns the words into speech acts. Only the claims among them are kept, and only those that
name public entities and known predicates.
"""

from hidden_agenda.agents.decisions import known_proposition
from hidden_agenda.agents.models import InterpretedSpeech
from hidden_agenda.agents.talker import CLAIM_ACTS
from hidden_agenda.core.models import Proposition
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P0_CONVERSATION, ChatMessage, RequestSpec
from hidden_agenda.runtime.context import RunContext

PROFILE = "interpreter"


def public_names(ctx: RunContext) -> dict[str, str]:
    """Returns names anyone on the station can use, by id: the crew, the rooms and the briefed incident."""
    world = ctx.state.world
    names = {a.id: a.name for a in world.actors.values()} | {loc.id: loc.name for loc in world.locations.values()}
    if ctx.incident is not None:
        names[ctx.incident.id] = "the missing-sample incident"
        names[ctx.incident.item] = world.items[ctx.incident.item].name if ctx.incident.item in world.items else ""
    return names


def interpreter_messages(ctx: RunContext, text: str, names: dict[str, str]) -> list[ChatMessage]:
    """Builds the interpreter prompt from the public names, the predicate list and the player's words.

    It contains no NPC knowledge, so the call cannot leak anything private.
    """
    template = ctx.content.prompts[PROFILE]
    bodies = {
        "names": "\n".join(f"{entity_id}: {name}" for entity_id, name in sorted(names.items())),
        "predicates": ", ".join(sorted(ctx.content.predicates)),
        "said": text,
    }
    parts = [f"{template.headers[name]}\n{bodies[name]}" for name in template.sections]
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join([*parts, template.task.strip()])),
    ]


async def interpret(ctx: RunContext, gateway: Gateway, text: str) -> list[Proposition]:
    """Returns the claims in the player's words to a room.

    Makes one highest-priority (player conversation) LLM call; if it fails, the player made no claims.
    """
    names = public_names(ctx)
    request = build_request(
        RequestSpec(
            profile=PROFILE,
            sampling=ctx.content.llm.profiles[PROFILE],
            priority=P0_CONVERSATION,
            actor=ctx.player_id,
            t=ctx.state.world.t,
        ),
        interpreter_messages(ctx, text, names),
        InterpretedSpeech,
    )
    result = await gateway.call(
        request,
        InterpretedSpeech,
        timeout_s=ctx.tuning.latency.p0_timeout_s,
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )
    acts = result.value.acts if result.value is not None else []
    return [
        prop
        for act in acts
        if act.act in CLAIM_ACTS and (prop := known_proposition(act.prop, set(names), ctx.content)) is not None
    ]
