"""Tests NPC memories of perceived events and the reflector that summarises them (docs/03 §5).

The reflector is a model call that condenses an NPC's memories into a summary. Every sentence must cite a
real memory id like `[mem:3]`; uncited sentences are dropped, and a summary citing an unknown memory is rejected.
"""

import asyncio
import json
import re

from hidden_agenda.core.models import ActionParams
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, step_tick
from tests.builders import WorldBuilder, content

OKAFOR = "char:okafor"
BRANDT = "char:brandt"
SUMMARY = "Brandt keeps pacing in and out of the mess"


def pacing(ticks: int, max_kept: int = 40) -> RunContext:
    """Starts a run where Brandt walks between the mess and corridor A every five minutes while Okafor watches.

    Args:
        ticks: How many moves Brandt makes.
        max_kept: How many memories each NPC keeps.
    """
    builder = WorldBuilder.start()
    for actor in builder.world.actors:
        builder = builder.at(actor, "loc:quarters")
    builder = builder.at(OKAFOR, "loc:mess").at(BRANDT, "loc:mess")
    ctx = new_run(content(), builder.build(), 1)
    ctx.tuning = ctx.tuning.model_copy(
        update={"memory": ctx.tuning.memory.model_copy(update={"max_kept": max_kept})}
    )
    start = ctx.state.world.t + ctx.tuning.rules.tick_min
    rooms = ["loc:corridor_a", "loc:mess"]
    ctx.scripts = [
        ScriptStep(
            at_t=start + index * 5,
            actor=BRANDT,
            def_id="move",
            params=ActionParams(location=rooms[index % 2]),
        )
        for index in range(ticks)
    ]
    return ctx


def test_memories_accumulate_from_perceived_events_and_are_capped() -> None:
    """Okafor keeps only the newest three memories of Brandt's moves, and nobody keeps memories of others' actions
    unseen.
    """
    ctx = pacing(ticks=8, max_kept=3)
    last_move = ctx.scripts[-1].at_t

    for _ in range(9):
        step_tick(ctx, None, TickPlan(proposals=[]))

    memories = ctx.state.minds.memories[OKAFOR]
    assert len(memories) == 3
    assert [memory.t for memory in memories] == [last_move - 10, last_move - 5, last_move]
    assert all(
        "Saw Felix Brandt go to" in memory.summary and memory.event_ids for memory in memories
    )
    assert BRANDT not in ctx.state.minds.memories or all(
        memory.actor == BRANDT for memory in ctx.state.minds.memories[BRANDT]
    )


def reflect_with(citation: str) -> tuple[RunContext, MockProvider]:
    """Builds up Okafor's memories, then runs a reflection and a strategist call.

    Args:
        citation: "real" to have the reflection cite a memory Okafor has, anything else to cite an unknown one.
    """
    ctx = pacing(ticks=4)
    ctx.state.world.actors[OKAFOR].controller = "llm"
    for _ in range(5):
        step_tick(ctx, None, TickPlan(proposals=[]))

    def reflector(request: LlmRequest) -> str:
        given = re.findall(r"\[(mem:\d+)\]", request.messages[-1].content)
        cite = given[0] if citation == "real" else "mem:999"
        return json.dumps(
            {"summary": f"{SUMMARY} [{cite}]. Something else entirely.", "player_notes": []}
        )

    def strategist(request: LlmRequest) -> str:
        return json.dumps({"thought": "Hm.", "choice": "A"})

    mock = MockProvider(responders={"Reflection": reflector, "StrategicDecision": strategist})
    gateway = Gateway(mock, Cassette(), "mock", ctx.content.llm.repair_message, parallel=2)
    ctx.runtime.cognition = {}
    ctx.scripts = []
    asyncio.run(advance(ctx, 5, gateway=gateway))
    ctx.runtime.cognition[OKAFOR] = ctx.runtime.cognition[OKAFOR].model_copy(
        update={"last_strategic_t": None}
    )
    asyncio.run(advance(ctx, 5, gateway=gateway))
    return ctx, mock


def test_a_reflection_feeds_the_next_strategist_prompt_and_drops_uncited_sentences() -> None:
    """A well-cited reflection is stored without its uncited sentence and appears in the next strategist prompt."""
    ctx, mock = reflect_with("real")

    reflections = [
        memory for memory in ctx.state.minds.memories[OKAFOR] if memory.kind == "reflection"
    ]
    prompts = [
        call.messages[-1].content for call in mock.calls if call.schema_name == "StrategicDecision"
    ]
    assert [reflection.summary.split(" [")[0] for reflection in reflections] == [SUMMARY]
    assert "Something else" not in reflections[0].summary
    assert reflections[0].cites
    assert f"Your summary so far: {SUMMARY}." in prompts[-1]


def test_a_reflection_citing_an_unknown_memory_is_rejected_and_raw_memories_stay() -> None:
    """A reflection citing an unknown memory is retried, then dropped, and the prompt shows the raw memories."""
    ctx, mock = reflect_with("fake")

    memories = ctx.state.minds.memories[OKAFOR]
    prompts = [
        call.messages[-1].content for call in mock.calls if call.schema_name == "StrategicDecision"
    ]
    assert sum(1 for call in mock.calls if call.schema_name == "Reflection") == 2
    assert not any(memory.kind == "reflection" for memory in memories)
    assert "Your summary so far" not in prompts[-1]
    assert "Felix Brandt" in prompts[-1]
