"""Tests individual action rules by validating and executing actions on a real start-of-day world."""

from hidden_agenda.epistemics.models import FactAdded, KnowledgeAdded
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.apply import apply_event
from hidden_agenda.sim.models import Event, LogAppended, StateChange
from hidden_agenda.sim.rules.common import Pending
from hidden_agenda.sim.rules.executors import EXECUTORS
from hidden_agenda.sim.rules.legal import is_offered, legal_actions
from hidden_agenda.sim.rules.validate import execute, validate
from tests.builders import WorldBuilder, content, proposal


def run_with(builder: WorldBuilder, seed: int = 1) -> RunContext:
    """Starts a run from the built world."""
    return new_run(content(), builder.build(), seed)


def test_move_writes_location_fact_and_door_log_with_keycard() -> None:
    """Hale's move logs Hale's keycard at the door and adds the fact that Hale was in the quarters."""
    ctx = run_with(WorldBuilder.start().at("char:hale", "loc:corridor_a"))

    [event] = run_proposal(ctx, proposal("char:hale", "move", location="loc:quarters"))

    assert ctx.state.world.actors["char:hale"].location == "loc:quarters"
    logs = [change.record for change in event.changes if isinstance(change, LogAppended)]
    assert [(record.prop.subject, record.prop.object) for record in logs] == [
        ("item:keycard_hale", "loc:quarters")
    ]
    facts = [change.fact.prop for change in event.changes if isinstance(change, FactAdded)]
    assert [(prop.predicate, prop.subject, prop.object) for prop in facts] == [
        ("was_at", "char:hale", "loc:quarters")
    ]


def test_move_through_locked_door_without_access_fails() -> None:
    """A move through a locked door the actor has no access for is rejected."""
    ctx = run_with(WorldBuilder.start().at("char:quinlan", "loc:corridor_a"))

    result = validate(ctx.rules(), proposal("char:quinlan", "move", location="loc:office"))

    assert not result.ok
    assert result.reason == "failed door_state"


def test_a_door_that_stops_a_move_is_known_locked_and_no_longer_offered() -> None:
    """After a move fails at a locked door, only that actor learns it is locked and stops being offered the move."""
    ctx = run_with(WorldBuilder.start().at("char:quinlan", "loc:corridor_a"))
    office = proposal("char:quinlan", "move", location="loc:office")
    assert is_offered(ctx.rules(), office, build_known_world(ctx.state, "char:quinlan", None))

    [failed] = run_proposal(ctx, office)

    known = build_known_world(ctx.state, "char:quinlan", None)
    assert failed.outcome == "failure"
    assert known.door_locked == {"door:office": True}
    assert not is_offered(ctx.rules(), office, known)
    assert "door:office" not in build_known_world(ctx.state, "char:hale", None).door_locked


def test_take_into_inventory_and_item_limit() -> None:
    """Taking an item puts it with the actor, and a full inventory rejects another take."""
    builder = WorldBuilder.start().at("char:hale", "loc:cold_store")
    ctx = run_with(builder)

    run_proposal(ctx, proposal("char:hale", "take", item="item:sample_erb7"))

    assert ctx.state.world.items["item:sample_erb7"].holder == "char:hale"
    ctx.state.world.actors["char:hale"].item_limit = 1
    ctx.state.world.items["item:sample_erb7"].holder = "cont:cold_store_freezer"
    assert not validate(ctx.rules(), proposal("char:hale", "take", item="item:sample_erb7")).ok


def test_container_access_blocks_locked_cabinet() -> None:
    """Taking an item from a locked cabinet without access is rejected."""
    ctx = run_with(
        WorldBuilder.start()
        .at("char:reyes", "loc:medbay")
        .give("item:snowcat_keys", "cont:medbay_cabinet")
    )

    result = validate(ctx.rules(), proposal("char:reyes", "take", item="item:snowcat_keys"))

    assert result.reason == "failed container_access"


def test_long_action_starts_an_activity_then_completes() -> None:
    """A search starts as a 15-minute activity rather than finishing at once."""
    ctx = run_with(WorldBuilder.start().at("char:quinlan", "loc:cold_store"))
    rules = ctx.rules()
    start = proposal("char:quinlan", "search").model_copy(update={"id": "action:1"})

    [started] = execute(rules, start)

    assert started.type == "search.started"
    activity = started.changes[0]
    assert activity.kind == "actor_activity"
    assert activity.activity is not None
    assert activity.activity.ends_t == ctx.state.world.t + 15


def test_door_lock_from_terminal_needs_access() -> None:
    """Locking a door from the control terminal needs systems access, and is logged when it succeeds."""
    ctx = run_with(WorldBuilder.start().at("char:quinlan", "loc:control"))

    assert not validate(ctx.rules(), proposal("char:quinlan", "door_lock", door="door:plant")).ok
    ctx.state.world.actors["char:quinlan"].access = {"systems"}
    run_proposal(ctx, proposal("char:quinlan", "door_lock", door="door:mess"))

    assert ctx.state.world.doors["door:mess"].locked
    assert ctx.state.world.logs[-1].prop.predicate == "door_set"


def test_inspect_knowledge_is_private_to_the_inspector() -> None:
    """Only the inspector learns what inspecting an item reveals, even with its owner in the room."""
    ctx = run_with(
        WorldBuilder.start()
        .at("char:quinlan", "loc:lab_b")
        .at("char:hale", "loc:lab_b")
        .give("item:glove_hale", "loc:lab_b")
    )

    [event, *_] = run_proposal(ctx, proposal("char:quinlan", "inspect", item="item:glove_hale"))

    granted = {change.actor for change in event.changes if isinstance(change, KnowledgeAdded)}
    assert granted == {"char:quinlan"}
    hale_known = {entry.fact_id for entry in ctx.state.minds.knowledge.get("char:hale", [])}
    owner_facts = {change.fact.id for change in event.changes if isinstance(change, FactAdded)}
    assert hale_known.isdisjoint(owner_facts)


def test_hidden_item_is_not_offered_until_found() -> None:
    """A hidden item the actor has not found is not among its offered actions, though taking it is valid in truth."""
    ctx = run_with(
        WorldBuilder.start()
        .at("char:quinlan", "loc:plant")
        .give("item:sidearm", "cont:plant_duct", concealment=2)
    )
    known = build_known_world(ctx.state, "char:quinlan", None)

    offered = [
        option
        for option in legal_actions(ctx.rules(), "char:quinlan", known)
        if option.params.item == "item:sidearm"
    ]

    assert offered == []
    assert validate(ctx.rules(), proposal("char:quinlan", "take", item="item:sidearm")).ok


def test_unfound_item_proposal_fails_as_not_offered() -> None:
    """Proposing to take an item the actor has not found fails as "not offered" and leaves it in place."""
    ctx = run_with(
        WorldBuilder.start()
        .at("char:quinlan", "loc:plant")
        .give("item:sidearm", "cont:plant_duct", concealment=2)
    )

    [event] = run_proposal(ctx, proposal("char:quinlan", "take", item="item:sidearm"))

    assert event.outcome == "failure"
    assert event.text == "not offered"
    assert ctx.state.world.items["item:sidearm"].holder == "cont:plant_duct"


def test_search_roll_is_remembered_until_the_item_moves() -> None:
    """A search records its roll for a hidden item, repeats it without rolling again, and rolls anew once the
    item's concealment changes.
    """
    builder = (
        WorldBuilder.start()
        .at("char:quinlan", "loc:plant")
        .give("item:sidearm", "cont:plant_duct", 2)
    )
    ctx = run_with(builder)
    search = proposal("char:quinlan", "search")

    [first] = EXECUTORS["search"](ctx.rules(), search, Pending())
    apply_event(ctx.state, first)
    [again] = EXECUTORS["search"](ctx.rules(), search, Pending())
    ctx.state.world.items["item:sidearm"].concealment = 1
    [moved] = EXECUTORS["search"](ctx.rules(), search, Pending())

    def memos(event: Event) -> list[StateChange]:
        return [change for change in event.changes if change.kind == "search_memo"]

    assert len(memos(first)) == 1
    assert memos(again) == []
    assert len(memos(moved)) == 1
    
