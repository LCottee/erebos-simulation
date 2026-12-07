"""Langfuse export implementation.

Only this module imports the Langfuse SDK. It creates no SDK objects until tracing is enabled and
exports observations through a bounded background queue.
"""

import queue
import threading
import uuid
from typing import Literal, Protocol

from pydantic import BaseModel

from hidden_agenda.telemetry.models import SpanHandle, TraceHandle
from hidden_agenda.telemetry.tracer import Tracer

EventKind = Literal["start_trace", "start_span", "end_span", "end_trace", "link", "score", "flush", "shutdown"]


class TuningLike(Protocol):
    """Fields Langfuse export needs from tuning."""

    @property
    def export_queue_size(self) -> int:
        """Maximum queued export events."""
        ...

    @property
    def flush_timeout_s(self) -> float:
        """Maximum shutdown flush time."""
        ...


class TraceEvent(BaseModel):
    """One export event stored in the bounded queue."""

    kind: EventKind
    handle_id: str | None = None
    run_id: str | None = None
    trace_id: str | None = None
    parent_id: str | None = None
    name: str | None = None
    as_type: str = "span"
    attributes: dict[str, object] | None = None
    input: object | None = None
    output: object | None = None
    error: str | None = None
    target_trace_id: str | None = None
    score_name: str | None = None
    score_value: float | str | None = None
    score_comment: str | None = None


class LangfuseTracer(Tracer):
    """Non-blocking Langfuse exporter with a bounded in-process queue."""

    def __init__(self, tuning: TuningLike, public_key: str, secret_key: str, host: str) -> None:
        """Creates a tracer and starts its exporter when the first event arrives."""
        self.tuning = tuning
        self.public_key = public_key
        self.secret_key = secret_key
        self.host = host.rstrip("/")
        self.events: queue.Queue[TraceEvent] = queue.Queue(maxsize=max(1, tuning.export_queue_size))
        self._thread: threading.Thread | None = None
        self._started = False
        self._stop = False
        self._lock = threading.Lock()
        self._urls: dict[str, str] = {}

    def _worker(self) -> None:
        from langfuse import Langfuse, propagate_attributes

        client = Langfuse(
            public_key=self.public_key,
            secret_key=self.secret_key,
            host=self.host,
            tracing_enabled=True,
        )
        native: dict[str, object] = {}
        while not self._stop:
            try:
                event = self.events.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                if event.kind == "start_trace":
                    self._start_trace(client, propagate_attributes, native, event)
                elif event.kind == "start_span":
                    self._start_span(native, event)
                elif event.kind == "end_span":
                    self._end_span(native, event)
                elif event.kind == "end_trace":
                    self._end_trace(native, event)
                elif event.kind == "link":
                    self._link(native, event)
                elif event.kind == "score":
                    self._score(native, event)
                elif event.kind == "flush":
                    client.flush()
                elif event.kind == "shutdown":
                    client.flush()
                    client.shutdown()
                    self._stop = True
            except Exception:
                continue
            finally:
                self.events.task_done()

    def _start_trace(
        self,
        client: object,
        propagate_attributes: object,
        native: dict[str, object],
        event: TraceEvent,
    ) -> None:
        run_id = event.run_id or ""
        handle_id = event.handle_id or uuid.uuid4().hex
        metadata = event.attributes or {}
        with propagate_attributes(session_id=run_id):  # type: ignore[operator]
            root = client.start_observation(  # type: ignore[attr-defined]
                name=event.name or "trace",
                as_type="span",
                input=event.input,
                metadata=metadata,
            )
        native[handle_id] = root
        trace_id = str(getattr(root, "trace_id", handle_id))
        with self._lock:
            self._urls[run_id] = f"{self.host}/trace/{trace_id}"

    def _start_span(self, native: dict[str, object], event: TraceEvent) -> None:
        handle_id = event.handle_id or uuid.uuid4().hex
        parent = native.get(event.parent_id or "")
        if parent is None:
            parent = native.get(event.trace_id or "")
        if parent is None:
            return
        child = parent.start_observation(  # type: ignore[attr-defined]
            name=event.name or "span",
            as_type=event.as_type,
            input=event.input,
            metadata=event.attributes or {},
        )
        native[handle_id] = child

    def _end_span(self, native: dict[str, object], event: TraceEvent) -> None:
        span = native.get(event.handle_id or "")
        if span is None:
            return
        kwargs: dict[str, object] = {}
        if event.output is not None:
            kwargs["output"] = event.output
        if event.attributes:
            kwargs["metadata"] = event.attributes
        if event.error:
            kwargs["level"] = "ERROR"
            kwargs["status_message"] = event.error
        span.update(**kwargs)  # type: ignore[attr-defined]
        span.end()  # type: ignore[attr-defined]

    def _end_trace(self, native: dict[str, object], event: TraceEvent) -> None:
        trace = native.get(event.handle_id or "")
        if trace is None:
            return
        kwargs: dict[str, object] = {}
        if event.output is not None:
            kwargs["output"] = event.output
        if event.attributes:
            kwargs["metadata"] = event.attributes
        if event.error:
            kwargs["level"] = "ERROR"
            kwargs["status_message"] = event.error
        trace.update(**kwargs)  # type: ignore[attr-defined]
        trace.end()  # type: ignore[attr-defined]

    def _link(self, native: dict[str, object], event: TraceEvent) -> None:
        span = native.get(event.handle_id or "")
        if span is None:
            return
        metadata = dict(event.attributes or {})
        metadata["ha.linked_trace_id"] = event.target_trace_id or ""
        span.update(metadata=metadata)  # type: ignore[attr-defined]

    def _score(self, native: dict[str, object], event: TraceEvent) -> None:
        trace = native.get(event.handle_id or "")
        if trace is None:
            return
        trace.score_trace(  # type: ignore[attr-defined]
            name=event.score_name or "score",
            value=event.score_value if event.score_value is not None else 0,
            comment=event.score_comment,
        )

    def _ensure_started(self) -> None:
        if self._started:
            return
        self._started = True
        self._thread = threading.Thread(
            target=self._worker,
            name="hidden-agenda-langfuse",
            daemon=True,
        )
        self._thread.start()

    def _put(self, event: TraceEvent) -> None:
        self._ensure_started()
        if self._stop:
            return
        try:
            self.events.put_nowait(event)
        except queue.Full:
            return

    def start_trace(
        self,
        run_id: str,
        name: str,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> TraceHandle:
        handle_id = uuid.uuid4().hex
        handle = TraceHandle(trace_id=handle_id, run_id=run_id, name=name)
        self._put(
            TraceEvent(
                kind="start_trace",
                handle_id=handle_id,
                run_id=run_id,
                name=name,
                attributes=attributes,
                input=input,
            )
        )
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
        handle_id = uuid.uuid4().hex
        trace_id = trace.trace_id if trace is not None else (parent.trace_id if parent is not None else "")
        handle = SpanHandle(span_id=handle_id, trace_id=trace_id, name=name, as_type=as_type)
        self._put(
            TraceEvent(
                kind="start_span",
                handle_id=handle_id,
                trace_id=trace_id,
                parent_id=parent.span_id if parent is not None else None,
                name=name,
                as_type=as_type,
                attributes=attributes,
                input=input,
            )
        )
        return handle

    def end_span(
        self,
        span: SpanHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        self._put(
            TraceEvent(
                kind="end_span",
                handle_id=span.span_id,
                output=output,
                attributes=attributes,
                error=error,
            )
        )

    def end_trace(
        self,
        trace: TraceHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        self._put(
            TraceEvent(
                kind="end_trace",
                handle_id=trace.trace_id,
                output=output,
                attributes=attributes,
                error=error,
            )
        )

    def link(
        self,
        span: SpanHandle,
        target_trace_id: str,
        attributes: dict[str, object] | None = None,
    ) -> None:
        self._put(
            TraceEvent(
                kind="link",
                handle_id=span.span_id,
                target_trace_id=target_trace_id,
                attributes=attributes,
            )
        )

    def score(
        self,
        trace: TraceHandle,
        name: str,
        value: float | str,
        comment: str | None = None,
    ) -> None:
        self._put(
            TraceEvent(
                kind="score",
                handle_id=trace.trace_id,
                score_name=name,
                score_value=value,
                score_comment=comment,
            )
        )

    def flush(self, timeout_s: float | None = None) -> None:
        del timeout_s
        self._put(TraceEvent(kind="flush"))

    def shutdown(self, timeout_s: float | None = None) -> None:
        limit = max(0.0, min(timeout_s or self.tuning.flush_timeout_s, 2.0))
        self._put(TraceEvent(kind="shutdown"))
        if self._thread is not None:
            self._thread.join(timeout=limit)

    def trace_url(self, run_id: str) -> str | None:
        with self._lock:
            return self._urls.get(run_id)
