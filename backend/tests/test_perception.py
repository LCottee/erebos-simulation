"""Tests perception: who sees an action in person, stealth rolls, live camera feeds and camera recordings."""

from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.sim.apply import apply_change
from hidden_agenda.sim.models import ChannelsSet, PlayerChannels
from tests.builders import WorldBuilder, content, proposal


def test_everyone_in_the_room_sees_a_move_out() -> None:
    """When Hale leaves the mess, both Hale and Quinlan see it and Quinlan learns where Hale was."""
    world = WorldBuilder.start().at("char:hale", "loc:mess").at("char:quinlan", "loc:mess").build()
    ctx = new_run(content(), world, 1)

    [event] = run_proposal(ctx, proposal("char:hale", "move", location="loc:corridor_a"))

    seen = {(perception.actor, perception.channel) for perception in event.perceived_by}
    assert ("char:quinlan", "sight") in seen
    assert ("char:hale", "sight") in seen
    quinlan_facts = {entry.fact_id for entry in ctx.state.minds.knowledge["char:quinlan"]}
    assert any(
        ctx.state.minds.facts[fact_id].prop.predicate == "was_at" for fact_id in quinlan_facts
    )


def test_observers_elsewhere_see_nothing() -> None:
    """A character in another room neither perceives the move nor learns anything."""
    world = WorldBuilder.start().at("char:hale", "loc:mess").at("char:quinlan", "loc:plant").build()
    ctx = new_run(content(), world, 1)

    [event] = run_proposal(ctx, proposal("char:hale", "move", location="loc:corridor_a"))

    assert "char:quinlan" not in {p.actor for p in event.perceived_by}
    assert "char:quinlan" not in ctx.state.minds.knowledge


def test_stealthy_plant_is_noticed_only_on_a_roll() -> None:
    """Over 40 seeds, a bystander notices a planted item in some runs but not all."""
    noticed = 0
    for seed in range(40):
        world = (
            WorldBuilder.start()
            .at("char:reyes", "loc:lab_b")
            .at("char:hale", "loc:lab_b")
            .give("item:glove_hale", "char:reyes")
            .build()
        )
        ctx = new_run(content(), world, seed)
        [event] = run_proposal(
            ctx,
            proposal(
                "char:reyes", "plant_item", item="item:glove_hale", container="cont:lab_b_bench"
            ),
        )
        noticed += "char:hale" in {p.actor for p in event.perceived_by}

    assert 0 < noticed < 40


def test_camera_records_and_watching_player_sees_the_feed() -> None:
    """A player watching camera 02 sees the move on the feed, and both cameras covering it record it."""
    world = (
        WorldBuilder.start().at("char:hale", "loc:mess").at("char:player", "loc:control").build()
    )
    ctx = new_run(content(), world, 1)
    apply_change(ctx.state, ChannelsSet(channels=PlayerChannels(cameras=["cam:02"])))

    [event] = run_proposal(ctx, proposal("char:hale", "move", location="loc:corridor_a"))

    assert ("char:player", "feed") in {(p.actor, p.channel) for p in event.perceived_by}
    cameras = {
        recording.camera
        for recording in ctx.state.world.recordings
        if recording.event_id == event.id
    }
    assert cameras == {"cam:02", "cam:03"}
