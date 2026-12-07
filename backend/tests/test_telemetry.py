"""Tests for opt-in tracing interfaces and gateway trace detail."""

import asyncio
from typing import cast

import pytest
from pydantic import BaseModel

from hidden_agenda.content_schemas.models import SamplingProfile
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import ChatMessage, LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.telemetry.factory import build_tracer
from hidden_agenda.telemetry.models import SpanHandle, TelemetryTuning, TraceHandle
from hidden_agenda.telemetry.tracer import Tracer


class FakeTracer(Tracer):
    """In-memory tracer used to assert observation structure."""

    def __init__(self) -> None:
        self.traces: list[TraceHandle] = []
        self.spans: list[SpanHandle] = []
        self.events: list[dict[str, object]] = []
        self.urls: dict[str, str] = {}

    def start_trace(
        self,
        run_id: str,
        name: str,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> TraceHandle:
        handle = TraceHandle(trace_id=f"trace:{len(self.traces)}", run_id=run_id, name=name)
        self.traces.append(handle)
        self.events.append({"kind": "trace.start", "handle": handle, "attributes": attributes, "input": input})
        return handle

    def start_span(
        self,
        trace: TraceHandle | None,
        name: str,
        as_type: str = "span",
        parent: SpanHandle | None = None,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> SpanHandle:
        handle = SpanHandle(
            span_id=f"span:{len(self.spans)}",
            trace_id=trace.trace_id if trace is not None else "",
            name=name,
            as_type=as_type,
        )
        self.spans.append(handle)
        self.events.append(
            {
                "kind": "span.start",
                "handle": handle,
                "parent": parent,
                "attributes": attributes,
                "input": input,
            }
        )
        return handle

    def end_span(
        self,
        span: SpanHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        self.events.append(
            {
                "kind": "span.end",
                "handle": span,
                "output": output,
                "attributes": attributes,
                "error": error,
            }
        )

    def end_trace(
        self,
        trace: TraceHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        self.events.append(
            {
                "kind": "trace.end",
                "handle": trace,
                "output": output,
                "attributes": attributes,
                "error": error,
            }
        )

    def link(
        self,
        span: SpanHandle,
        target_trace_id: str,
        attributes: dict[str, object] | None = None,
    ) -> None:
        self.events.append(
            {
                "kind": "link",
                "handle": span,
                "target": target_trace_id,
                "attributes": attributes,
            }
        )

    def flush(self, timeout_s: float | None = None) -> None:
        del timeout_s

    def shutdown(self, timeout_s: float | None = None) -> None:
        del timeout_s

    def trace_url(self, run_id: str) -> str | None:
        return self.urls.get(run_id)


class Answer(BaseModel):
    ok: bool = True


def test_gateway_records_run_attribution_and_exact_messages() -> None:
    tracer = FakeTracer()
    provider = MockProvider(replies={"Answer": ['{"ok":true}']})
    gateway = Gateway(provider, Cassette(), "mock-model", "Fix: {error}", 2, tracer=tracer)
    request = LlmRequest(
        profile="strategist",
        priority=1,
        actor="char:okafor",
        t=360,
        messages=[
            ChatMessage(role="system", content="[PERSONA] exact persona"),
            ChatMessage(role="user", content="[OPTIONS] exact options"),
        ],
        schema_name="Answer",
        output_schema='{"type":"object"}',
        sampling=SamplingProfile(temperature=0.2, top_p=0.9, max_tokens=128),
        budget_kind="strategic",
    )
    result = asyncio.run(gateway.call(request, Answer, run_id="run:test"))
    assert result.value is not None
    trace_starts = [event for event in tracer.events if event["kind"] == "trace.start"]
    span_starts = [event for event in tracer.events if event["kind"] == "span.start"]
    first_trace = cast(TraceHandle, trace_starts[0]["handle"])
    assert first_trace.run_id == "run:test"
    generation = span_starts[0]
    first_span = cast(SpanHandle, generation["handle"])
    assert first_span.as_type == "generation"
    input_payload = generation["input"]
    assert isinstance(input_payload, dict)
    assert input_payload["ha.messages"] == [
        {"role": "system", "content": "[PERSONA] exact persona"},
        {"role": "user", "content": "[OPTIONS] exact options"},
    ]
    assert input_payload["ha.request_hash"]


def test_tracing_is_off_without_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HA_TRACING", raising=False)
    tuning = build_tuning()
    tracer = build_tracer(tuning)
    assert tracer.__class__.__name__ == "NullTracer"


def test_missing_langfuse_keys_warn_once(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("HA_TRACING", "langfuse")
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    tracer = build_tracer(build_tuning())
    assert tracer.__class__.__name__ == "NullTracer"
    assert "Langfuse tracing is enabled" in caplog.text


def test_trace_data_does_not_contain_provider_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "canary-secret-value"
    monkeypatch.setenv("HA_REMOTE_KEY", canary)
    monkeypatch.setenv("HA_TOKEN", canary)
    tracer = FakeTracer()
    provider = MockProvider(replies={"Answer": ['{"ok":true}']})
    gateway = Gateway(provider, Cassette(), "mock-model", "Fix: {error}", 2, tracer=tracer)
    request = LlmRequest(
        profile="strategist",
        priority=1,
        actor="char:okafor",
        t=360,
        messages=[ChatMessage(role="system", content="[PERSONA] no secret")],
        schema_name="Answer",
        output_schema='{"type":"object"}',
        sampling=SamplingProfile(temperature=0.2, top_p=0.9, max_tokens=128),
        budget_kind="strategic",
    )
    asyncio.run(gateway.call(request, Answer, run_id="run:privacy"))
    serialized = repr(tracer.events)
    assert canary not in serialized


def build_tuning() -> TelemetryTuning:
    return TelemetryTuning(
        export_queue_size=16,
        flush_timeout_s=1,
        max_prompt_section_chars=0,
        full_detail_kinds=["generation", "span"],
    )
