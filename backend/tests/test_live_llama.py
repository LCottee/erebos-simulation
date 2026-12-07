"""Opt-in checks against a real local llama-server and GGUF model."""

import asyncio
import os
from pathlib import Path

import httpx
import pytest

from hidden_agenda.agents.models import ConversationTurn
from hidden_agenda.content_schemas.models import HardwareTier, SamplingProfile
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P0_CONVERSATION, ChatMessage, LlamaServerConfig, RequestSpec
from hidden_agenda.llm.providers.llama_cpp import LlamaCppProvider, LlamaServer

pytestmark = pytest.mark.skipif(
    os.environ.get("HA_LIVE_LLAMA") != "1",
    reason="set HA_LIVE_LLAMA=1 to test the packaged local model",
)


def test_real_llama_conversation_and_restart() -> None:
    """Starts llama-server, streams a ConversationTurn, then recovers after a process death."""
    binary = Path(
        os.environ.get(
            "HA_LIVE_LLAMA_BINARY",
            r"C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Packages"
            r"\ggml.llamacpp_Microsoft.Winget.Source_8wekyb3d8bbwe\llama-server.exe",
        )
    )
    model = Path(
        os.environ.get(
            "HA_LIVE_MODEL",
            r"C:\Users\Administrator\Desktop\Erebos-Simulation\models"
            r"\qwen2.5-1.5b-instruct-q4_k_m.gguf",
        )
    )
    tier = HardwareTier(ctx=8192, parallel=2)

    async def scenario() -> None:
        statuses: list[str] = []
        server = LlamaServer(
            LlamaServerConfig(
                binary=binary,
                model=model,
                tier=tier,
                log_path=Path("live-llama.log"),
                backoff_s=[0, 1],
                stop_timeout_s=2.0,
                on_status=lambda status, _: statuses.append(status),
            )
        )
        async with httpx.AsyncClient(timeout=60) as client:
            try:
                await server.start(120)
                provider = LlamaCppProvider(server, client, "qwen2.5-1.5b-instruct")
                gateway = Gateway(
                    provider,
                    Cassette(),
                    "qwen2.5-1.5b-instruct",
                    "Invalid JSON: {error}. Reply with only the corrected object.",
                    tier.parallel,
                )
                request = build_request(
                    RequestSpec(
                        profile="talker",
                        sampling=SamplingProfile(
                            temperature=0.7,
                            top_p=0.95,
                            repeat_penalty=1.1,
                            max_tokens=600,
                        ),
                        priority=P0_CONVERSATION,
                        actor=None,
                        t=360,
                    ),
                    [
                        ChatMessage(
                            role="system",
                            content=(
                                "You are a station crew member. Reply with only JSON matching "
                                "the supplied schema and no extra keys."
                            ),
                        ),
                        ChatMessage(
                            role="user",
                            content="The player asks where you were at two in the morning.",
                        ),
                    ],
                    ConversationTurn,
                )
                tokens: list[str] = []
                reply = await gateway.call(
                    request,
                    ConversationTurn,
                    timeout_s=60,
                    on_token=tokens.append,
                )
                turn = reply.value
                assert turn is not None
                assert turn.say
                assert tokens
                assert statuses[-1] == "ready"

                assert server.process is not None
                server.process.terminate()
                await server.process.wait()
                retry = await gateway.call(request, ConversationTurn, timeout_s=60)
                assert retry.value is not None and retry.value.say
                assert statuses.count("ready") >= 2
            finally:
                await server.stop()

    asyncio.run(scenario())
