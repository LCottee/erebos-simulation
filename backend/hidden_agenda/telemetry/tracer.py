"""Tracer interface and the no-op implementation used when tracing is disabled."""

from abc import ABC, abstractmethod

from hidden_agenda.telemetry.models import SpanHandle, TraceHandle


class Tracer(ABC):
    """Observation-only interface for run tracing."""

    @abstractmethod
    def start_trace(
        self,
        run_id: str,
        name: str,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> TraceHandle:
        """Starts a trace for one run unit of work."""

    @abstractmethod
    def start_span(
        self,
        trace: TraceHandle | None,
        name: str,
        as_type: str = "span",
        parent: SpanHandle | None = None,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> SpanHandle:
        """Starts a child observation in a trace."""

    @abstractmethod
    def end_span(
        self,
        span: SpanHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        """Finishes an observation."""

    @abstractmethod
    def end_trace(
        self,
        trace: TraceHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        """Finishes a trace."""

    @abstractmethod
    def link(
        self,
        span: SpanHandle,
        target_trace_id: str,
        attributes: dict[str, object] | None = None,
    ) -> None:
        """Links an observation to another trace."""

    @abstractmethod
    def flush(self, timeout_s: float | None = None) -> None:
        """Flushes queued observations without raising."""

    @abstractmethod
    def shutdown(self, timeout_s: float | None = None) -> None:
        """Stops tracing and flushes its queue."""

    @abstractmethod
    def trace_url(self, run_id: str) -> str | None:
        """Returns the developer-only URL for a run, if known."""

    def score(
        self,
        trace: TraceHandle,
        name: str,
        value: float | str,
        comment: str | None = None,
    ) -> None:
        """Adds an evaluation score to a trace when the exporter supports it."""
        del trace, name, value, comment


class NullTracer(Tracer):
    """Tracer implementation that does nothing and cannot fail."""

    def start_trace(
        self,
        run_id: str,
        name: str,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> TraceHandle:
        del attributes, input
        return TraceHandle(trace_id="", run_id=run_id, name=name)

    def start_span(
        self,
        trace: TraceHandle | None,
        name: str,
        as_type: str = "span",
        parent: SpanHandle | None = None,
        attributes: dict[str, object] | None = None,
        input: object | None = None,
    ) -> SpanHandle:
        del parent, attributes, input
        trace_id = trace.trace_id if trace is not None else ""
        return SpanHandle(span_id="", trace_id=trace_id, name=name, as_type=as_type)

    def end_span(
        self,
        span: SpanHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        del span, output, attributes, error

    def end_trace(
        self,
        trace: TraceHandle,
        output: object | None = None,
        attributes: dict[str, object] | None = None,
        error: str | None = None,
    ) -> None:
        del trace, output, attributes, error

    def link(
        self,
        span: SpanHandle,
        target_trace_id: str,
        attributes: dict[str, object] | None = None,
    ) -> None:
        del span, target_trace_id, attributes

    def flush(self, timeout_s: float | None = None) -> None:
        del timeout_s

    def shutdown(self, timeout_s: float | None = None) -> None:
        del timeout_s

    def trace_url(self, run_id: str) -> str | None:
        del run_id
        return None
