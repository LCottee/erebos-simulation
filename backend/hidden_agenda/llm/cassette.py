"""The cassette: records every LLM call of a run so the run can be replayed exactly (docs/09 §3.5).

Like a tape recorder, the cassette stores each request's hash with the model's answer. In
replay mode it plays those answers back in order instead of calling a model, which makes runs
reproducible for tests, debugging and the debrief even though live sampling is random.

Speculative calls (started early, before the game knows it needs them) are kept aside until
the game either commits to using them or discards them.
"""

import hashlib
import json
from pathlib import Path

from hidden_agenda.llm.models import CallRecord, LlmRequest


class CassetteMissError(Exception):
    """Raised in replay mode when a request has no recorded answer. Replay never falls back to a live call."""


CassetteMiss = CassetteMissError


def request_hash(request: LlmRequest, model_id: str) -> str:
    """Returns a SHA-256 hash of everything that determines the model's answer.

    The hash covers the model id, profile, sampling settings, messages and output schema, written
    as canonical JSON so the same request always gives the same hash.
    """
    body = {
        "model_id": model_id,
        "profile": request.profile,
        "temperature": request.sampling.temperature,
        "top_p": request.sampling.top_p,
        "max_tokens": request.sampling.max_tokens,
        "messages": [message.model_dump() for message in request.messages],
        "schema_name": request.schema_name,
        "schema_sha": hashlib.sha256(request.output_schema.encode()).hexdigest(),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


class Cassette:
    """The run's log of LLM calls. In replay mode it answers from the committed records, in order.

    The same request can be made several times in a run; each repeat is told apart by its
    occurrence number (0 for the first time the hash appears, 1 for the second, and so on).
    """

    def __init__(self, records: list[CallRecord] | None = None, replay: bool = False) -> None:
        """Creates a cassette.

        Args:
            records: Earlier records: the run's own `llm_calls` rows when resuming, or a cassette file.
            replay: If true, `lookup` serves recorded answers and no live calls are made.
        """
        self.records: list[CallRecord] = list(records or [])
        self.pending: list[CallRecord] = []
        self.replay = replay
        self.served: dict[str, int] = {}

    def occurrence(self, key: str) -> int:
        """Returns how many committed calls with request hash `key` this run has made so far."""
        if self.replay:
            return self.served.get(key, 0)
        return sum(1 for r in self.records if r.request_hash == key and r.committed and not r.repair)

    def lookup(self, key: str) -> CallRecord:
        """Returns the recorded answer for the next occurrence of request hash `key` (replay mode).

        Raises:
            CassetteMissError: If there is no such record.
        """
        index = self.served.get(key, 0)
        matches = [
            record for record in self.records if record.request_hash == key and record.committed and not record.repair
        ]
        if index >= len(matches):
            raise CassetteMissError(f"no recorded answer for {key[:12]} occurrence {index}")
        self.served[key] = index + 1
        return matches[index]

    def append(self, record: CallRecord) -> None:
        """Adds a record in live mode; does nothing in replay mode.

        A speculative (uncommitted) record waits in `pending` until it is committed or discarded,
        so stored records are never rewritten.
        """
        if self.replay:
            return
        (self.records if record.committed else self.pending).append(record)

    def commit(self, key: str) -> bool:
        """Moves the pending speculative answer for `key` into the log, numbered as its next occurrence.

        Records of invalid first answers that triggered a repair retry for the same hash move with it.

        Returns:
            False if no speculative answer for `key` is pending.
        """
        answer = next((r for r in self.pending if r.request_hash == key and not r.repair), None)
        if answer is None:
            return False
        repairs = [r for r in self.pending if r.request_hash == key and r.repair]
        self.pending = [r for r in self.pending if r.request_hash != key]
        self.records += repairs
        self.records.append(answer.model_copy(update={"committed": True, "occurrence": self.occurrence(key)}))
        return True

    def discard(self) -> None:
        """Moves every unused speculative record into the log as uncommitted; replay ignores them."""
        self.records += self.pending
        self.pending = []


def save_cassette(records: list[CallRecord], path: Path) -> None:
    """Writes call records to `path`, one JSON object per line."""
    path.write_text("".join(record.model_dump_json() + "\n" for record in records), encoding="utf-8")


def load_cassette(path: Path) -> list[CallRecord]:
    """Reads call records from a JSON-lines cassette file, skipping blank lines."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [CallRecord.model_validate_json(line) for line in lines if line.strip()]
