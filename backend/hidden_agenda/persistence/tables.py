"""The SQLite table definitions of a run database (docs/09 §6).

Each run has its own database file. `meta` holds key-value run metadata; `events` is the
append-only event log; `snapshots` holds full saved states; `command_log` holds the player's
commands and `llm_calls` every recorded LLM call, which together allow a run to be replayed
exactly. Bodies are stored as JSON text.
"""

from sqlalchemy import Column, Integer, MetaData, String, Table, Text

METADATA = MetaData()

META = Table(
    "meta",
    METADATA,
    Column("key", String, primary_key=True),
    Column("value", Text, nullable=False),
)

EVENTS = Table(
    "events",
    METADATA,
    Column("seq", Integer, primary_key=True),
    Column("id", String, nullable=False, unique=True),
    Column("t", Integer, nullable=False),
    Column("type", String, nullable=False),
    Column("body", Text, nullable=False),
)

SNAPSHOTS = Table(
    "snapshots",
    METADATA,
    Column("seq", Integer, primary_key=True),
    Column("t", Integer, nullable=False),
    Column("event_count", Integer, nullable=False),
    Column("state", Text, nullable=False),
    Column("runtime", Text, nullable=False),
)

COMMANDS = Table(
    "command_log",
    METADATA,
    Column("seq", Integer, primary_key=True),
    Column("t", Integer, nullable=False),
    Column("body", Text, nullable=False),
)

LLM_CALLS = Table(
    "llm_calls",
    METADATA,
    Column("seq", Integer, primary_key=True),
    Column("request_hash", String, nullable=False),
    Column("t", Integer, nullable=False),
    Column("body", Text, nullable=False),
)
        
