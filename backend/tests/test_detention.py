"""Tests detention: detaining a suspect, the escort to the isolation cell, escaping, and recapture (docs/04 §7.3)."""

from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal, step_tick
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

HALE = "char:hale"
REYES = "char:reyes"
QUINLAN = "char:quinlan"
CELL = "loc:isolation"
CELL_DOOR = "door:isolation"


def in_room(place: str, *actors: str) -> RunContext:
    """Starts a run at 11:00 with the given actors in one location."""
    builder = WorldBuilder.start()
    for actor in actors:
        builder = builder.at(actor, place)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 660
    return ctx


def tick(ctx: RunContext, times: int) -> None:
    """Runs the given number of ticks in which no NPC proposes an action."""
    for _ in range(times):
        step_tick(ctx, None, TickPlan(proposals=[]))


def test_security_escorts_a_suspect_to_isolation_and_locks_the_cell() -> None:
    """Quinlan detains suspect Hale, walks Hale to isolation and locks the cell door."""
    ctx = in_room("loc:mess", QUINLAN, HALE)
    world = ctx.state.world
    world.actors[HALE].suspicion = "suspect"

    run_proposal(ctx, proposal(QUINLAN, "detain", target=HALE))
    tick(ctx, 6)

    assert world.actors[HALE].status == "detained"
    assert world.actors[HALE].held_by == QUINLAN
    assert world.actors[HALE].location == CELL
    assert world.actors[QUINLAN].location == CELL
    assert world.doors[CELL_DOOR].locked
    assert world.actors[QUINLAN].activity is None


def test_a_crew_member_cannot_detain_someone_clear() -> None:
    """Detaining someone whose suspicion level is clear is rejected."""
    ctx = in_room("loc:mess", HALE, REYES)

    result = validate(ctx.rules(), proposal(HALE, "detain", target=REYES))

    assert not result.ok


def test_anyone_may_detain_a_restrained_actor() -> None:
    """Detaining a restrained actor is allowed even when they are not a suspect."""
    ctx = in_room("loc:mess", HALE, REYES)
    ctx.state.world.actors[REYES].status = "restrained"

    result = validate(ctx.rules(), proposal(HALE, "detain", target=REYES))

    assert result.ok


def detained_in_cell(ctx: RunContext, actor: str) -> None:
    """Puts the actor in the isolation cell as detained and locks the cell door."""
    world = ctx.state.world
    world.actors[actor].location = CELL
    world.actors[actor].status = "detained"
    world.doors[CELL_DOOR].locked = True


def test_a_detainee_escapes_once_through_a_picked_door() -> None:
    """A detainee escapes through a picked door, stays a suspect, and cannot escape a second time."""
    ctx = in_room("loc:medbay", HALE)
    world = ctx.state.world
    detained_in_cell(ctx, HALE)
    world.doors[CELL_DOOR].picked_until_t = world.t + 30

    run_proposal(ctx, proposal(HALE, "escape"))
    escaped = world.actors[HALE].model_copy()
    detained_in_cell(ctx, HALE)
    again = validate(ctx.rules(), proposal(HALE, "escape"))

    assert escaped.location == "loc:medbay"
    assert escaped.status == "free"
    assert escaped.suspicion == "suspect"
    assert not again.ok


def test_escape_needs_the_door_picked() -> None:
    """Escaping through a locked cell door that has not been picked is rejected."""
    ctx = in_room("loc:medbay", HALE)
    detained_in_cell(ctx, HALE)

    result = validate(ctx.rules(), proposal(HALE, "escape"))

    assert not result.ok


def test_a_recaptured_escapee_is_guarded_so_the_lock_cannot_be_picked() -> None:
    """A recaptured escapee is locked up with the captor on guard, so even a skilled lock pick is rejected."""
    ctx = in_room("loc:medbay", QUINLAN, HALE)
    world = ctx.state.world
    world.actors[HALE].escaped = True
    world.actors[HALE].suspicion = "suspect"
    world.actors[HALE].skills = world.actors[HALE].skills.model_copy(update={"technical": 3})

    run_proposal(ctx, proposal(QUINLAN, "detain", target=HALE))
    tick(ctx, 2)
    guard = world.actors[QUINLAN].activity
    picked = validate(ctx.rules(), proposal(HALE, "pick_lock", door=CELL_DOOR))

    assert world.actors[HALE].location == CELL
    assert guard is not None and guard.action_def_id == "guard"
    assert not picked.ok


def test_a_detainee_may_still_send_messages_but_not_move() -> None:
    """The action definitions allow a detained actor to send messages but not to move."""
    ctx = in_room("loc:medbay", HALE)
    detained_in_cell(ctx, HALE)
    definitions = ctx.content.actions

    assert "detained" in definitions["send_message"].allowed_statuses
    assert "detained" not in definitions["move"].allowed_statuses
    
