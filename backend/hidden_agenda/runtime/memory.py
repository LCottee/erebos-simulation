"""Creates NPC memories from perceived events and runs the reflector that summarises them (docs/03 §5).

Each event an NPC perceives can become a short templated memory with an importance score. Every so
often a `reflector` LLM call condenses recent memories into one reflection that cites them by id
(`[mem:12]`). Prompts later retrieve the latest reflection plus the most relevant raw memories.
"""

import re

from hidden_agenda.agents.models import Reflection
from hidden_agenda.agents.prompts import SECTIONS, PromptKit, clock, render_messages
from hidden_agenda.content_schemas.models import MemoryTuning
from hidden_agenda.core.models import Memory, PerceivedEvent, PlayerProfile
from hidden_agenda.epistemics.models import KnowledgeView, MemoryAdded, ProfileUpdated
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P2_SPECULATIVE, CallResult
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.ids import next_id
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.salience import classify, objective_entities_of, trigger_salience
from hidden_agenda.runtime.views import perceived_events
from hidden_agenda.sim.models import Event, StateChange

REFLECTION = "reflection"
REFLECTION_PROFILE = "reflector"
CITATION = re.compile(r"\[(mem:[^\]\s]+)\]")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
TARGET_SLOTS = {"char": "target", "item": "item", "cont": "container", "loc": "location"}


def fill_template(text: str, event: PerceivedEvent, names: dict[str, str]) -> str:
    """Fills a memory template's `{t}`, `{actor}`, `{location}` and target placeholders from the event.

    Each target fills the placeholder for its id prefix (`char:` fills `{target}`, `item:` fills
    `{item}`, and so on); placeholders with no value become empty strings.
    """
    values = {"t": clock(event.t), "actor": names.get(event.actor or "", "someone")}
    values["location"] = names.get(event.location or "", "")
    for target in reversed(event.targets):
        slot = TARGET_SLOTS.get(target.split(":", 1)[0])
        if slot is not None:
            values[slot] = names.get(target, target)
    return text.format_map(
        {k: values.get(k, "") for k in ("t", "actor", "target", "item", "container", "location")}
    )


def forgotten(held: list[Memory], max_kept: int) -> list[str]:
    """Returns the ids of the memories to drop so one more fits under `max_kept`.

    The least important go first, then the oldest. Reflections are never dropped.
    """
    raw = sorted(
        (memory for memory in held if memory.kind != REFLECTION),
        key=lambda m: (m.importance, m.t, m.id),
    )
    return [memory.id for memory in raw[: max(0, len(held) + 1 - max_kept)]]


def memory_changes(ctx: RunContext, tick_events: list[Event]) -> list[StateChange]:
    """Returns one new memory per event an NPC perceived this tick, for event types that have a memory template.

    Importance comes from the event's salience to that NPC (docs/03 §5). An NPC does not remember
    its own actions this way, and the player gets no memories (the player's mind is their own).
    """
    world, minds = ctx.state.world, ctx.state.minds
    names = {a.id: a.name for a in world.actors.values()} | {
        loc.id: loc.name for loc in world.locations.values()
    }
    names |= {item.id: item.name for item in world.items.values()}
    held = {actor_id: list(minds.memories.get(actor_id, [])) for actor_id in world.actors}
    changes: list[StateChange] = []
    for event in perceived_events(tick_events, minds):
        template = ctx.content.memory_templates.get(event.type)
        actor = event.perceiver
        if template is None or actor == ctx.player_id or event.actor == actor:
            continue
        trigger = classify(event, actor, ctx)
        salience = (
            trigger_salience(trigger, objective_entities_of(ctx, actor), ctx.tuning.salience)
            if trigger
            else 0.0
        )
        memory = Memory(
            id=next_id(ctx.runtime.counters, "mem"), actor=actor, t=event.t, kind=template.kind,
            summary=fill_template(template.text, event, names),
            entities={entity for entity in [event.actor, *event.targets] if entity},
            importance=min(1.0, salience / ctx.tuning.memory.importance_scale), event_ids=[event.event_id],
        )  # fmt: skip
        forget = forgotten(held[actor], ctx.tuning.memory.max_kept)
        held[actor] = [*(m for m in held[actor] if m.id not in forget), memory]
        changes.append(MemoryAdded(actor=actor, memory=memory, forget=forget))
    return changes


def retrieve(
    memories: list[Memory], t: int, trigger_entities: list[str], tuning: MemoryTuning
) -> list[Memory]:
    """Picks the memories to show in an NPC's prompt.

    Returns the latest reflection first, then the top `memory.max_retrieved` raw memories scored by
    importance, recency and overlap with the entities of recent triggers. Raw memories the
    reflection already cites are skipped.

    Args:
        memories: All of the NPC's memories.
        t: The current game time (minutes since 00:00 day 1), for recency.
        trigger_entities: Ids mentioned by the NPC's recent salient events.
        tuning: Memory tuning (scoring weights, recency half-life, how many to return).
    """
    reflections = sorted((m for m in memories if m.kind == REFLECTION), key=lambda m: (m.t, m.id))
    latest = reflections[-1:]
    cited = set(latest[0].cites) if latest else set()
    wanted = set(trigger_entities)

    def score(memory: Memory) -> float:
        recency: float = 0.5 ** ((t - memory.t) / tuning.half_life_min)
        overlap = len(set(memory.entities) & wanted) / max(1, len(wanted))
        return (
            tuning.w_importance * memory.importance
            + tuning.w_recency * recency
            + tuning.w_overlap * overlap
        )

    raw = [m for m in memories if m.kind != REFLECTION and m.id not in cited]
    return [*latest, *sorted(raw, key=lambda m: (-score(m), -m.t, m.id))[: tuning.max_retrieved]]


def reflection_input(ctx: RunContext, actor_id: str, state: CognitionState, t: int) -> list[Memory]:
    """Returns the new memories a reflection would summarise, or an empty list if no reflection is due.

    A reflection is due at most every `cognition.reflect_every_min` game minutes, and only once at
    least `memory.reflect_min_memories` raw memories have been added since the last one.
    """
    last = state.last_reflection_t
    if last is not None and t - last < ctx.tuning.cognition.reflect_every_min:
        return []
    fresh = [
        m
        for m in ctx.state.minds.memories.get(actor_id, [])
        if m.kind != REFLECTION and (last is None or m.t > last)
    ]
    return fresh if len(fresh) >= ctx.tuning.memory.reflect_min_memories else []


def reflection_problem(reflection: Reflection, given: set[str]) -> str | None:
    """Returns why a reflection is rejected (it cites no memory, or one it was not given), or None if it is fine.

    The message is sent back to the model for its one retry.
    """
    cited = set(CITATION.findall(reflection.summary))
    unknown = sorted(cited - given)
    if unknown:
        return f"cites memories you were not given: {', '.join(unknown)}"
    return None if cited else "cite a [mem:id] after every sentence"


def cited_summary(summary: str, given: set[str]) -> tuple[str, list[str]]:
    """Keeps only the sentences that cite at least one given memory; returns that text and the cited ids."""
    kept = [
        sentence
        for sentence in SENTENCE_END.split(summary.strip())
        if set(CITATION.findall(sentence)) & given
    ]
    cites = sorted(
        {
            memory_id
            for sentence in kept
            for memory_id in CITATION.findall(sentence)
            if memory_id in given
        }
    )
    return " ".join(kept), cites


async def ask_reflector(
    ctx: RunContext, gateway: Gateway, view: KnowledgeView, memories: list[Memory]
) -> CallResult[Reflection]:
    """Runs one background-priority reflector call over the given memories, capped by `latency.commit_cap_s` seconds."""
    persona = ctx.content.characters[view.actor]
    kit = PromptKit(persona, ctx.tuning.prompt, ctx.tuning.odds, [])
    messages = render_messages(
        ctx.content.prompts[REFLECTION_PROFILE],
        view.model_copy(update={"memories": memories}),
        kit,
        SECTIONS,
    )
    request = build_request(
        REFLECTION_PROFILE, ctx.content.llm.profiles[REFLECTION_PROFILE], P2_SPECULATIVE, view.actor,
        view.known.t, messages, Reflection, "reflection",
    )  # fmt: skip
    given = {memory.id for memory in memories}
    return await gateway.call(
        request,
        Reflection,
        check=lambda r: reflection_problem(r, given),
        timeout_s=ctx.tuning.latency.commit_cap_s,
    )


def reflection_changes(
    ctx: RunContext, actor_id: str, reflection: Reflection, memories: list[Memory]
) -> list[StateChange]:
    """Returns the state changes a reflector answer writes: the reflection memory and any new notes about the player.

    Sentences without a valid citation are dropped; if none remain, nothing is written.
    """
    by_id = {memory.id: memory for memory in memories}
    text, cites = cited_summary(reflection.summary, set(by_id))
    if not cites:
        return []
    memory = Memory(
        id=next_id(ctx.runtime.counters, "mem"), actor=actor_id, t=ctx.state.world.t, kind=REFLECTION, summary=text,
        entities={entity for cited_id in cites for entity in by_id[cited_id].entities}, importance=1.0,
        event_ids=sorted({event_id for cited_id in cites for event_id in by_id[cited_id].event_ids}), cites=cites,
    )  # fmt: skip
    changes: list[StateChange] = [MemoryAdded(actor=actor_id, memory=memory)]
    if reflection.player_notes:
        profile = ctx.state.minds.player_profiles.get(actor_id, PlayerProfile())
        notes = [*profile.notes, *reflection.player_notes][-ctx.tuning.player_model.max_notes :]
        changes.append(
            ProfileUpdated(actor=actor_id, profile=profile.model_copy(update={"notes": notes}))
        )
    return changes
