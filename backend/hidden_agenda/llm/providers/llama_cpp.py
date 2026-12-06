"""Runs the bundled llama-server (from llama.cpp) as a subprocess and uses it as the local provider (docs/09 §3.1).

llama-server loads one GGUF model file and serves an OpenAI-compatible HTTP API on the loopback
interface. This module starts it, waits until it reports healthy, and restarts it if it dies.
That code only runs on a machine with the binary and a packaged model file (see docs/tasks/).
"""

import asyncio
import socket
from collections.abc import Callable
from pathlib import Path

import httpx

from hidden_agenda.content_schemas.models import HardwareTier
from hidden_agenda.llm.models import LlmRequest, ProviderReply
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


def server_args(binary: Path, model: Path, port: int, tier: HardwareTier) -> list[str]:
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
    ]  # fmt: skip


class LlamaServer:
    """A handle on the llama-server process: starts it, waits for its /health endpoint, and restarts it with backoff."""

    def __init__(
        self,
        binary: Path,
        model: Path,
        tier: HardwareTier,
        log_path: Path,
        backoff_s: list[int],
        on_status: StatusSink,
    ) -> None:
        """Creates a server handle. Nothing starts until `start` is called.

        Args:
            binary: The llama-server executable shipped beside the backend.
            model: A packaged GGUF model file already checked against the manifest.
            tier: The player's hardware tier, which sets context size and number of parallel slots.
            log_path: File the server's stdout and stderr are appended to.
            backoff_s: Seconds to wait before each restart attempt; gives up after the last one.
            on_status: Called with ("loading" | "ready" | "error", optional detail message).
        """
        self.binary = binary
        self.model = model
        self.tier = tier
        self.log_path = log_path
        self.backoff_s = backoff_s
        self.on_status = on_status
        self.port = 0
        self.process: asyncio.subprocess.Process | None = None
        self.ready_timeout_s = 0.0

    @property
    def base_url(self) -> str:
        """The root URL of the running server's OpenAI-compatible API."""
        return f"http://{LOOPBACK}:{self.port}/v1"

    async def start(self, ready_timeout_s: float) -> None:
        """Starts the process on a free port and waits until /health answers 200.

        Raises:
            ProviderError: If the server does not become ready within `ready_timeout_s` seconds.
        """
        self.ready_timeout_s = ready_timeout_s
        self.port = free_port()
        self.on_status("loading", None)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("ab") as log:
            self.process = await asyncio.create_subprocess_exec(
                *server_args(self.binary, self.model, self.port, self.tier),
                stdout=log,
                stderr=log,
            )
        await self.wait_ready(ready_timeout_s)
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
                try:
                    if (await client.get(url)).status_code == HTTP_OK:
                        return
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(HEALTH_POLL_S)
        raise ProviderError("llama-server did not become ready")

    async def restart(self, ready_timeout_s: float) -> bool:
        """Stops the server and tries to start it again after each backoff delay in turn.

        Returns:
            True once a restart succeeds, or False (after reporting "error") if every attempt fails.
        """
        await self.stop()
        for delay in self.backoff_s:
            await asyncio.sleep(delay)
            try:
                await self.start(ready_timeout_s)
            except ProviderError:
                continue
            return True
        self.on_status("error", "llama-server failed to restart")
        return False

    async def stop(self) -> None:
        """Terminates the process if it is running and waits for it to exit."""
        if self.process is not None and self.process.returncode is None:
            self.process.terminate()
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
        try:
            return await self.client_complete(request, on_token)
        except ProviderError:
            if not await self.server.restart(self.server.ready_timeout_s):
                raise
            return await self.client_complete(request, on_token)

    async def client_complete(
        self, request: LlmRequest, on_token: TokenSink | None
    ) -> ProviderReply:
        """Sends one request through the current server's OpenAI-compatible endpoint."""
        openai_client = OpenAICompatibleProvider(
            self.server.base_url,
            self.model_id,
            lambda: None,
            self.client,
            local_sampling=True,
            local_slots=self.server.tier.parallel,
        )
        return await openai_client.complete(request, on_token)
