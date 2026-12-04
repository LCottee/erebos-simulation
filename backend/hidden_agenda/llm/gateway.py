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

from hidden_agenda.content_schemas.models import SamplingProfile
from hidden_agenda.llm.cassette import Cassette, request_hash
from hidden_agenda.llm.models import (
    P0_CONVERSATION,
    BudgetKind,
    CallRecord,
    CallResult,
    ChatMessage,
    FallbackReason,
    LlmRequest,
    ProviderReply,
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


def build_request(
    profile: str,
    sampling: SamplingProfile,
    priority: int,
    actor: str | None,
    t: int,
    messages: list[ChatMessage],
    output: type[BaseModel],
    budget_kind: BudgetKind = "free",
) -> LlmRequest:
    """Builds a request whose required output format is the JSON Schema of `output`.

    Args:
        profile: The LLM role making the call, for example "strategist" or "talker".
        sampling: Temperature and token limits for that profile.
        priority: One of the `P0_CONVERSATION` to `P3_BACKGROUND` constants.
        actor: Actor id the call is for (for example `char:okafor`), or None for calls about no one NPC.
        t: Game time in minutes since 00:00 on day 1.
        messages: The chat messages.
        output: The Pydantic model the answer must match.
        budget_kind: Which per-bucket cap the call counts against; "free" counts against none.
    """
    return LlmRequest(
        profile=profile,
        priority=priority,
        actor=actor,
        t=t,
        messages=messages,
        schema_name=output.__name__,
        output_schema=schema_json(output),
        sampling=sampling,
        budget_kind=budget_kind,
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
        return None, "; ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in shown
        )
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
        occurrence = self.cassette.occurrence(key)
        started = time.monotonic()
        try:
            return await asyncio.wait_for(
                self.attempts(request, key, occurrence, output, check, on_token), timeout_s
            )
        except TimeoutError:
            self.record(request, key, occurrence, None, "timeout", started)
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

    async def attempts[T: BaseModel](
        self,
        request: LlmRequest,
        key: str,
        occurrence: int,
        output: type[T],
        check: Callable[[T], str | None] | None,
        on_token: TokenSink | None,
    ) -> CallResult[T]:
        """Makes the first attempt and, if its answer is invalid, one repair retry.

        The repair retry resends the conversation with the invalid answer and the validation error
        appended, asking the model to fix it. Only the first attempt streams to `on_token`.
        """
        started = time.monotonic()
        try:
            reply = await self.complete(request, on_token)
            value, error = parse_output(reply.text, output, check)
            if error is not None:
                self.record(request, key, occurrence, reply, None, started, repair=True)
                repaired = request.model_copy(
                    update={
                        "messages": [
                            *request.messages,
                            ChatMessage(role="assistant", content=reply.text),
                            ChatMessage(
                                role="user", content=self.repair_message.format(error=error)
                            ),
                        ]
                    }
                )
                reply = await self.complete(repaired, None)
                value, error = parse_output(reply.text, output, check)
        except ProviderError:
            self.record(request, key, occurrence, None, "provider_error", started)
            return CallResult[T](value=None, fallback="provider_error", tokens_out=0)
        fallback: FallbackReason | None = "schema" if error is not None else None
        self.record(request, key, occurrence, reply, fallback, started)
        return CallResult[T](value=value, fallback=fallback, tokens_out=reply.tokens_out)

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

    def record(
        self,
        request: LlmRequest,
        key: str,
        occurrence: int,
        reply: ProviderReply | None,
        fallback: FallbackReason | None,
        started: float,
        repair: bool = False,
    ) -> None:
        """Appends one call record to the cassette.

        A timeout or provider failure is stored without the response text, so replay repeats the
        fallback. A schema failure keeps the invalid text for debugging.

        Args:
            request: The request that was sent.
            key: Its request hash.
            occurrence: How many committed calls with this hash came before it.
            reply: The provider's reply, or None if there was none.
            fallback: Why the call fell back, or None if it succeeded.
            started: `time.monotonic()` when the call started, for the latency figure.
            repair: True for the invalid first answer that triggered a repair retry.
        """
        stored = None if fallback is not None and fallback != "schema" else reply
        self.cassette.append(
            CallRecord(
                request_hash=key,
                occurrence=occurrence,
                profile=request.profile,
                priority=request.priority,
                actor=request.actor,
                t=request.t,
                schema_name=request.schema_name,
                messages=request.messages,
                response=stored.text if stored is not None else None,
                tokens_in=reply.tokens_in if reply is not None else 0,
                tokens_out=reply.tokens_out if reply is not None else 0,
                latency_ms=int((time.monotonic() - started) * MS_PER_SECOND),
                fallback=fallback,
                repair=repair,
                committed=not request.speculative,
            )
        )
