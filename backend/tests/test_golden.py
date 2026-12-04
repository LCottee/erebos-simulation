"""Tests the golden scenario, a fixed scripted run whose event log must never change by accident.

Reyes plants Hale's glove in the cold-store freezer and tells Quinlan that Hale took the sample;
Quinlan searches, inspects the glove and comes to suspect Hale. The hash of the event log is committed,
so any change to rules or content that alters the log shows up here.
"""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.turn import step_tick
from tests.builders import golden_run

END_T = 410
BACKEND = Path(__file__).resolve().parents[1]
HASH_FILE = Path(__file__).resolve().parent / "fixtures" / "golden_hash.txt"
HASH_SCRIPT = "from tests.test_golden import run_to_end, log_hash; print(log_hash(run_to_end()))"


def run_to_end() -> RunContext:
    """Plays the golden run tick by tick until 06:50 and returns it."""
    ctx = golden_run()
    while ctx.state.world.t < END_T:
        step_tick(ctx)
    return ctx


def log_hash(ctx: RunContext) -> str:
    """Returns a SHA-256 hex digest of the run's event log, in order."""
    digest = hashlib.sha256()
    for event in ctx.events:
        digest.update(event.model_dump_json().encode())
    return digest.hexdigest()


def culprit_confidence(ctx: RunContext, observer: str, suspect: str) -> float:
    """Returns the observer's highest confidence in any claim that the suspect is the culprit, or 0 if none."""
    minds = ctx.state.minds
    return max(
        (
            belief.confidence
            for claim_id, belief in minds.beliefs.get(observer, {}).items()
            if minds.claims[claim_id].prop.predicate == "is_culprit_of"
            and minds.claims[claim_id].prop.subject == suspect
        ),
        default=0.0,
    )


def test_quinlan_suspects_hale_from_the_planted_glove() -> None:
    """No action fails, the glove stays in the freezer, and Quinlan believes Hale is the culprit at 0.5 or more."""
    ctx = run_to_end()

    assert [event for event in ctx.events if event.outcome == "failure"] == []
    assert ctx.state.world.items["item:glove_hale"].holder == "cont:cold_store_freezer"
    assert culprit_confidence(ctx, "char:quinlan", "char:hale") >= 0.5


def test_reyes_lie_is_recorded_as_insincere() -> None:
    """The only assertion in the run is Reyes's accusation, recorded as insincere."""
    ctx = run_to_end()

    assertions = ctx.state.minds.assertions
    assert len(assertions) == 1
    assert assertions[0].speaker == "char:reyes"
    assert assertions[0].sincere is False


def test_hale_never_learns_of_the_plant() -> None:
    """Hale learns no fact about the planting and does not suspect themself."""
    ctx = run_to_end()
    minds = ctx.state.minds

    hale_facts = [minds.facts[entry.fact_id].prop for entry in minds.knowledge.get("char:hale", [])]
    assert all(prop.predicate != "planted" for prop in hale_facts)
    assert culprit_confidence(ctx, "char:hale", "char:hale") == 0.0


def test_golden_hash_is_committed() -> None:
    """The golden run's event-log hash equals the committed hash."""
    committed = HASH_FILE.read_text().strip()

    assert log_hash(run_to_end()) == committed, (
        "Golden log changed. If intended, run: .venv/bin/python -m tests.update_golden"
    )


def test_same_seed_gives_the_same_log() -> None:
    """Running the golden scenario twice gives identical event logs."""
    assert log_hash(run_to_end()) == log_hash(run_to_end())


def test_log_does_not_depend_on_hash_seed() -> None:
    """The event log is the same under different Python hash seeds, so no code iterates sets in hash order."""
    hashes = set()
    for hash_seed in ("0", "12345"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        completed = subprocess.run(
            [sys.executable, "-c", HASH_SCRIPT],
            cwd=BACKEND,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        hashes.add(completed.stdout.strip())

    assert hashes == {log_hash(run_to_end())}
    
