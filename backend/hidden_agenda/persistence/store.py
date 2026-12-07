"""Reads and writes one run's SQLite database (docs/09 §6).

The database holds the run metadata, the append-only event log, full state snapshots, the
player's commands and the recorded LLM calls. A run resumes from its latest snapshot plus the
events stored after it.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Engine, create_engine, func, insert, select
from sqlalchemy.dialects.sqlite import insert as upsert

from hidden_agenda.core.models import Proposal
from hidden_agenda.llm.models import CallRecord
from hidden_agenda.persistence.tables import COMMANDS, EVENTS, LLM_CALLS, META, METADATA, SNAPSHOTS
from hidden_agenda.runtime.models import RuntimeState
from hidden_agenda.sim.models import Event, RunState


class Snapshot(BaseModel):
    """A saved copy of the full run state, with the game time and the number of events already applied to it."""

    t: int
    event_count: int
    state: RunState
    runtime: RuntimeState


class RunStore(BaseModel):
    """Access to one run's SQLite database. Every method opens its own short connection."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    engine: Engine

    def write_meta(self, values: dict[str, str]) -> None:
        """Writes run metadata such as the seed and content hash, replacing existing keys."""
        statement = upsert(META)
        statement = statement.on_conflict_do_update(
            index_elements=[META.c.key], set_={"value": statement.excluded.value}
        )
        with self.engine.begin() as connection:
            connection.execute(statement, [{"key": key, "value": value} for key, value in sorted(values.items())])

    def read_meta(self) -> dict[str, str]:
        """Returns all run metadata as a key-value dict."""
        with self.engine.connect() as connection:
            return {row.key: row.value for row in connection.execute(select(META))}

    def event_count(self) -> int:
        """Returns how many events are stored."""
        with self.engine.connect() as connection:
            return int(connection.execute(select(func.count()).select_from(EVENTS)).scalar_one())

    def append_events(self, events: list[Event]) -> None:
        """Appends events that have already been applied to the world, in order."""
        if not events:
            return
        rows = [{"id": event.id, "t": event.t, "type": event.type, "body": event.model_dump_json()} for event in events]
        with self.engine.begin() as connection:
            connection.execute(insert(EVENTS), rows)

    def load_events(self, after: int = 0) -> list[Event]:
        """Returns the stored events in the order they were written, skipping the first `after` of them."""
        query = select(EVENTS.c.body).order_by(EVENTS.c.seq).offset(after)
        with self.engine.connect() as connection:
            return [Event.model_validate_json(row.body) for row in connection.execute(query)]

    def save_snapshot(self, state: RunState, runtime: RuntimeState, event_count: int) -> None:
        """Saves a snapshot of the full state, which already includes the first `event_count` events."""
        row = {
            "t": state.world.t,
            "event_count": event_count,
            "state": state.model_dump_json(),
            "runtime": runtime.model_dump_json(),
        }
        with self.engine.begin() as connection:
            connection.execute(insert(SNAPSHOTS), [row])

    def latest_snapshot(self) -> Snapshot | None:
        """Returns the newest snapshot, or None if none has been saved."""
        query = select(SNAPSHOTS).order_by(SNAPSHOTS.c.seq.desc()).limit(1)
        with self.engine.connect() as connection:
            row = connection.execute(query).mappings().first()
        if row is None:
            return None
        return Snapshot(
            t=row["t"],
            event_count=row["event_count"],
            state=RunState.model_validate_json(row["state"]),
            runtime=RuntimeState.model_validate_json(row["runtime"]),
        )

    def log_command(self, t: int, proposal: Proposal) -> None:
        """Records a player command, issued at game time `t`, so the run can be replayed."""
        with self.engine.begin() as connection:
            connection.execute(insert(COMMANDS), [{"t": t, "body": proposal.model_dump_json()}])

    def load_commands(self) -> list[Proposal]:
        """Returns the recorded player commands in the order they were issued."""
        with self.engine.connect() as connection:
            rows = connection.execute(select(COMMANDS.c.body).order_by(COMMANDS.c.seq))
            return [Proposal.model_validate_json(row.body) for row in rows]

    def call_count(self) -> int:
        """Returns how many LLM call records are stored."""
        with self.engine.connect() as connection:
            return int(connection.execute(select(func.count()).select_from(LLM_CALLS)).scalar_one())

    def append_calls(self, records: list[CallRecord]) -> None:
        """Appends LLM call records, the run's recording of every prompt and response.

        API keys are never part of a record.
        """
        if not records:
            return
        rows = [{"request_hash": r.request_hash, "t": r.t, "body": r.model_dump_json()} for r in records]
        with self.engine.begin() as connection:
            connection.execute(insert(LLM_CALLS), rows)

    def load_calls(self) -> list[CallRecord]:
        """Returns every stored LLM call record in order."""
        with self.engine.connect() as connection:
            rows = connection.execute(select(LLM_CALLS.c.body).order_by(LLM_CALLS.c.seq))
            return [CallRecord.model_validate_json(row.body) for row in rows]

    def save_checkpoint(
        self,
        snapshot: Snapshot,
        events: list[Event],
        calls: list[CallRecord],
        meta: dict[str, str],
    ) -> None:
        """Writes events, calls, metadata and a snapshot in one transaction."""
        upsert_statement = upsert(META)
        upsert_meta = upsert_statement.on_conflict_do_update(
            index_elements=[META.c.key],
            set_={"value": upsert_statement.excluded.value},
        )
        with self.engine.begin() as connection:
            if meta:
                connection.execute(
                    upsert_meta,
                    [{"key": key, "value": value} for key, value in sorted(meta.items())],
                )
            if events:
                connection.execute(
                    insert(EVENTS),
                    [
                        {
                            "id": event.id,
                            "t": event.t,
                            "type": event.type,
                            "body": event.model_dump_json(),
                        }
                        for event in events
                    ],
                )
            if calls:
                connection.execute(
                    insert(LLM_CALLS),
                    [
                        {
                            "request_hash": record.request_hash,
                            "t": record.t,
                            "body": record.model_dump_json(),
                        }
                        for record in calls
                    ],
                )
            connection.execute(
                insert(SNAPSHOTS),
                [
                    {
                        "t": snapshot.t,
                        "event_count": snapshot.event_count,
                        "state": snapshot.state.model_dump_json(),
                        "runtime": snapshot.runtime.model_dump_json(),
                    }
                ],
            )


def open_store(path: Path | None) -> RunStore:
    """Opens a run database, creating the file and its tables if they do not exist yet.

    With no path, the database lives in memory and is lost when the process exits.
    """
    url = f"sqlite:///{path}" if path is not None else "sqlite://"
    engine = create_engine(url)
    if path is not None:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    METADATA.create_all(engine)
    return RunStore(engine=engine)
