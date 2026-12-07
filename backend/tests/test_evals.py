"""Tests the evaluation harness, which plays whole runs headless and checks them for secret leaks (docs/09 §7).

A leak is a secret's text appearing in a prompt for a character who should not know it, or in the player's view.
"""

import asyncio
import json

from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import CallRecord, ChatMessage, LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.tools.evals import evaluate, p95, prompt_leaks
from tests.builders import content


def strategist(_request: LlmRequest) -> str:
    """Answers every mock strategic decision by holding with option A."""
    return json.dumps({"thought": "Hold.", "choice": "A"})


def test_a_full_mock_run_is_leak_free_and_counts_calls() -> None:
    """A full run against the mock model ends, makes model calls, and reports no prompt or view leaks."""
    bundle = content()
    mock = MockProvider(responders={"StrategicDecision": strategist})
    gateway = Gateway(mock, Cassette(), "mock", bundle.llm.repair_message, parallel=2)

    metrics = asyncio.run(evaluate(bundle, 2, gateway))

    assert metrics.ended
    assert metrics.llm_calls > 0
    assert 0 < metrics.logical_llm_calls <= metrics.llm_calls
    assert metrics.schema_fallbacks + metrics.timeout_fallbacks + metrics.provider_fallbacks <= metrics.fallbacks
    assert metrics.prompt_leaks == []
    assert metrics.view_leaks == []
    assert metrics.distinct_intentions_per_npc >= 0
    assert metrics.surprise_proxy >= 0
    assert set(metrics.player_involving_actions_by_act) == {1, 2, 3}


def test_prompt_leak_is_detected() -> None:
    """A prompt for one character that quotes another character's secret is reported as `actor@game time`."""
    record = CallRecord(
        request_hash="h", occurrence=0, profile="strategist", priority=1, actor="char:a", t=400,
        schema_name="StrategicDecision", messages=[ChatMessage(role="user", content="You know: B owes debts.")],
        response="{}", tokens=1, latency_ms=10, fallback=None, committed=True, repair=False,
    )  # fmt: skip

    leaks = prompt_leaks([record], {"char:b": ["B owes debts."]})

    assert leaks == ["char:a@400"]


def test_p95_picks_the_upper_tail() -> None:
    """The 95th percentile of 1..100 is 95, and of an empty list is 0."""
    assert p95([float(value) for value in range(1, 101)]) == 95.0
    assert p95([]) == 0.0
