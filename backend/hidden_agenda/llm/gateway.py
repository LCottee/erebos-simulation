"""The LLM gateway: the single place every LLM call goes through (docs/09 §3).

It queues calls by priority, checks each answer against its JSON schema, retries once with the
validation error when the answer is invalid ("repair retry"), turns failures into a fallback
reason instead of raising, and records every call on the cassette so runs can be replayed.

Priorities, lowest number most urgent: P0 is the player's live conversation, P1 is NPC thinking
the game is currently waiting on, P2 is speculative thinking started early, and P3 is background
work such as memory summaries and debrief prose. One slot serves only P0, so a player's line
never waits behind background work; the other slots serve P1, then P2, then P3.
"""

import asyncio
import heapq
import json
import time
from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from hidden_agenda.llm.cassette import Cassette, request_hash
from hidden_agenda.llm.models import (
    P0_CONVERSATION,
    CallRecord,
    CallResult,
    CallState,
    ChatMessage,
    FallbackReason,
    LlmRequest,
    ProviderReply,
    RequestSpec,
)
from hidden_agenda.llm.providers.base import Provider, ProviderError, TokenSink

MAX_ERRORS_SHOWN = 3
MS_PER_SECOND = 1000


class SlotPool:
    """A fixed number of concurrent call slots; waiting calls are served lowest priority number first.

    Calls with equal priority are served in arrival order.
    """

    def __init__(self, size: int) -> None:
        """Creates a pool with `size` free slots."""
        self.free = size
        self.waiters: list[tuple[int, int, asyncio.Future[None]]] = []
        self.counter = 0

    async def acquire(self, priority: int) -> None:
        """Waits until a slot is free and takes it. Cancelling the wait gives up the place in the queue."""
        if self.free > 0 and not self.waiters:
            self.free -= 1
            return
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.counter += 1
        heapq.heappush(self.waiters, (priority, self.counter, future))
        try:
            await future
        except asyncio.CancelledError:
            if future.done() and not future.cancelled():
                self.release()
            raise

    def release(self) -> None:
        """Hands the slot to the most urgent waiter that is still waiting, or returns it to the pool."""
        while self.waiters:
            _, _, future = heapq.heappop(self.waiters)
            if not future.done():
                future.set_result(None)
                return
        self.free += 1

    def queued(self) -> list[int]:
        """Returns the priorities of the calls still waiting, most urgent first."""
        return sorted(priority for priority, _, future in self.waiters if not future.done())


def schema_json(model: type[BaseModel]) -> str:
    """Returns a Pydantic model's JSON Schema as canonical text (sorted keys, no spaces)."""
    return json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))


def build_request(spec: RequestSpec, messages: list[ChatMessage], output: type[BaseModel]) -> LlmRequest:
    """Builds a request whose required output format is the JSON Schema of `output`.

    Args:
        spec: The call's profile, sampling, priority, actor, time and budget bucket.
        messages: The chat messages.
        output: The Pydantic model the answer must match.
    """
    return LlmRequest(
        profile=spec.profile,
        priority=spec.priority,
        actor=spec.actor,
        t=spec.t,
        messages=messages,
        schema_name=output.__name__,
        output_schema=schema_json(output),
        sampling=spec.sampling,
        budget_kind=spec.budget_kind,
    )


def parse_output[T: BaseModel](
    text: str, output: type[T], check: Callable[[T], str | None] | None
) -> tuple[T | None, str | None]:
    """Parses an answer into `output` and runs the optional semantic check on it.

    Returns:
        `(value, None)` when the answer is usable, or `(None, error message)` when it is not.
    """
    try:
        value = output.model_validate_json(text)
    except ValidationError as err:
        shown = err.errors()[:MAX_ERRORS_SHOWN]
        return None, "; ".join(f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in shown)
    problem = check(value) if check is not None else None
    return (None, problem) if problem else (value, None)


class Gateway:
    """Runs and records LLM calls for one run, using one provider."""

    def __init__(
        self,
        provider: Provider | None,
        cassette: Cassette,
        model_id: str,
        repair_message: str,
        parallel: int,
    ) -> None:
        """Creates a gateway.

        Args:
            provider: The live model provider, or None when only replaying a cassette.
            cassette: Records every call, or serves recorded answers in replay mode.
            model_id: Identifies the model; it is part of every request hash.
            repair_message: The prompt for the repair retry; `{error}` is replaced by the validation error.
            parallel: Total number of concurrent slots; one of them is reserved for P0 conversation calls.
        """
        self.provider = provider
        self.cassette = cassette
        self.model_id = model_id
        self.repair_message = repair_message
        self.conversation_slot = SlotPool(1)
        self.shared_slots = SlotPool(max(1, parallel - 1))

    async def call[T: BaseModel](
        self,
        request: LlmRequest,
        output: type[T],
        check: Callable[[T], str | None] | None = None,
        timeout_s: float | None = None,
        on_token: TokenSink | None = None,
    ) -> CallResult[T]:
        """Runs one call and always returns a result: either a parsed value or the reason it fell back.

        Args:
            request: The request; its `schema_name` must be `output.__name__`.
            output: The Pydantic model the answer must match.
            check: A semantic check returning an error message, or None if the value is usable.
            timeout_s: Wall-clock limit in seconds; when it passes, the call falls back with "timeout".
            on_token: Receives the raw text as it streams in (used for the player's conversation).

        Raises:
            CassetteMiss: In replay mode, if the request was never recorded.
        """
        key = request_hash(request, self.model_id)
        if self.cassette.replay:
            return self.replayed(self.cassette.lookup(key), output, check)
        state: CallState[T] = CallState[T](
            request_hash=key,
            occurrence=self.cassette.occurrence(key),
            started=time.monotonic(),
            output=output,
            check=check,
            on_token=on_token,
        )
        try:
            return await asyncio.wait_for(self.attempts(request, state), timeout_s)
        except TimeoutError:
            self.record(request, state, None, "timeout")
            return CallResult[T](value=None, fallback="timeout", tokens_out=0)

    def replayed[T: BaseModel](
        self, record: CallRecord, output: type[T], check: Callable[[T], str | None] | None
    ) -> CallResult[T]:
        """Rebuilds a call's result from its recorded answer, including recorded fallbacks."""
        if record.response is None:
            return CallResult[T](value=None, fallback=record.fallback, tokens_out=0)
        value, _ = parse_output(record.response, output, check)
        fallback: FallbackReason | None = None if value is not None else "schema"
        return CallResult[T](value=value, fallback=fallback, tokens_out=record.tokens_out)

    async def attempts[T: BaseModel](self, request: LlmRequest, state: CallState[T]) -> CallResult[T]:
        """Makes the first attempt and, if its answer is invalid, one repair retry.

        The repair retry resends the conversation with the invalid answer and the validation error
        appended, asking the model to fix it. Only the first attempt streams to `on_token`.
        """
        try:
            reply = await self.complete(request, self.token_sink(request, state))
            value, error = parse_output(reply.text, state.output, state.check)
            if error is not None:
                self.record(request, state, reply, None, repair=True)
                repaired = request.model_copy(
                    update={
                        "messages": [
                            *request.messages,
                            ChatMessage(role="assistant", content=reply.text),
                            ChatMessage(role="user", content=self.repair_message.format(error=error)),
                        ]
                    }
                )
                reply = await self.complete(repaired, None)
                value, error = parse_output(reply.text, state.output, state.check)
        except ProviderError:
            self.record(request, state, None, "provider_error")
            return CallResult[T](value=None, fallback="provider_error", tokens_out=0)
        fallback: FallbackReason | None = "schema" if error is not None else None
        self.record(request, state, reply, fallback)
        return CallResult[T](value=value, fallback=fallback, tokens_out=reply.tokens_out)

    def token_sink[T: BaseModel](self, request: LlmRequest, state: CallState[T]) -> TokenSink | None:
        """Wraps a P0 token callback and records the first-token delay."""
        if request.priority != P0_CONVERSATION:
            return state.on_token

        def observe(token: str) -> None:
            if state.first_token_ms is None:
                state.first_token_ms = int((time.monotonic() - state.started) * MS_PER_SECOND)
            if state.on_token is not None:
                state.on_token(token)

        return observe

    async def complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Sends one request to the provider once a slot is free (the P0 slot for conversation, else a shared one).

        Raises:
            ProviderError: If there is no live provider, or it failed.
        """
        if self.provider is None:
            raise ProviderError("no live provider")
        pool = self.conversation_slot if request.priority == P0_CONVERSATION else self.shared_slots
        await pool.acquire(request.priority)
        try:
            return await self.provider.complete(request, on_token)
        finally:
            pool.release()

    def record[T: BaseModel](
        self,
        request: LlmRequest,
        state: CallState[T],
        reply: ProviderReply | None,
        fallback: FallbackReason | None,
        repair: bool = False,
    ) -> None:
        """Appends one call record to the cassette.

        A timeout or provider failure is stored without the response text, so replay repeats the
        fallback. A schema failure keeps the invalid text for debugging.

        Args:
            request: The request that was sent.
            state: Hash, occurrence and parsing state for this call.
            reply: The provider's reply, or None if there was none.
            fallback: Why the call fell back, or None if it succeeded.
            repair: True for the invalid first answer that triggered a repair retry.
        """
        stored = None if fallback is not None and fallback != "schema" else reply
        self.cassette.append(
            CallRecord(
                request_hash=state.request_hash,
                occurrence=state.occurrence,
                profile=request.profile,
                priority=request.priority,
                actor=request.actor,
                t=request.t,
                schema_name=request.schema_name,
                messages=request.messages,
                response=stored.text if stored is not None else None,
                tokens_in=reply.tokens_in if reply is not None else 0,
                tokens_out=reply.tokens_out if reply is not None else 0,
                latency_ms=int((time.monotonic() - state.started) * MS_PER_SECOND),
                first_token_ms=state.first_token_ms,
                fallback=fallback,
                repair=repair,
                committed=not request.speculative,
            )
        )
