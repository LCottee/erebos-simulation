"""Tests run state: applying state changes, JSON round trips, the named random streams, and resuming a saved run."""

from hidden_agenda.epistemics.models import RelationshipDelta
from hidden_agenda.persistence.store import open_store
from hidden_agenda.runtime.checkpoint import checkpoint, resume_run
from hidden_agenda.runtime.turn import step_tick
from hidden_agenda.sim.apply import apply_change
from hidden_agenda.sim.models import RunState
from hidden_agenda.sim.rolls import make_rolls
from tests.builders import content, golden_run, golden_scripts
from tests.test_golden import END_T, log_hash, run_to_end


def test_relationship_deltas_are_clamped() -> None:
    """Repeated relationship changes stop at -1 and +1."""
    ctx = golden_run()
    for _ in range(5):
        apply_change(
            ctx.state, RelationshipDelta(a="char:hale", b="char:reyes", dim="affinity", delta=-0.5)
        )
        apply_change(
            ctx.state, RelationshipDelta(a="char:hale", b="char:reyes", dim="trust", delta=0.5)
        )

    relationship = ctx.state.minds.relationships["char:hale"]["char:reyes"]
    assert relationship.affinity == -1.0
    assert relationship.trust == 1.0


def test_state_round_trips_through_json() -> None:
    """The run state at the end of the golden run is unchanged by dumping to JSON and parsing it back."""
    ctx = run_to_end()

    restored = RunState.model_validate_json(ctx.state.model_dump_json())

    assert restored == ctx.state


def test_streams_are_isolated() -> None:
    """Rolling on the perception stream does not change what the contest stream rolls next."""
    used = make_rolls(3, ["char:hale"], 0.05, 0.95)
    untouched = make_rolls(3, ["char:hale"], 0.05, 0.95)
    for _ in range(10):
        used.chance("perception", 0.5)

    assert [used.chance("contest", 0.5) for _ in range(20)] == [
        untouched.chance("contest", 0.5) for _ in range(20)
    ]


def test_roll_states_restore() -> None:
    """Restoring saved random-stream states makes the next rolls repeat exactly."""
    rolls = make_rolls(3, [], 0.05, 0.95)
    rolls.chance("perception", 0.5)
    saved = rolls.states()
    expected = [rolls.chance("perception", 0.5) for _ in range(10)]
    rolls.restore(saved)

    assert [rolls.chance("perception", 0.5) for _ in range(10)] == expected


def test_resumed_run_continues_exactly_like_an_uninterrupted_one() -> None:
    """A golden run saved at 06:30 and resumed from the store ends with the same event log as one never stopped."""
    store = open_store(None)
    ctx = golden_run()
    while ctx.state.world.t < 390:
        step_tick(ctx)
    checkpoint(ctx, store)

    resumed = resume_run(content(), store)
    resumed.scripts = golden_scripts()
    while resumed.state.world.t < END_T:
        step_tick(resumed)

    assert log_hash(resumed) == log_hash(run_to_end())
    assert len(store.load_events()) == len([e for e in resumed.events if e.t <= 390])
        
