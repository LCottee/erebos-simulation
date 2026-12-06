"""Tests the architectural invariants from AGENTS.md that the headless simulation can check (docs/09 §7).

Invariant 2 (epistemic firewall) is in test_import_contracts.py; invariant 4 (replay) is in
test_golden.py and test_state.py; invariant 7 (latency) is in test_llm_gateway.py; invariant 9
(content is data) is in test_content_not_hardcoded.py.
"""

import ast
from pathlib import Path

from pydantic import BaseModel

from hidden_agenda.api.dto import player
from hidden_agenda.epistemics.models import FactAdded
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import step_tick
from tests.builders import WorldBuilder, content, proposal
from tests.test_golden import run_to_end

PACKAGE = Path(__file__).resolve().parents[1] / "hidden_agenda"
STATE_WRITERS = {"apply_event", "apply_change", "apply_mind_change"}
ALLOWED_WRITERS = {"sim/apply.py", "runtime/committing.py"}
FORBIDDEN_WIRE_WORDS = ("fact", "belief", "intention", "rationale", "sincere", "relationship")
MINDS_STEP_TYPES = {"beliefs_updated", "inference", "relationships_updated"}


def test_1_only_apply_writes_state_and_only_runtime_calls_it() -> None:
    """Invariant 1: the state-writing functions are called only from `sim/apply.py` and `runtime/committing.py`."""
    callers = set()
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in STATE_WRITERS
            ):
                callers.add(path.relative_to(PACKAGE).as_posix())

    assert callers <= ALLOWED_WRITERS


def test_5_every_fact_comes_from_the_scenario_or_an_executed_event() -> None:
    """Invariant 5: every fact was created by the scenario or by an executed action event, never by belief updates."""
    ctx = run_to_end()
    by_id = {event.id: event for event in ctx.events}

    for fact in ctx.state.minds.facts.values():
        if fact.created_by == "scenario":
            continue
        event = by_id[fact.created_by]
        assert event.type not in MINDS_STEP_TYPES
        assert any(
            isinstance(change, FactAdded) and change.fact.id == fact.id for change in event.changes
        )


def test_6_every_event_after_the_first_names_earlier_causes() -> None:
    """Invariant 6: every event except the first lists its causes, and every cause is an earlier event."""
    ctx = run_to_end()
    seen: set[str] = set()

    for index, event in enumerate(ctx.events):
        if index > 0:
            assert event.causes, event.type
        assert set(event.causes) <= seen, event.type
        seen.add(event.id)


def test_8_player_commands_take_the_same_path_as_npcs() -> None:
    """Invariant 8: a player move is logged as a command and validated like an NPC move, so a blocked door fails it."""
    world = WorldBuilder.start().at("char:player", "loc:corridor_a").build()
    ctx = new_run(content(), world, 1)

    step_tick(ctx, proposal("char:player", "move", location="loc:plant"))
    step_tick(ctx, proposal("char:player", "move", location="loc:control"))

    command, *_ = ctx.events
    moves = [event for event in ctx.events if event.type == "move"]
    assert command.type == "command"
    assert moves[0].outcome == "failure"
    assert moves[0].text == "failed door_state"
    assert command.id in moves[0].causes
    assert moves[1].outcome == "success"


def property_names(schema: object) -> set[str]:
    """Collects every property name declared anywhere in a JSON schema, including nested definitions."""
    if isinstance(schema, dict):
        own = (
            set(schema.get("properties", {}))
            if isinstance(schema.get("properties"), dict)
            else set()
        )
        return own.union(*(property_names(value) for value in schema.values()))
    if isinstance(schema, list):
        return set().union(*(property_names(item) for item in schema))
    return set()


def test_3_player_models_have_no_truth_fields() -> None:
    """Invariant 3: no player-facing DTO has a field named after hidden truth such as facts, beliefs or intentions."""
    models = [
        value
        for value in vars(player).values()
        if isinstance(value, type)
        and issubclass(value, BaseModel)
        and value.__module__ == player.__name__
    ]
    names = set().union(*(property_names(model.model_json_schema()) for model in models))

    leaks = sorted(name for name in names for word in FORBIDDEN_WIRE_WORDS if word in name)
    assert leaks == []
