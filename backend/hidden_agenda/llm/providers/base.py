"""The interface every model provider implements, so the gateway can call any of them the same way (docs/09 §3)."""

from collections.abc import Callable
from typing import Protocol

from hidden_agenda.llm.models import LlmRequest, ProviderReply

TokenSink = Callable[[str], None]


class ProviderError(Exception):
    """Raised when a provider fails: connection refused, an HTTP error status, or a malformed reply."""


class Provider(Protocol):
    """A model backend that answers one chat request with JSON matching the request's schema."""

    async def complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Returns the model's answer. If `on_token` is given, streams and calls it with each raw text chunk."""
        ...


def estimate_tokens(text: str) -> int:
    """Returns a rough token count (about 4 characters per token) for providers that do not report usage."""
    return max(1, len(text) // 4)
        
