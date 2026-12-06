"""A provider for any OpenAI-compatible chat API: the player's paid endpoint, or the local llama-server (docs/09 §3.1).

Each request asks for structured output (`response_format: json_schema`) so the answer must
match the request's JSON Schema. Streaming uses server-sent events, where each line starting
with "data:" carries one JSON chunk of the answer.
"""

import hashlib
import json
from collections.abc import Callable

import httpx

from hidden_agenda.llm.models import LlmRequest, ProviderReply
from hidden_agenda.llm.providers.base import ProviderError, TokenSink, estimate_tokens

KeySource = Callable[[], str | None]
SSE_PREFIX = "data:"
SSE_DONE = "[DONE]"


class OpenAICompatibleProvider:
    """Sends chat requests to `{base_url}/chat/completions`, requiring JSON that matches the request's schema.

    The API key is fetched from `key_source` at call time and sent only to `base_url`; it is never
    stored on a request or a call record.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        key_source: KeySource,
        client: httpx.AsyncClient,
        local_sampling: bool = False,
        local_slots: int = 0,
    ) -> None:
        """Creates a provider.

        Args:
            base_url: The API root, for example `http://127.0.0.1:8081/v1`.
            model: The model name sent in each request body.
            key_source: Returns the API key, or None when no key is needed (llama-server).
            client: The shared HTTP client; timeouts are enforced by the gateway, not here.
            local_sampling: Also send sampling fields only llama.cpp understands, such as `repeat_penalty`.
        """
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.key_source = key_source
        self.client = client
        self.local_sampling = local_sampling
        self.local_slots = local_slots

    def body(self, request: LlmRequest, stream: bool) -> dict[str, object]:
        """Builds the JSON request body: model, messages, sampling settings and the required output schema."""
        sampling = request.sampling
        body: dict[str, object] = {
            "model": self.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": sampling.temperature,
            "top_p": sampling.top_p,
            "max_tokens": sampling.max_tokens,
            "stream": stream,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "schema": json.loads(request.output_schema),
                    "strict": True,
                },
            },
        }
        if self.local_sampling:
            body["repeat_penalty"] = sampling.repeat_penalty
            body["cache_prompt"] = True
            if request.actor and self.local_slots > 1 and request.priority != 0:
                actor_hash = hashlib.sha256(request.actor.encode()).digest()
                body["id_slot"] = 1 + int.from_bytes(actor_hash[:2]) % (self.local_slots - 1)
        if stream:
            body["stream_options"] = {"include_usage": True}
        return body

    def headers(self) -> dict[str, str]:
        """Returns the HTTP headers, with a bearer token if there is an API key."""
        key = self.key_source()
        return {"Authorization": f"Bearer {key}"} if key else {}

    async def complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Sends one request, streaming the answer to `on_token` when it is given.

        Raises:
            ProviderError: On a transport error, a non-200 status or an unreadable reply.
        """
        url = f"{self.base_url}/chat/completions"
        try:
            if on_token is None:
                response = await self.client.post(
                    url, json=self.body(request, False), headers=self.headers()
                )
                return parse_reply(response)
            return await self.stream(url, request, on_token)
        except httpx.HTTPError as err:
            raise ProviderError(f"provider transport error: {type(err).__name__}") from err

    async def stream(self, url: str, request: LlmRequest, on_token: TokenSink) -> ProviderReply:
        """Reads a streamed answer, passing each new piece of text to `on_token` and returning the whole reply."""
        parts: list[str] = []
        usage: dict[str, int] = {}
        body = self.body(request, True)
        async with self.client.stream("POST", url, json=body, headers=self.headers()) as response:
            if response.status_code != httpx.codes.OK:
                raise ProviderError(f"provider returned {response.status_code}")
            async for line in response.aiter_lines():
                chunk = sse_chunk(line)
                if chunk is None:
                    continue
                delta = chunk_text(chunk)
                if delta:
                    parts.append(delta)
                    on_token(delta)
                usage = chunk_usage(chunk) or usage
        text = "".join(parts)
        return ProviderReply(
            text=text,
            tokens_in=usage.get("prompt_tokens", 0),
            tokens_out=usage.get("completion_tokens", estimate_tokens(text)),
        )


def parse_reply(response: httpx.Response) -> ProviderReply:
    """Reads the answer text and token usage from a non-streamed chat completion response.

    Raises:
        ProviderError: On a non-200 status or an unexpected body.
    """
    if response.status_code != httpx.codes.OK:
        raise ProviderError(f"provider returned {response.status_code}")
    try:
        data = response.json()
        text = str(data["choices"][0]["message"]["content"])
        usage = data.get("usage") or {}
    except (ValueError, KeyError, IndexError, TypeError) as err:
        raise ProviderError("provider reply was not a chat completion") from err
    return ProviderReply(
        text=text,
        tokens_in=int(usage.get("prompt_tokens", 0)),
        tokens_out=int(usage.get("completion_tokens", estimate_tokens(text))),
    )


def sse_chunk(line: str) -> dict[str, object] | None:
    """Parses one server-sent-events line into its JSON object.

    Returns None for blank lines, comments, non-object payloads and the final "[DONE]" line.

    Raises:
        ProviderError: If a "data:" line holds invalid JSON.
    """
    if not line.startswith(SSE_PREFIX):
        return None
    payload = line[len(SSE_PREFIX) :].strip()
    if not payload or payload == SSE_DONE:
        return None
    try:
        parsed = json.loads(payload)
    except ValueError as err:
        raise ProviderError("provider stream sent invalid JSON") from err
    return parsed if isinstance(parsed, dict) else None


def chunk_text(chunk: dict[str, object]) -> str:
    """Returns the new answer text carried by one stream chunk, or "" if it carries none."""
    choices = chunk.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
    content = delta.get("content") if isinstance(delta, dict) else None
    return content if isinstance(content, str) else ""


def chunk_usage(chunk: dict[str, object]) -> dict[str, int]:
    """Returns the token usage counts in a stream chunk (sent with the last chunk), or {} if there are none."""
    usage = chunk.get("usage")
    if not isinstance(usage, dict):
        return {}
    return {name: int(count) for name, count in usage.items() if isinstance(count, int)}
