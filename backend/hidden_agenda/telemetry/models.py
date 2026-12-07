"""Small data types shared by tracing implementations and runtime callers."""

from pydantic import BaseModel, ConfigDict


class TelemetryTuning(BaseModel):
    """Limits for optional trace export.

    Attributes:
        export_queue_size: Maximum trace events waiting for the exporter.
        flush_timeout_s: Maximum time spent flushing traces during shutdown.
        max_prompt_section_chars: Maximum characters kept in a prompt section; zero keeps every section.
        full_detail_kinds: Observation kinds recorded in full detail.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    export_queue_size: int
    flush_timeout_s: float
    max_prompt_section_chars: int
    full_detail_kinds: list[str]


class TraceHandle(BaseModel):
    """A trace created for one run unit of work."""

    model_config = ConfigDict(frozen=True)

    trace_id: str
    run_id: str
    name: str


class SpanHandle(BaseModel):
    """A span inside a trace."""

    model_config = ConfigDict(frozen=True)

    span_id: str
    trace_id: str
    name: str
    as_type: str
