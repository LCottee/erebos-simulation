"""Tests the LLM gateway and its helpers (invariant 7).

Covers call priority, timeouts, one repair attempt for an invalid answer, replay from a recorded cassette,
the OpenAI-compatible provider, streaming, the token budget, moderation and the model file check.
"""

import asyncio
import hashlib
import json
from pathlib import Path
from typing import cast

import httpx
import pytest
from pydantic import BaseModel, Field

from hidden_agenda.content_schemas.models import (
    BudgetTierTuning,
    HardwareTier,
    ModerationRule,
    SamplingProfile,
)
from hidden_agenda.llm.budget import bucket_for, can_spend, charge_call
from hidden_agenda.llm.cassette import Cassette, CassetteMiss
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.manifest import check_models
from hidden_agenda.llm.models import (
    P0_CONVERSATION,
    P1_BLOCKING,
    P2_SPECULATIVE,
    BudgetState,
    ChatMessage,
    LlmRequest,
    ModelEntry,
    ModelManifest,
    RequestSpec,
)
from hidden_agenda.llm.moderation import hard_blocked
from hidden_agenda.llm.providers.llama_cpp import server_args, server_environment
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.llm.providers.openai_compatible import OpenAICompatibleProvider
from hidden_agenda.llm.streaming import FieldStreamer

SAMPLING = SamplingProfile(temperature=0.7, max_tokens=100)
REPAIR = "Invalid: {error}"


def test_llama_server_process_gets_no_application_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The managed server receives a per-launch key but not backend or Langfuse credentials."""
    monkeypatch.setenv("HA_TOKEN", "canary-token")
    monkeypatch.setenv("HA_REMOTE_KEY", "canary-key")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "canary-secret")
    args = server_args(
        Path("llama-server.exe"),
        Path("model.gguf"),
        1234,
        HardwareTier(ctx=1024, parallel=1),
        "local-key",
    )

    assert args[args.index("--api-key") + 1] == "local-key"
    assert "HA_TOKEN" not in server_environment()
    assert "HA_REMOTE_KEY" not in server_environment()
    assert "LANGFUSE_SECRET_KEY" not in server_environment()


class Answer(BaseModel):
    """A small structured answer the tests ask the model for."""

    say: str = Field(max_length=40)
    choice: str


def request(priority: int = P1_BLOCKING, text: str = "hello") -> object:
    """Builds a talker request for an `Answer` with the given priority and user text."""
    return build_request(
        RequestSpec(
            profile="talker",
            sampling=SAMPLING,
            priority=priority,
            actor="char:hale",
            t=400,
        ),
        [ChatMessage(role="user", content=text)],
        Answer,
    )


def gateway(provider: MockProvider, cassette: Cassette | None = None) -> Gateway:
    """Builds a gateway with two parallel slots that records into the given or a new cassette."""
    return Gateway(provider, cassette or Cassette(), "model:test", REPAIR, parallel=2)


def valid_answer(say: str = "hi", choice: str = "A") -> str:
    """Returns the JSON text of a valid `Answer`."""
    return json.dumps({"say": say, "choice": choice})


def test_local_requests_cache_and_pin_non_player_slots() -> None:
    """NPC calls enable cache reuse and consistently use a non-player slot."""
    provider = OpenAICompatibleProvider(
        "http://localhost/v1",
        "local",
        lambda: None,
        httpx.AsyncClient(),
        local_slots=4,
    )
    llm_request = cast(LlmRequest, request())

    first = provider.body(llm_request, False)
    second = provider.body(llm_request, False)

    assert first["cache_prompt"] is True
    assert first["id_slot"] == second["id_slot"]
    assert 1 <= cast(int, first["id_slot"]) <= 3


def test_a_conversation_call_is_not_stuck_behind_a_slow_speculative_call() -> None:
    """A player conversation call finishes before a slow speculative call that started first."""
    mock = MockProvider({"Answer": ["SLEEP:0.3", valid_answer("slow"), valid_answer("fast")]})
    llm_gateway = gateway(mock)

    async def scenario() -> list[str]:
        order: list[str] = []

        async def ask(priority: int, text: str) -> None:
            result = await llm_gateway.call(request(priority, text), Answer)  # type: ignore[arg-type]
            assert result.value is not None
            order.append(result.value.say)

        slow = asyncio.create_task(ask(P2_SPECULATIVE, "background"))
        await asyncio.sleep(0.01)
        await ask(P0_CONVERSATION, "player")
        await slow
        return order

    assert asyncio.run(scenario()) == ["fast", "slow"]


def test_a_waiting_blocking_call_is_served_before_a_waiting_speculative_call() -> None:
    """When a slot frees up, a waiting blocking call goes ahead of a speculative call that queued earlier."""
    mock = MockProvider({"Answer": ["SLEEP:0.05", valid_answer("first"), valid_answer("p1"), valid_answer("p2")]})
    llm_gateway = gateway(mock)

    async def scenario() -> list[str]:
        order: list[str] = []

        async def ask(priority: int, text: str) -> None:
            result = await llm_gateway.call(request(priority, text), Answer)  # type: ignore[arg-type]
            assert result.value is not None
            order.append(f"{text}:{result.value.say}")

        first = asyncio.create_task(ask(P2_SPECULATIVE, "a"))
        await asyncio.sleep(0.01)
        speculative = asyncio.create_task(ask(P2_SPECULATIVE, "b"))
        await asyncio.sleep(0.01)
        blocking = asyncio.create_task(ask(P1_BLOCKING, "c"))
        await asyncio.gather(first, speculative, blocking)
        return order

    assert asyncio.run(scenario()) == ["a:first", "c:p1", "b:p2"]


def test_timeout_falls_back_and_is_recorded() -> None:
    """A call that runs past its timeout returns no value, a timeout fallback, and records both."""
    mock = MockProvider({"Answer": ["SLEEP:1", valid_answer()]})
    llm_gateway = gateway(mock)

    result = asyncio.run(llm_gateway.call(request(), Answer, timeout_s=0.05))  # type: ignore[arg-type]

    assert result.value is None
    assert result.fallback == "timeout"
    assert llm_gateway.cassette.records[-1].fallback == "timeout"
    assert llm_gateway.cassette.records[-1].response is None


def test_invalid_answer_gets_one_repair_with_the_error() -> None:
    """An invalid answer is retried once with the validation error, and the retry's answer is used."""
    mock = MockProvider({"Answer": ['{"say": "x"}', valid_answer("fixed")]})
    llm_gateway = gateway(mock)

    result = asyncio.run(llm_gateway.call(request(), Answer))  # type: ignore[arg-type]

    assert result.value is not None and result.value.say == "fixed"
    assert mock.calls[1].messages[-1].content.startswith("Invalid: choice")
    assert [record.repair for record in llm_gateway.cassette.records] == [True, False]


def test_semantic_check_failure_twice_falls_back() -> None:
    """An answer that fails the caller's own check twice gives a schema fallback."""
    mock = MockProvider({"Answer": [valid_answer(choice="Z"), valid_answer(choice="Z")]})
    llm_gateway = gateway(mock)

    def letter(value: Answer) -> str | None:
        return None if value.choice in "ABC" else f"unknown option {value.choice}"

    result = asyncio.run(llm_gateway.call(request(), Answer, check=letter))  # type: ignore[arg-type]

    assert result.value is None
    assert result.fallback == "schema"


def test_provider_error_falls_back() -> None:
    """A provider error gives a provider-error fallback."""
    llm_gateway = gateway(MockProvider({"Answer": ["ERROR"]}))

    result = asyncio.run(llm_gateway.call(request(), Answer))  # type: ignore[arg-type]

    assert result.fallback == "provider_error"


def test_identical_requests_replay_their_own_answers_in_order() -> None:
    """Two identical recorded requests replay their two answers in the order they were recorded."""
    live = gateway(MockProvider({"Answer": [valid_answer("one"), valid_answer("two")]}))
    asyncio.run(live.call(request(), Answer))  # type: ignore[arg-type]
    asyncio.run(live.call(request(), Answer))  # type: ignore[arg-type]
    replay = Gateway(None, Cassette(live.cassette.records, replay=True), "model:test", REPAIR, 2)

    answers = [asyncio.run(replay.call(request(), Answer)).value for _ in range(2)]  # type: ignore[arg-type]

    assert [answer.say for answer in answers if answer] == ["one", "two"]


def test_replayed_timeout_falls_back_again() -> None:
    """A recorded timeout replays as a timeout fallback."""
    live = gateway(MockProvider({"Answer": ["SLEEP:1", valid_answer()]}))
    asyncio.run(live.call(request(), Answer, timeout_s=0.01))  # type: ignore[arg-type]
    replay = Gateway(None, Cassette(live.cassette.records, replay=True), "model:test", REPAIR, 2)

    assert asyncio.run(replay.call(request(), Answer)).fallback == "timeout"  # type: ignore[arg-type]


def test_cassette_miss_fails_loudly() -> None:
    """Replaying a request with no recorded answer raises `CassetteMiss`."""
    replay = Gateway(None, Cassette([], replay=True), "model:test", REPAIR, 2)

    with pytest.raises(CassetteMiss):
        asyncio.run(replay.call(request(), Answer))  # type: ignore[arg-type]


def chat_completion(content: str) -> dict[str, object]:
    """Returns an OpenAI-style chat completion body with the given message content."""
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 5},
    }


def test_openai_provider_sends_schema_and_key_only_in_header() -> None:
    """The provider sends the answer's JSON schema and puts the API key only in the Authorization header."""
    seen: list[httpx.Request] = []

    def handler(http_request: httpx.Request) -> httpx.Response:
        seen.append(http_request)
        return httpx.Response(200, json=chat_completion(valid_answer()))

    async def scenario() -> str:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider("https://api.example/v1", "m", lambda: "sk-x", client)
            reply = await provider.complete(request(), None)  # type: ignore[arg-type]
            return reply.text

    assert json.loads(asyncio.run(scenario()))["choice"] == "A"
    body = json.loads(seen[0].content)
    assert body["response_format"]["json_schema"]["name"] == "Answer"
    assert "repeat_penalty" not in body
    assert seen[0].headers["Authorization"] == "Bearer sk-x"
    assert "sk-x" not in seen[0].content.decode()


def test_openai_provider_streams_deltas() -> None:
    """A streamed reply passes each text piece to the callback and returns the full text and token count."""
    text = valid_answer("streamed")
    pieces = [text[:10], text[10:]]
    lines = [
        *(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}" for piece in pieces),
        f"data: {json.dumps({'choices': [], 'usage': {'completion_tokens': 7}})}",
        "data: [DONE]",
    ]

    def handler(_http_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="\n\n".join(lines))

    async def scenario() -> tuple[str, list[str], int]:
        got: list[str] = []
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OpenAICompatibleProvider("http://x/v1", "m", lambda: None, client)
            reply = await provider.complete(request(), got.append)  # type: ignore[arg-type]
            return reply.text, got, reply.tokens_out

    full, got, tokens = asyncio.run(scenario())
    assert full == text
    assert got == pieces
    assert tokens == 7


def test_field_streamer_decodes_say_across_chunks() -> None:
    """The streamer decodes the escaped `say` field correctly when the JSON arrives in three-character chunks."""
    streamer = FieldStreamer("say")
    raw = '{"emotion":"fear","say":"I wasn\\"t th\\u00e9re.\\nSorry","decisions":[]}'

    decoded = "".join(streamer.feed(raw[start : start + 3]) for start in range(0, len(raw), 3))

    assert decoded == 'I wasn"t th\u00e9re.\nSorry'
    assert streamer.done


def test_field_streamer_waits_for_the_colon_before_finding_a_quote() -> None:
    """A chunk ending after the key name must not read the key quote as the value quote."""
    streamer = FieldStreamer("say")

    assert streamer.feed('{"say"') == ""
    assert streamer.feed(': "') == ""
    assert streamer.feed('hello"}') == "hello"


def test_budget_bucket_refills_and_caps() -> None:
    """Spending stops at the tier limit per kind, and the bucket resets only once its period has passed."""
    tier = BudgetTierTuning(strategic=2, exchanges=1, reflection=1, out_tokens=500)
    state = bucket_for(BudgetState(bucket_start=360), 365, 360)
    state = charge_call(charge_call(state, "strategic", 100), "strategic", 100)

    assert not can_spend(state, "strategic", tier)
    assert can_spend(state, "exchanges", tier)
    assert bucket_for(state, 375, 360) == BudgetState(bucket_start=375)
    assert bucket_for(state, 370, 360) is state


def test_hard_block_matches_rules_case_insensitively() -> None:
    """A moderation rule matches text whatever its case and returns the rule id."""
    rules = [ModerationRule(id="r", pattern=r"\bforbidden\b")]

    assert hard_blocked("This is FORBIDDEN text", rules) == "r"
    assert hard_blocked("fine text", rules) is None


def test_model_check_rejects_a_changed_file(tmp_path: Path) -> None:
    """A model file matches its manifest entry until its bytes change."""
    data = b"gguf bytes"
    (tmp_path / "a.gguf").write_bytes(data)
    entry = ModelEntry(
        model_id="m",
        label="M",
        filename="a.gguf",
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        min_vram_gb=8,
        licence="apache-2.0",
    )
    manifest = ModelManifest(models=[entry])

    assert check_models(tmp_path, manifest)[0].matches
    (tmp_path / "a.gguf").write_bytes(b"other bytes")
    assert not check_models(tmp_path, manifest)[0].matches
