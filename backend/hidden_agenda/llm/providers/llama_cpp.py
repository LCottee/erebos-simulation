"""Runs the bundled llama-server (from llama.cpp) as a subprocess and uses it as the local provider (docs/09 §3.1).

llama-server loads one GGUF model file and serves an OpenAI-compatible HTTP API on the loopback
interface. This module starts it, waits until it reports healthy, and restarts it if it dies.
That code only runs on a machine with the binary and a packaged model file (see docs/tasks/).
"""

import asyncio
import os
import secrets
import socket
from collections.abc import Callable
from pathlib import Path

import httpx

from hidden_agenda.content_schemas.models import HardwareTier
from hidden_agenda.llm.models import LlamaServerConfig, LlmRequest, ProviderReply
from hidden_agenda.llm.providers.base import ProviderError, TokenSink
from hidden_agenda.llm.providers.openai_compatible import OpenAICompatibleProvider

LOOPBACK = "127.0.0.1"
HEALTH_POLL_S = 0.5
HTTP_OK = 200
StatusSink = Callable[[str, str | None], None]


def free_port() -> int:
    """Returns a loopback port that the operating system reports free right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((LOOPBACK, 0))
        return int(sock.getsockname()[1])


def server_args(
    binary: Path,
    model: Path,
    port: int,
    tier: HardwareTier,
    api_key: str,
) -> list[str]:
    """Returns the llama-server command line: loopback only, one model, and the tier's context size and slot count."""
    return [
        str(binary),
        "--model", str(model),
        "--host", LOOPBACK,
        "--port", str(port),
        "--ctx-size", str(tier.ctx),
        "--parallel", str(tier.parallel),
        "--cont-batching",
        "--cache-reuse", "256",
        "--api-key", api_key,
    ]  # fmt: skip


def server_environment() -> dict[str, str]:
    """Returns the process environment without application credentials."""
    blocked = ("HA_", "LANGFUSE_")
    return {key: value for key, value in os.environ.items() if not key.startswith(blocked)}


async def server_healthy(client: httpx.AsyncClient, url: str) -> bool:
    """Returns whether the server's health endpoint answers successfully."""
    try:
        return (await client.get(url)).status_code == HTTP_OK
    except httpx.HTTPError:
        return False


class LlamaServer:
    """A handle on the llama-server process: starts it, waits for its /health endpoint, and restarts it with backoff."""

    def __init__(self, config: LlamaServerConfig) -> None:
        """Creates a server handle. Nothing starts until `start` is called.

        Args:
            config: Paths, hardware tier, restart delays and status callback for the server.
        """
        self.binary = config.binary
        self.model = config.model
        self.tier = config.tier
        self.log_path = config.log_path
        self.backoff_s = config.backoff_s
        self.stop_timeout_s = config.stop_timeout_s
        self.on_status = config.on_status
        self.port = 0
        self.process: asyncio.subprocess.Process | None = None
        self.ready_timeout_s = 0.0
        self.generation = 0
        self.lifecycle = asyncio.Lock()
        self.api_key = secrets.token_hex()

    @property
    def base_url(self) -> str:
        """The root URL of the running server's OpenAI-compatible API."""
        return f"http://{LOOPBACK}:{self.port}/v1"

    async def start(self, ready_timeout_s: float) -> None:
        """Starts the process on a free port and waits until /health answers 200.

        Raises:
            ProviderError: If the server does not become ready within `ready_timeout_s` seconds.
        """
        async with self.lifecycle:
            await self.start_unlocked(ready_timeout_s)

    async def start_unlocked(self, ready_timeout_s: float) -> None:
        """Starts one process while the caller holds the lifecycle lock."""
        self.ready_timeout_s = ready_timeout_s
        self.port = free_port()
        self.on_status("loading", None)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("ab") as log:
            self.process = await asyncio.create_subprocess_exec(
                *server_args(
                    self.binary,
                    self.model,
                    self.port,
                    self.tier,
                    self.api_key,
                ),
                stdout=log,
                stderr=log,
                env=server_environment(),
            )
        try:
            await self.wait_ready(ready_timeout_s)
        except ProviderError:
            await self.stop_unlocked()
            raise
        self.generation += 1
        self.on_status("ready", None)

    async def wait_ready(self, timeout_s: float) -> None:
        """Polls /health until it returns 200.

        Raises:
            ProviderError: If the process exits first or `timeout_s` seconds pass.
        """
        url = f"http://{LOOPBACK}:{self.port}/health"
        async with httpx.AsyncClient(timeout=HEALTH_POLL_S * 4) as client:
            loop = asyncio.get_running_loop()
            deadline = loop.time() + timeout_s
            while loop.time() < deadline:
                if self.process is not None and self.process.returncode is not None:
                    raise ProviderError("llama-server exited during start")
                if await server_healthy(client, url):
                    return
                await asyncio.sleep(HEALTH_POLL_S)
        raise ProviderError("llama-server did not become ready")

    async def restart(self, ready_timeout_s: float) -> bool:
        """Stops the server and tries to start it again after each backoff delay in turn.

        Returns:
            True once a restart succeeds, or False (after reporting "error") if every attempt fails.
        """
        async with self.lifecycle:
            return await self.restart_unlocked(ready_timeout_s)

    async def restart_unlocked(self, ready_timeout_s: float) -> bool:
        """Restarts the server while the caller holds the lifecycle lock."""
        await self.stop_unlocked()
        for delay in self.backoff_s:
            await asyncio.sleep(delay)
            try:
                await self.start_unlocked(ready_timeout_s)
            except ProviderError:
                continue
            return True
        self.on_status("error", "llama-server failed to restart")
        return False

    async def restart_if_dead(self, generation: int, ready_timeout_s: float) -> bool:
        """Restarts a dead process once, or reports another call has already restarted it."""
        async with self.lifecycle:
            if self.process is not None and self.process.returncode is None:
                return self.generation != generation
            return await self.restart_unlocked(ready_timeout_s)

    async def stop(self) -> None:
        """Terminates the process if it is running and waits for it to exit."""
        async with self.lifecycle:
            await self.stop_unlocked()

    async def stop_unlocked(self) -> None:
        """Stops the process while the caller holds the lifecycle lock."""
        if self.process is not None and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), self.stop_timeout_s)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()
        self.process = None


class LlamaCppProvider:
    """The local model provider: an OpenAI-compatible client pointed at the managed llama-server."""

    def __init__(self, server: LlamaServer, client: httpx.AsyncClient, model_id: str) -> None:
        """Creates the provider for a server that has already been started."""
        self.server = server
        self.client = client
        self.model_id = model_id

    async def complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Sends the request to the local server, including llama.cpp-only sampling settings."""
        generation = self.server.generation
        try:
            return await self.client_complete(request, on_token)
        except ProviderError:
            if not await self.server.restart_if_dead(generation, self.server.ready_timeout_s):
                raise
            return await self.client_complete(request, on_token)

    async def client_complete(self, request: LlmRequest, on_token: TokenSink | None) -> ProviderReply:
        """Sends one request through the current server's OpenAI-compatible endpoint."""
        openai_client = OpenAICompatibleProvider(
            self.server.base_url,
            self.model_id,
            lambda: self.server.api_key,
            self.client,
            local_slots=self.server.tier.parallel,
        )
        return await openai_client.complete(request, on_token)
