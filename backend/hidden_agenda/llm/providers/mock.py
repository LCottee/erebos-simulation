"""A fake model provider that returns scripted answers, for CI and tests (docs/09 §6)."""

import asyncio
from collections.abc import Callable

from hidden_agenda.llm.models import LlmRequest, ProviderReply
from hidden_agenda.llm.providers.base import ProviderError, TokenSink, estimate_tokens

Responder = Callable[[LlmRequest], str]


class MockProvider:
    """Answers from a queue of scripted replies per output schema, then from a responder function per schema.

    A queued reply of "ERROR" raises ProviderError. "SLEEP:<seconds>" waits that long and then
    answers with the next queued reply, which tests use to trigger timeouts. Every request is kept
    in `calls` for assertions.
    """

    def __init__(
        self,
        replies: dict[str, list[str]] | None = None,
        responders: dict[str, Responder] | None = None,
        chunk: int = 8,
    ) -> None:
        """Creates a mock provider.

        Args:
            replies: Per output schema name (for example "StrategicDecision"), answers to return in order.
            responders: Per output schema name, a function that builds the answer once the queue is empty.
            chunk: Characters per chunk when streaming.
        """
        self.replies = {schema: list(queue) for schema, queue in (replies or {}).items()}
        self.responders = responders or {}
        self.chunk = chunk
        self.calls: list[LlmRequest] = []

    async def complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Returns the next scripted answer for the request's schema, streaming it in chunks if asked."""
        self.calls.append(request)
        text = await self.next_text(request)
        if on_token is not None:
            for start in range(0, len(text), self.chunk):
                on_token(text[start : start + self.chunk])
                await asyncio.sleep(0)
        tokens_in = sum(estimate_tokens(message.content) for message in request.messages)
        return ProviderReply(text=text, tokens_in=tokens_in, tokens_out=estimate_tokens(text))

    async def next_text(self, request: LlmRequest) -> str:
        """Pops the next queued answer, applying the "ERROR" and "SLEEP:" markers.

        Raises:
            ProviderError: For an "ERROR" entry, or when neither a queued answer nor a responder exists.
        """
        queue = self.replies.get(request.schema_name, [])
        delay = 0.0
        while queue and queue[0].startswith("SLEEP:"):
            delay += float(queue.pop(0).split(":", 1)[1])
        if queue:
            text = queue.pop(0)
            await asyncio.sleep(delay)
            if text == "ERROR":
                raise ProviderError("mock provider error")
            return text
        responder = self.responders.get(request.schema_name)
        if responder is None:
            raise ProviderError(f"mock has no answer for {request.schema_name}")
        return responder(request)
        
