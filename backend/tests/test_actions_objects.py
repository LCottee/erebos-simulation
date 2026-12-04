"""Tests physical and object actions such as giving, stealing, lock picking, bugging and sabotage (docs/04 §5.1).

Most actions have one test where it is allowed and one where it is rejected.
"""

from hidden_agenda.core.models import Proposal
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.sim.derived import bugs_in
from hidden_agenda.sim.models import AbilityState, Event
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"
QUINLAN = "char:quinlan"


def started_run(builder: WorldBuilder, seed: int = 1) -> RunContext:
    """Starts a run from the built world."""
    return new_run(content(), builder.build(), seed)


def run_to_completion(ctx: RunContext, action: Proposal) -> list[Event]:
    """Runs an action; if it starts a timed activity, jumps to its end time and returns the finishing events."""
    events = run_proposal(ctx, action)
    activity = ctx.state.world.actors[action.actor].activity
    if activity is None:
        return events
    ctx.state.world.t = activity.ends_t
    return run_proposal(ctx, action.model_copy(update={"id": activity.action_id}))


def test_give_hands_the_item_over() -> None:
    """Giving an item to someone in the same room makes them its holder."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:lab_b").at(REYES, "loc:lab_b"))

    run_proposal(ctx, proposal(HALE, "give", item="item:glove_hale", target=REYES))

    assert ctx.state.world.items["item:glove_hale"].holder == REYES


def test_give_needs_the_target_in_the_room() -> None:
    """Giving an item to someone in another room is rejected."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:lab_b").at(REYES, "loc:mess"))

    give = proposal(HALE, "give", item="item:glove_hale", target=REYES)

    assert not validate(ctx.rules(), give).ok


def test_destroy_item_and_indestructible() -> None:
    """The glove can be destroyed, but destroying the sample, which lacks the destructible tag, is rejected."""
    builder = WorldBuilder.start().at(HALE, "loc:lab_b").give("item:sample_erb7", HALE)
    ctx = started_run(builder)

    run_to_completion(ctx, proposal(HALE, "destroy_item", item="item:glove_hale"))

    assert ctx.state.world.items["item:glove_hale"].destroyed
    destroy_sample = proposal(HALE, "destroy_item", item="item:sample_erb7")
    assert validate(ctx.rules(), destroy_sample).reason == "failed item_not_tagged"


def steal(seed: int) -> str:
    """Has the player try to steal Hale's glove and returns the outcome, checking Hale notices a failed attempt."""
    builder = WorldBuilder.start().at(PLAYER, "loc:lab_b").at(HALE, "loc:lab_b")
    ctx = started_run(builder, seed)
    [event] = run_proposal(ctx, proposal(PLAYER, "steal_from", target=HALE, item="item:glove_hale"))
    if event.outcome == "failure":
        assert HALE in {perception.actor for perception in event.perceived_by}
    return event.outcome


def test_steal_from_can_succeed_or_be_caught() -> None:
    """Across seeds, stealing sometimes succeeds and sometimes fails."""
    outcomes = {steal(seed) for seed in range(1, 12)}

    assert outcomes == {"success", "failure"}


def test_steal_from_needs_the_target_to_hold_it() -> None:
    """Stealing an item the target does not hold is rejected."""
    ctx = started_run(WorldBuilder.start().at(PLAYER, "loc:lab_b").at(HALE, "loc:lab_b"))

    steal_sidearm = proposal(PLAYER, "steal_from", target=HALE, item="item:sidearm")

    assert not validate(ctx.rules(), steal_sidearm).ok


def pick_office_lock(ctx: RunContext) -> Event:
    """Has the player pick the office door's lock to completion and returns the result event."""
    [event] = run_to_completion(ctx, proposal(PLAYER, "pick_lock", door="door:office"))
    return event


def test_failed_pick_waits_before_a_retry() -> None:
    """After a failed lock pick, retrying is rejected until the retry wait has passed."""
    for seed in range(1, 30):
        ctx = started_run(WorldBuilder.start().at(PLAYER, "loc:corridor_a"), seed)
        if pick_office_lock(ctx).outcome == "failure":
            break
    else:
        raise AssertionError("no seed failed a pick")
    world = ctx.state.world

    retry = proposal(PLAYER, "pick_lock", door="door:office")
    assert validate(ctx.rules(), retry).reason == "failed no_pick_retry"
    world.t += ctx.tuning.rules.pick_retry_min
    assert validate(ctx.rules(), retry).ok


def test_picked_door_opens_for_the_next_movement_band() -> None:
    """After a successful pick, the player can move through the office door."""
    for seed in range(1, 30):
        ctx = started_run(WorldBuilder.start().at(PLAYER, "loc:corridor_a"), seed)
        if pick_office_lock(ctx).outcome == "success":
            break
    else:
        raise AssertionError("no seed picked the lock")

    run_proposal(ctx, proposal(PLAYER, "move", location="loc:office"))

    assert ctx.state.world.actors[PLAYER].location == "loc:office"


def test_pick_needs_skill_or_a_lockpick() -> None:
    """Picking a lock with no technical skill and no lockpick is rejected."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:corridor_a"))
    ctx.state.world.actors[HALE].skills.technical = 0

    assert validate(ctx.rules(), proposal(HALE, "pick_lock", door="door:office")).reason == (
        "failed any_of"
    )


def test_bug_room_plants_one_mic_and_hears_the_room() -> None:
    """Bugging Lab B hides the spare mic there, can be done once, and lets the player hear a later conversation."""
    builder = WorldBuilder.start().at(PLAYER, "loc:lab_b").at(HALE, "loc:lab_b")
    ctx = started_run(builder.at(REYES, "loc:lab_b"))
    world = ctx.state.world

    run_to_completion(ctx, proposal(PLAYER, "bug_room"))

    assert bugs_in(world, "loc:lab_b") == [PLAYER]
    assert world.items["item:spare_mic"].concealment == 2
    assert not validate(ctx.rules(), proposal(PLAYER, "bug_room")).ok

    world.actors[PLAYER].location = "loc:control"
    [talk] = run_proposal(ctx, proposal(HALE, "converse", target=REYES, choice="in_person"))
    assert ("char:player", "audio") in {
        (perception.actor, perception.channel) for perception in talk.perceived_by
    }


def test_bug_room_needs_the_card() -> None:
    """Bugging a room is rejected for someone without the bug-room ability, even holding a mic."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:lab_b").give("item:spare_mic", HALE))

    assert validate(ctx.rules(), proposal(HALE, "bug_room")).reason == "not allowed"


def test_radio_sabotage_and_repair() -> None:
    """An engineer can take the radio down and repair it again."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:mast_hut").access(HALE, "engineering"))
    world = ctx.state.world

    run_to_completion(ctx, proposal(HALE, "sabotage_radio"))
    assert world.flags.radio_up is False
    run_to_completion(ctx, proposal(HALE, "repair_radio"))
    assert world.flags.radio_up is True


def test_repair_needs_engineering() -> None:
    """Repairing the radio without engineering access is rejected."""
    ctx = started_run(WorldBuilder.start().at(REYES, "loc:mast_hut"))
    ctx.state.world.flags.radio_up = False
    ctx.state.world.actors[REYES].access = set()

    assert validate(ctx.rules(), proposal(REYES, "repair_radio")).reason == "failed has_access"


def test_sabotage_power_browns_out() -> None:
    """Sabotaging the power causes a brownout that ends after the tuned duration."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:plant").access(HALE, "engineering"))

    run_to_completion(ctx, proposal(HALE, "sabotage_power"))

    flags = ctx.state.world.flags
    assert flags.power == "brownout"
    assert flags.power_restore_t == ctx.state.world.t + ctx.tuning.rules.brownout_min


def test_sabotage_power_needs_engineering_or_a_tool() -> None:
    """Sabotaging the power without engineering access or a tool is rejected."""
    ctx = started_run(WorldBuilder.start().at(QUINLAN, "loc:plant"))

    assert not validate(ctx.rules(), proposal(QUINLAN, "sabotage_power")).ok


def test_ability_uses_are_spent_by_the_action() -> None:
    """Bugging a room uses up one of the player's bug-room ability uses."""
    ctx = started_run(WorldBuilder.start().at(PLAYER, "loc:lab_b"))
    ctx.state.world.actors[PLAYER].abilities = [AbilityState(ability_id="bug_room", uses_left=1)]

    run_to_completion(ctx, proposal(PLAYER, "bug_room"))

    assert ctx.state.world.actors[PLAYER].abilities[0].uses_left == 0
