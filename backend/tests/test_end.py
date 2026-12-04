"""Tests how a run ends: boarding the relief aircraft at the deadline, escaping by snowcat, and every other
end reason (docs/01 §3, docs/04 §5.3).
"""

import asyncio

from hidden_agenda.core.models import ObjectiveState
from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, run_proposal, step_tick
from hidden_agenda.sim.rules.validate import validate
from tests.builders import INCIDENT, WorldBuilder, content, proposal

PLAYER = "char:player"
REYES = "char:reyes"
HALE = "char:hale"
AIRSTRIP = "loc:airstrip"
GARAGE = "loc:garage"
KEYS = "item:snowcat_keys"
SAMPLE = "item:sample_erb7"
CREW = ["char:vahl", "char:okafor", "char:quinlan", "char:brandt", REYES, HALE]


def run_at(t: int, **places: str) -> RunContext:
    """Starts a run at game time `t` (minutes since 00:00 day 1).

    Actors are placed by short name, for example `hale="loc:mess"`.
    """
    builder = WorldBuilder.start()
    for actor, place in places.items():
        builder = builder.at(f"char:{actor}", place)
    ctx = new_run(content(), builder.build(), 1, incident=INCIDENT)
    ctx.state.world.t = t
    return ctx


def before_deadline(**places: str) -> RunContext:
    """Starts a run one tick before the relief aircraft lands, with actors placed as in `run_at`."""
    reference = run_at(0)
    return run_at(reference.state.world.deadline_t - reference.tuning.rules.tick_min, **places)


def tick(ctx: RunContext) -> None:
    """Runs one simulation tick in which no NPC proposes an action."""
    step_tick(ctx, None, TickPlan(proposals=[]))


def test_the_seated_player_at_the_airstrip_boards_at_the_deadline() -> None:
    """A player on the manifest who waits at the airstrip departs when the deadline ends the run."""
    ctx = before_deadline(player=AIRSTRIP)
    ctx.state.world.manifest = sorted({*ctx.state.world.manifest, PLAYER})

    tick(ctx)

    assert ctx.runtime.ended
    assert ctx.runtime.end_reason == "deadline"
    assert ctx.state.world.actors[PLAYER].status == "departed"


def test_a_player_without_a_seat_is_stranded() -> None:
    """A player at the airstrip but not on the manifest stays behind and the run ends as stranded."""
    ctx = before_deadline(player=AIRSTRIP)
    ctx.state.world.manifest = [actor for actor in ctx.state.world.manifest if actor != PLAYER]

    tick(ctx)

    assert ctx.runtime.end_reason == "stranded"
    assert ctx.state.world.actors[PLAYER].status == "free"


def test_with_the_radio_down_the_aircraft_never_lands() -> None:
    """With the radio down, nobody boards at the deadline and the run ends as stranded."""
    ctx = before_deadline(player=AIRSTRIP, hale=AIRSTRIP)
    world = ctx.state.world
    world.manifest = sorted({*world.manifest, PLAYER, HALE})
    world.flags.radio_up = False

    tick(ctx)

    assert ctx.runtime.end_reason == "stranded"
    assert world.actors[HALE].status == "free"


def test_guilty_crew_are_not_boarded() -> None:
    """A seated crew member marked guilty is left behind at the deadline."""
    ctx = before_deadline(player=AIRSTRIP, hale=AIRSTRIP)
    world = ctx.state.world
    world.manifest = sorted({*world.manifest, PLAYER, HALE})
    world.actors[HALE].suspicion = "guilty"

    tick(ctx)

    assert world.actors[HALE].status == "free"


def test_the_player_drives_off_in_the_snowcat_in_act_three() -> None:
    """In act three, a player in the garage with the snowcat keys can escape, ending the run."""
    ctx = run_at(content().tuning.storyteller.act3_t, player=GARAGE)
    ctx.state.world.items[KEYS].holder = PLAYER

    run_proposal(ctx, proposal(PLAYER, "escape_on_snowcat"))
    tick(ctx)

    assert ctx.runtime.end_reason == "player_departed"


def test_the_snowcat_is_not_available_before_act_three() -> None:
    """An hour before act three, the snowcat escape is rejected even with the keys in the garage."""
    ctx = run_at(content().tuning.storyteller.act3_t - 60, player=GARAGE)
    ctx.state.world.items[KEYS].holder = PLAYER

    result = validate(ctx.rules(), proposal(PLAYER, "escape_on_snowcat"))

    assert not result.ok


def test_a_dead_player_ends_the_run() -> None:
    """The tick after the player dies ends the run."""
    ctx = run_at(700)
    ctx.state.world.actors[PLAYER].status = "dead"

    tick(ctx)

    assert ctx.runtime.end_reason == "you_died"


def test_a_decisive_escape_with_the_sample_ends_the_run_early() -> None:
    """Reyes escaping by snowcat with the sample completes a decisive objective, which ends the run early."""
    ctx = run_at(content().tuning.storyteller.act3_t, reyes=GARAGE)
    world = ctx.state.world
    world.items[KEYS].holder = REYES
    world.items[SAMPLE].holder = REYES
    world.objectives[REYES] = [ObjectiveState(objective_id="obj:escape_with_sample", priority=1.0)]

    run_proposal(ctx, proposal(REYES, "escape_on_snowcat"))
    tick(ctx)

    assert ctx.runtime.end_reason == "decisive_objective"
    assert world.objectives[REYES][0].status == "succeeded"


def test_the_station_collapses_when_too_few_crew_remain_free() -> None:
    """With fewer free crew than the tuning minimum, the run ends in station collapse."""
    ctx = run_at(700)
    keep = ctx.tuning.rules.min_free_npcs - 1
    for actor in CREW[keep:]:
        ctx.state.world.actors[actor].status = "incapacitated"
        ctx.state.world.actors[actor].status_until_t = 2000

    tick(ctx)

    assert ctx.runtime.end_reason == "station_collapse"


def test_seated_crew_walk_to_the_airstrip_before_the_landing() -> None:
    """A seated NPC starts walking in time to be at the airstrip when the aircraft lands."""
    reference = run_at(0)
    start = reference.state.world.deadline_t - reference.tuning.rules.boarding_walk_min
    ctx = run_at(start, okafor="loc:mess")
    world = ctx.state.world
    world.actors["char:okafor"].controller = "llm"
    world.manifest = sorted({*world.manifest, "char:okafor"})

    for _ in range(4):
        wait = proposal(PLAYER, "wait", minutes=5).model_copy(update={"source": "player"})
        asyncio.run(advance(ctx, 5, wait))

    assert world.actors["char:okafor"].location == AIRSTRIP
    
