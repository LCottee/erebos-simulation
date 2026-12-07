"""Rewrites the committed golden test files; run it with `python -m tests.update_golden`.

It rewrites the expected hash of the golden run's event log, and `fixtures/scenario_min.yaml`,
which is the golden world dumped as a hand-readable starting state.
"""

from pathlib import Path

import yaml

from hidden_agenda.epistemics.models import Minds
from hidden_agenda.scenario.models import Fixture
from tests.builders import INCIDENT, golden_world
from tests.test_golden import HASH_FILE, log_hash, run_to_end

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "scenario_min.yaml"
HEADER = "# Hand-written starting state (docs/10 §3): the golden world. Fields equal to their defaults are omitted.\n"


def main() -> None:
    """Writes the golden world fixture and the golden event-log hash to disk."""
    fixture = Fixture(world=golden_world(), minds=Minds(), incident=INCIDENT)
    dumped = fixture.model_dump(mode="json", exclude_defaults=True)
    dumped.setdefault("minds", {})
    FIXTURE.write_text(
        HEADER + yaml.safe_dump(dumped, sort_keys=True, allow_unicode=True),
        encoding="utf-8",
    )
    HASH_FILE.write_text(log_hash(run_to_end()) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
