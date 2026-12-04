"""Tests the public suspicion track and the `flag_suspect` ability (docs/04 §7.1).

Each actor has a public suspicion level. An actor with the ability can flag someone as a suspect by
showing an item of evidence that names them, a limited number of times per run.
"""

from hidden_agenda.api.project import station_record
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.sim.models import AbilityState
from tests.builders import WorldBuilder, content, proposal

QUINLAN = "char:quinlan"
HALE = "char:hale"
REYES = "char:reyes"
PLAYER = "char:player"
GLOVE = "item:glove_hale"


def quinlan_with_glove() -> RunContext:
    """Starts a run at 10:00 with everyone in Lab B, Quinlan holding Hale's glove and two flag uses left."""
    builder = WorldBuilder.start()
    for actor in (QUINLAN, HALE, REYES, PLAYER):
        builder = builder.at(actor, "loc:lab_b")
    ctx = new_run(content(), builder.build(), 1)
    world = ctx.state.world
    world.t = 600
    world.items[GLOVE].holder = QUINLAN
    quinlan = world.actors[QUINLAN]
    quinlan.abilities = [
        *[ability for ability in quinlan.abilities if ability.ability_id != "flag_suspect"],
        AbilityState(ability_id="flag_suspect", uses_left=2),
    ]
    return ctx


def uses_left(ctx: RunContext) -> int | None:
    """Returns how many `flag_suspect` uses Quinlan has left (None means unlimited)."""
    actor = ctx.state.world.actors[QUINLAN]
    return next(
        ability.uses_left for ability in actor.abilities if ability.ability_id == "flag_suspect"
    )


def test_flag_suspect_with_evidence_sets_the_target_to_suspect_and_spends_a_use() -> None:
    """Flagging Hale with Hale's glove succeeds, makes Hale a suspect and uses one of Quinlan's flags."""
    ctx = quinlan_with_glove()

    [event] = run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=HALE, record=GLOVE))

    assert event.outcome != "failure"
    assert ctx.state.world.actors[HALE].suspicion == "suspect"
    assert uses_left(ctx) == 1


def test_flag_suspect_needs_evidence_that_names_the_target() -> None:
    """Flagging Reyes with Hale's glove fails and leaves Reyes clear."""
    ctx = quinlan_with_glove()

    [event] = run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=REYES, record=GLOVE))

    assert event.outcome == "failure"
    assert ctx.state.world.actors[REYES].suspicion == "clear"


def test_third_flag_is_rejected() -> None:
    """After two successful flags, a third flag fails and no uses remain."""
    ctx = quinlan_with_glove()
    ctx.state.world.items[GLOVE].properties.append(
        ctx.state.world.items[GLOVE].properties[0].model_copy(update={"value": REYES})
    )
    run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=HALE, record=GLOVE))
    run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=REYES, record=GLOVE))
    ctx.state.world.actors[HALE].suspicion = "clear"

    [event] = run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=HALE, record=GLOVE))

    assert event.outcome == "failure"
    assert uses_left(ctx) == 0


def test_flag_shows_on_the_player_station_record() -> None:
    """A flag Quinlan raises shows Hale as a suspect on the station record the player sees."""
    ctx = quinlan_with_glove()

    run_proposal(ctx, proposal(QUINLAN, "flag_suspect", target=HALE, record=GLOVE))

    hale = next(entry for entry in station_record(ctx).suspicion if entry.actor_id == HALE)
    assert hale.level == "suspect"
