"""Saves a live run to its run store between ticks and rebuilds it from the store later (docs/09 §6).

The store holds the event log, periodic state snapshots and a small metadata table (seed, content
hash, player id and the scenario's hidden truth). Resuming loads the latest snapshot and restores
the random number streams, so the run continues exactly as if it had never stopped.
"""

from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import PublicIncident
from hidden_agenda.llm.models import CallRecord
from hidden_agenda.persistence.store import RunStore, Snapshot
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.scenario.models import Flavour, ScenarioTruth
from hidden_agenda.sim.rolls import make_rolls

SEED_KEY = "seed"
CONTENT_KEY = "content_hash"
PLAYER_KEY = "player_id"
INCIDENT_KEY = "incident"
TRUTH_KEY = "truth"
FLAVOUR_KEY = "flavour"


def checkpoint(
    ctx: RunContext,
    store: RunStore,
    calls: list[CallRecord] | None = None,
    meta: dict[str, str] | None = None,
) -> None:
    """Saves the current run state.

    Saves the run: writes the metadata on the first save, appends the events not stored yet, and
    snapshots the current state together with the positions of its random number streams.
    """
    stored_count = store.event_count()
    values = dict(meta or {})
    if stored_count == 0 and not store.read_meta():
        values.update(
            {
                SEED_KEY: str(ctx.seed),
                CONTENT_KEY: ctx.content.content_hash,
                PLAYER_KEY: ctx.player_id,
            }
        )
        if ctx.incident is not None:
            values[INCIDENT_KEY] = ctx.incident.model_dump_json()
        if ctx.truth is not None:
            values[TRUTH_KEY] = ctx.truth.model_dump_json()
        if ctx.flavour is not None:
            values[FLAVOUR_KEY] = ctx.flavour.model_dump_json()
    ctx.runtime.rng_states = ctx.rolls.states()
    snapshot = Snapshot(
        t=ctx.state.world.t,
        event_count=len(ctx.events),
        state=ctx.state,
        runtime=ctx.runtime,
    )
    store.save_checkpoint(
        snapshot,
        ctx.events[stored_count:],
        calls or [],
        values,
    )


def resume_run(content: ContentBundle, store: RunStore) -> RunContext:
    """Rebuilds a live run from its latest snapshot, keeping only the events up to that snapshot.

    Raises:
        ValueError: If the store has no snapshot or was written with different content.
    """
    meta = store.read_meta()
    snapshot = store.latest_snapshot()
    if snapshot is None:
        msg = "run has no snapshot"
        raise ValueError(msg)
    if meta.get(CONTENT_KEY) != content.content_hash:
        msg = "content changed since this run was saved"
        raise ValueError(msg)
    tuning = content.tuning
    rolls = make_rolls(
        int(meta[SEED_KEY]),
        list(snapshot.state.world.actors),
        tuning.rolls.min_p,
        tuning.rolls.max_p,
    )
    rolls.restore(snapshot.runtime.rng_states)
    events = store.load_events()[: snapshot.event_count]
    return RunContext(
        seed=int(meta[SEED_KEY]),
        content=content,
        tuning=tuning,
        state=snapshot.state,
        rolls=rolls,
        runtime=snapshot.runtime,
        player_id=meta[PLAYER_KEY],
        events=events,
        incident=(PublicIncident.model_validate_json(meta[INCIDENT_KEY]) if INCIDENT_KEY in meta else None),
        truth=ScenarioTruth.model_validate_json(meta[TRUTH_KEY]) if TRUTH_KEY in meta else None,
        flavour=Flavour.model_validate_json(meta[FLAVOUR_KEY]) if FLAVOUR_KEY in meta else None,
    )
