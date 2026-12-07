"""Writes the run's morning briefing and crew dossier bios (scenario generation step 11, docs/05 §3).

One `flavour` LLM call writes the text from public facts only: names, public roles, manner tags,
rooms and the briefed incident. The answer is rejected if it contains an id or a capitalised name
that is not in the prompt (or the prompt file's `accept_words`), or if it matches the keywords of a
secret dealt in this run. A rejected answer is regenerated up to `generator.flavour_retries` times,
after which the prompt file's template text is used. These calls are recorded like every other.
"""

import re

from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P1_BLOCKING, ChatMessage, RequestSpec
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.scenario.models import BioLine, Flavour

PROFILE = "flavour"
CHECK_FALLBACK = "schema"
ID_TOKEN = re.compile(r"\b[a-z]+:[a-z0-9_]+\b")
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def crew_ids(ctx: RunContext) -> list[str]:
    """Returns the ids of the NPCs that get a dossier bio (everyone but the player), sorted."""
    return sorted(actor.id for actor in ctx.state.world.actors.values() if actor.id != ctx.player_id)


def flavour_messages(ctx: RunContext) -> list[ChatMessage]:
    """Builds the flavour prompt from the crew, the rooms and the briefed incident.

    It deliberately contains no secret, hidden role or overnight event.
    """
    template = ctx.content.prompts[PROFILE]
    world, characters = ctx.state.world, ctx.content.characters
    crew = []
    for actor_id in crew_ids(ctx):
        actor = world.actors[actor_id]
        character = characters[actor_id]
        tags = ", ".join(character.voice_tags)
        crew.append(f"{actor_id}: {actor.name}, {character.public_role}, {character.age_band}, {tags}")
    incident = ctx.incident
    scene = world.locations[incident.scene].name if incident is not None and incident.scene in world.locations else ""
    item = world.items[incident.item].name if incident is not None and incident.item in world.items else ""
    bodies = {
        "crew": "\n".join(crew),
        "places": "\n".join(sorted(loc.name for loc in world.locations.values())),
        "incident": f"{item} is missing from {scene}." if item else "Nothing to report.",
    }
    parts = [f"{template.headers[name]}\n{bodies[name]}" for name in template.sections]
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join([*parts, template.task.strip()])),
    ]


def new_names(text: str, vocabulary: set[str]) -> list[str]:
    """Returns capitalised words in the text that are not in the vocabulary, likely invented names.

    The first word of each sentence is skipped, since it is capitalised anyway.
    """
    found = {
        word
        for sentence in SENTENCE_END.split(text)
        for word in WORD.findall(sentence)[1:]
        if word[0].isupper() and len(word) > 1 and word not in vocabulary
    }
    return sorted(found)


def flavour_problem(ctx: RunContext, flavour: Flavour, prompt: str) -> str | None:
    """Returns why a flavour answer is unusable, or None if it passes.

    The message is sent back to the model for a retry, so it never quotes a secret.
    """
    crew = crew_ids(ctx)
    if sorted(bio.actor for bio in flavour.bios) != crew:
        return f"write exactly one bio for each of: {', '.join(crew)}"
    text = " ".join([flavour.briefing, *(bio.text for bio in flavour.bios)])
    unknown = sorted(set(ID_TOKEN.findall(text)) - set(ID_TOKEN.findall(prompt)))
    if unknown:
        return f"do not write ids or unknown names: {', '.join(unknown)}"
    vocabulary = set(WORD.findall(prompt)) | set(ctx.content.prompts[PROFILE].accept_words)
    invented = new_names(text, vocabulary)
    if invented:
        return f"use only names listed in the input; not: {', '.join(invented)}"
    keywords = [
        keyword for secret_id in sorted(ctx.state.world.secrets) for keyword in ctx.content.secrets[secret_id].keywords
    ]
    if any(re.search(keyword, text) for keyword in keywords):
        return "keep to public roles and manner; leave out anything private"
    return None


def fallback_flavour(ctx: RunContext) -> Flavour:
    """Returns the template briefing and bios from the prompt file, used when the LLM answer fails."""
    alt = ctx.content.prompts[PROFILE].alt_tasks
    world, characters = ctx.state.world, ctx.content.characters
    return Flavour(
        briefing=alt["briefing"],
        bios=[
            BioLine(
                actor=a,
                text=alt["bio"].format(
                    name=world.actors[a].name,
                    public_role=characters[a].public_role,
                    age_band=characters[a].age_band,
                ),
            )
            for a in crew_ids(ctx)
        ],
    )


async def write_flavour(ctx: RunContext, gateway: Gateway) -> Flavour:
    """Runs the flavour pass: one call, regenerated while its answer is rejected, else the template fallback.

    Only invalid answers (schema or check failures) are retried; a timeout or provider error goes
    straight to the fallback.
    """
    messages = flavour_messages(ctx)
    prompt = messages[-1].content
    request = build_request(
        RequestSpec(
            profile=PROFILE,
            sampling=ctx.content.llm.profiles[PROFILE],
            priority=P1_BLOCKING,
            actor=None,
            t=ctx.state.world.t,
        ),
        messages,
        Flavour,
    )
    for _ in range(1 + ctx.tuning.generator.flavour_retries):
        result = await gateway.call(
            request,
            Flavour,
            check=lambda f: flavour_problem(ctx, f, prompt),
            timeout_s=ctx.tuning.latency.flavour_timeout_s,
            run_id=ctx.run_id,
            trace=ctx.active_trace,
        )
        if result.value is not None:
            return result.value
        if result.fallback != CHECK_FALLBACK:
            break
    return fallback_flavour(ctx)
