"""Measures llama-server latency with and without per-actor slot pinning."""

import argparse
import asyncio
import json
import os
import statistics
from pathlib import Path
from time import monotonic

import httpx

from hidden_agenda.agents.models import StrategicDecision
from hidden_agenda.content_schemas.models import HardwareTier, SamplingProfile
from hidden_agenda.llm.gateway import build_request
from hidden_agenda.llm.models import P1_BLOCKING, ChatMessage, LlamaServerConfig, RequestSpec
from hidden_agenda.llm.providers.llama_cpp import LlamaCppProvider, LlamaServer


def percentile(values: list[float], point: float) -> float:
    """Returns the nearest-rank percentile of a latency sample."""
    ordered = sorted(values)
    return ordered[max(0, int(len(ordered) * point + 0.999999) - 1)]


async def timed_calls(server: LlamaServer, model_id: str, count: int, pinned: bool) -> list[float]:
    """Makes repeated strategist calls and returns wall latency in milliseconds."""
    provider_server = server
    if not pinned:
        provider_server = LlamaServer(
            LlamaServerConfig(
                binary=server.binary,
                model=server.model,
                tier=HardwareTier(ctx=server.tier.ctx, parallel=1),
                log_path=server.log_path,
                backoff_s=server.backoff_s,
                stop_timeout_s=server.stop_timeout_s,
                on_status=server.on_status,
            )
        )
        provider_server.port = server.port
    request = build_request(
        RequestSpec(
            profile="strategist",
            sampling=SamplingProfile(
                temperature=0.2,
                top_p=0.95,
                repeat_penalty=1.1,
                max_tokens=100,
            ),
            priority=P1_BLOCKING,
            actor="actor:benchmark",
            t=360,
        ),
        [
            ChatMessage(
                role="system",
                content="You play one Antarctic station scientist.",
            ),
            ChatMessage(
                role="user",
                content=(
                    "[PERSONA]\nTomas Okafor. Brilliant and impatient.\n\n"
                    "[STATE]\nTime 06:00. Nothing new.\n\n[OPTIONS]\nA. Wait\n\n"
                    "Choose A and state a short intention as JSON."
                ),
            ),
        ],
        StrategicDecision,
    )
    latencies: list[float] = []
    async with httpx.AsyncClient(timeout=120) as client:
        provider = LlamaCppProvider(provider_server, client, model_id)
        for _ in range(count):
            started = monotonic()
            reply = await provider.complete(request, None)
            StrategicDecision.model_validate_json(reply.text)
            latencies.append((monotonic() - started) * 1000)
    return latencies


async def benchmark(count: int) -> dict[str, dict[str, float]]:
    """Starts llama-server and compares repeated pinned and unpinned call latency."""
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
    server = LlamaServer(
        LlamaServerConfig(
            binary=binary,
            model=model,
            tier=HardwareTier(ctx=8192, parallel=2),
            log_path=Path("eval/prompt-cache-llama.log"),
            backoff_s=[0, 1],
            stop_timeout_s=2.0,
            on_status=lambda _status, _detail: None,
        )
    )
    await server.start(120)
    try:
        pinned = await timed_calls(server, "qwen2.5-cache", count, True)
        unpinned = await timed_calls(server, "qwen2.5-cache", count, False)
    finally:
        await server.stop()
    return {
        name: {
            "p50_ms": statistics.median(values),
            "p95_ms": percentile(values, 0.95),
            "mean_ms": statistics.mean(values),
        }
        for name, values in {"pinned": pinned, "unpinned": unpinned}.items()
    }


def main() -> None:
    """Runs the benchmark and writes the results as JSON and a short Markdown note."""
    parser = argparse.ArgumentParser(description="Measure local prompt-cache slot pinning")
    parser.add_argument("--count", type=int, default=50)
    args = parser.parse_args()
    report = asyncio.run(benchmark(args.count))
    output = Path("eval")
    output.mkdir(parents=True, exist_ok=True)
    (output / "prompt_cache.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    pinned = report["pinned"]
    unpinned = report["unpinned"]
    (output / "prompt_cache.md").write_text(
        "# Prompt cache measurement\n\n"
        f"- Calls per mode: {args.count}\n"
        f"- Pinned: p50 {pinned['p50_ms']:.0f} ms, p95 {pinned['p95_ms']:.0f} ms\n"
        f"- Unpinned: p50 {unpinned['p50_ms']:.0f} ms, p95 {unpinned['p95_ms']:.0f} ms\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
