"""Writes the JSON Schema of every API data-transfer object (DTO) to `schemas/v1/` (docs/08 §14).

The Unity client's C# types are generated from these files. `python -m hidden_agenda.tools.export_schemas`
rewrites them; with `--check` it writes nothing and exits 1 if any file is out of date.
"""

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel

from hidden_agenda.api.dto.commands import Command, CommandAccepted, CreateRun, RunCreated, RunList
from hidden_agenda.api.dto.debrief import DebriefManifest, DebriefSection
from hidden_agenda.api.dto.errors import ErrorBody
from hidden_agenda.api.dto.player import Envelope, PlayerNotes, PlayerView, ViewDelta, ViewSince
from hidden_agenda.api.dto.system import Health, ModelInventory, ProviderPublic, ProviderUpdate

DTOS: list[type[BaseModel]] = [
    Command,
    CommandAccepted,
    CreateRun,
    DebriefManifest,
    DebriefSection,
    Envelope,
    ErrorBody,
    Health,
    ModelInventory,
    PlayerNotes,
    PlayerView,
    ProviderPublic,
    ProviderUpdate,
    RunCreated,
    RunList,
    ViewDelta,
    ViewSince,
]
SCHEMA_DIR = Path(__file__).resolve().parents[3] / "schemas" / "v1"


def rendered_schemas() -> dict[str, str]:
    """Returns each DTO's schema file name (`<ClassName>.json`) mapped to its JSON text."""
    return {
        f"{dto.__name__}.json": json.dumps(dto.model_json_schema(), indent=2, sort_keys=True) + "\n"
        for dto in DTOS
    }


def stale_files(target: Path) -> list[str]:
    """Returns the names of schema files in `target` that are missing, out of date, or no longer generated."""
    expected = rendered_schemas()
    present = {path.name for path in target.glob("*.json")} if target.exists() else set()
    changed = [
        name
        for name, text in expected.items()
        if not (target / name).exists() or (target / name).read_text() != text
    ]
    return sorted(set(changed) | (present - set(expected)))


def main() -> None:
    """Replaces every schema file in the output folder, or with `--check` lists stale files and exits 1 if any."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=SCHEMA_DIR)
    args = parser.parse_args()
    if args.check:
        stale = stale_files(args.out)
        sys.stderr.write("".join(f"stale: {name}\n" for name in stale))
        sys.exit(1 if stale else 0)
    args.out.mkdir(parents=True, exist_ok=True)
    for old_file in args.out.glob("*.json"):
        old_file.unlink()
    for name, text in rendered_schemas().items():
        (args.out / name).write_text(text)


if __name__ == "__main__":
    main()
