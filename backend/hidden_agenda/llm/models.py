"""Data types for the LLM gateway: requests, replies, call records, budget state and model files (docs/09 §3).

The `P*` constants are request priorities; a lower number is more urgent. P0 is a player
conversation line, P1 is NPC thinking the game is waiting on right now, P2 is speculative NPC
thinking started early in case it is needed, and P3 is background work (memory summaries,
debrief prose) that runs only when nothing else is queued.

A "profile" is a named LLM role (such as "strategist" or "talker") with its own prompt file and
sampling settings.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from hidden_agenda.content_schemas.models import HardwareTier, SamplingProfile

P0_CONVERSATION = 0
P1_BLOCKING = 1
P2_SPECULATIVE = 2
P3_BACKGROUND = 3

BudgetKind = Literal["strategic", "exchanges", "reflection", "free"]
FallbackReason = Literal["timeout", "schema", "provider_error", "budget", "advance_cap"]


class ChatMessage(BaseModel):
    """One chat message in the OpenAI format: who is speaking and what they said."""

    role: Literal["system", "user", "assistant"]
    content: str


class LlmRequest(BaseModel):
    """One LLM call to make: the messages, the JSON Schema the answer must follow, and how urgent it is.

    `t` is the game time in minutes since 00:00 on day 1. `budget_kind` says which per-bucket cap
    the call counts against. A `speculative` call was started before the game knew it needed it.
    """

    profile: str
    priority: int
    actor: str | None
    t: int
    messages: list[ChatMessage]
    schema_name: str
    output_schema: str
    sampling: SamplingProfile
    budget_kind: BudgetKind = "free"
    speculative: bool = False


class RequestSpec(BaseModel):
    """Routing and sampling inputs used to build one LLM request."""

    profile: str
    sampling: SamplingProfile
    priority: int
    actor: str | None
    t: int
    budget_kind: BudgetKind = "free"


class CallState[T: BaseModel](BaseModel):
    """Internal state shared by one gateway call's attempts and records."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    request_hash: str
    occurrence: int
    started: float
    first_token_ms: int | None = None
    output: type[T]
    check: Callable[[T], str | None] | None
    on_token: Callable[[str], None] | None
    run_id: str | None = None
    trace: object | None = None
    root_span: object | None = None
    queue_wait_ms: int | None = None
    raw_text: str | None = None
    tokens_in: int = 0


class LlamaServerConfig(BaseModel):
    """Files and callbacks required to run one local llama-server."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    binary: Path
    model: Path
    tier: HardwareTier
    log_path: Path
    backoff_s: list[int]
    stop_timeout_s: float
    on_status: Callable[[str, str | None], None]


class ProviderReply(BaseModel):
    """The raw answer text a provider returned for one request, with input and output token counts."""

    text: str
    tokens_in: int
    tokens_out: int


class CallRecord(BaseModel):
    """One recorded LLM call in the cassette (the `llm_calls` table), used to replay a run (docs/09 §3.5).

    `occurrence` numbers repeats of the same request hash. `committed` is false for a speculative
    answer that was never used, and `repair` is true for an invalid first answer that triggered a
    repair retry. `response` is None when the call fell back without a usable answer.
    """

    request_hash: str
    occurrence: int
    profile: str
    priority: int
    actor: str | None
    t: int
    schema_name: str
    messages: list[ChatMessage]
    response: str | None
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    first_token_ms: int | None = None
    fallback: FallbackReason | None = None
    committed: bool = True
    repair: bool = False


class ProbeReply(BaseModel):
    """The one-field answer of a provider probe."""

    ok: bool


class CallResult[T: BaseModel](BaseModel):
    """The result of one gateway call: the parsed answer, or None with the reason it fell back."""

    value: T | None
    fallback: FallbackReason | None
    tokens_out: int


class BudgetState(BaseModel):
    """LLM calls and output tokens spent in the current 15-minute bucket of game time (docs/09 §3.6).

    Saved in run snapshots so a replay applies the same limits.
    """

    bucket_start: int
    strategic: int = 0
    exchanges: int = 0
    reflection: int = 0
    out_tokens: int = 0


class ModelEntry(BaseModel):
    """One model file (GGUF format, for llama.cpp) shipped with the game and listed in models/manifest.json (D-26)."""

    model_id: str
    label: str
    filename: str
    size_bytes: int
    sha256: str
    min_vram_gb: int
    licence: str


class ModelManifest(BaseModel):
    """The contents of models/manifest.json: the list of model files the game is allowed to load."""

    models: list[ModelEntry]


class ModelCheck(BaseModel):
    """The boot-time check of one packaged model file: whether it is present and matches its size and checksum."""

    entry: ModelEntry
    present: bool
    matches: bool


class ProviderConfig(BaseModel):
    """Which model provider a run uses: the local server, a remote API the player pays for, or the test mock.

    The API key is deliberately not part of it; the key stays in the operating system's credential store.
    """

    kind: Literal["local", "remote", "mock"]
    model_id: str
    base_url: str | None = None
    remote_model: str | None = None
