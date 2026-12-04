"""Runs the simulation with no client and no language model, and prints the event log.

NPCs act on rules only. `--scripts` makes chosen actors propose given actions at given game
times (they still pass through validation), and `--db` saves the finished run to SQLite.

Usage:
    python -m hidden_agenda.tools.run_headless --seed 5 --minutes 60 \
        [--scripts steps.yaml] [--db run.sqlite]
"""

import argparse
import asyncio
import sys
from pathlib import Path

import yaml
from pydantic import TypeAdapter

from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.persistence.store import open_store
from hidden_agenda.runtime.checkpoint import checkpoint
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance
from hidden_agenda.scenario.static import build_world
from hidden_agenda.sim.models import Event

CONTENT_DIR = Path(__file__).resolve().parents[3] / "content"
QUIET_TYPES = {"tick", "perceived"}
MINUTES_PER_HOUR = 60


def describe(event: Event) -> str:
    """Returns one readable log line for an event: clock time, id, type, actor, targets, text and outcome."""
    hours, minutes = divmod(event.t, MINUTES_PER_HOUR)
    actor = event.actor or "-"
    note = f" ({event.text})" if event.text else ""
    prefix = f"{hours:02d}:{minutes:02d} {event.id} {event.type:<22} {actor:<14}"
    return f"{prefix} {','.join(event.targets)}{note} [{event.outcome}]\n"


def main() -> None:
    """Plays one run for the requested number of game minutes and writes its events to stdout.

    Tick and perception events are left out unless `--all` is given.
    """
    parser = argparse.ArgumentParser(description="Hidden Agenda headless runner")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--minutes", type=int, default=60)
    parser.add_argument("--scripts", type=Path, default=None, help="YAML list of ScriptStep")
    parser.add_argument("--db", type=Path, default=None, help="SQLite file to save the run in")
    parser.add_argument("--content", type=Path, default=CONTENT_DIR)
    parser.add_argument("--all", action="store_true", help="also print tick and perception events")
    args = parser.parse_args()
    content = load_content(args.content)
    script_steps = (
        TypeAdapter(list[ScriptStep]).validate_python(yaml.safe_load(args.scripts.read_text()))
        if args.scripts
        else []
    )
    run_context = new_run(content, build_world(content), args.seed, scripts=script_steps)
    asyncio.run(advance(run_context, args.minutes))
    if args.db is not None:
        checkpoint(run_context, open_store(args.db))
    sys.stdout.writelines(
        describe(event) for event in run_context.events if args.all or event.type not in QUIET_TYPES
    )


if __name__ == "__main__":
    main()

