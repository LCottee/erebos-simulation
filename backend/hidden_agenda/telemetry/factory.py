"""Builds the configured tracer without importing Langfuse when tracing is disabled."""

import logging
import os
import sys
from typing import Protocol

from hidden_agenda.telemetry.tracer import NullTracer, Tracer

LOG = logging.getLogger("hidden_agenda.telemetry")


class TuningLike(Protocol):
    """Fields tracing export needs."""

    @property
    def export_queue_size(self) -> int:
        """Maximum queued export events."""
        ...

    @property
    def flush_timeout_s(self) -> float:
        """Maximum shutdown flush time."""
        ...


def build_tracer(tuning: TuningLike) -> Tracer:
    """Creates a tracer from `HA_TRACING` and environment credentials.

    Packaged builds ignore tracing even if the environment variable is set.
    """
    if getattr(sys, "frozen", False):
        return NullTracer()
    if os.getenv("HA_TRACING") != "langfuse":
        return NullTracer()
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    host = os.getenv("LANGFUSE_HOST")
    if not public_key or not secret_key or not host:
        LOG.warning("Langfuse tracing is enabled but its credentials or host are missing; tracing is disabled.")
        return NullTracer()
    from hidden_agenda.telemetry.langfuse_tracer import LangfuseTracer

    return LangfuseTracer(tuning=tuning, public_key=public_key, secret_key=secret_key, host=host)


create_tracer = build_tracer
