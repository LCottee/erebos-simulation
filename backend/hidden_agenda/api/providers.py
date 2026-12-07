"""Builds the LLM gateway from the settings (docs/09 §3.1, docs/08 §9).

The gateway is the single priority queue that every model call goes through. The local option
runs llama-server on a model file (GGUF) packaged with the game; it can only be tested on a
machine that has the binary and the model weights (docs/tasks/). The remote API key is read
from the settings and sent only as a bearer header to the configured base URL; it is never
logged or stored in a run.
"""

import httpx
from pydantic import BaseModel, ConfigDict

from hidden_agenda.api.settings import Settings
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.manifest import check_models, load_manifest
from hidden_agenda.llm.models import P1_BLOCKING, ChatMessage, LlamaServerConfig, ProbeReply, RequestSpec
from hidden_agenda.llm.providers.llama_cpp import LlamaCppProvider, LlamaServer, StatusSink
from hidden_agenda.llm.providers.openai_compatible import OpenAICompatibleProvider
from hidden_agenda.telemetry.tracer import Tracer

LLAMA_LOG = "llama-server.log"
PROBE = "probe"


class LlmSetup(BaseModel):
    """The result of setting up a provider: the gateway, the local server to start, and the status to report.

    `gateway` is None when NPCs use rules only; `server` is None unless the provider is a local model.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    gateway: Gateway | None
    server: LlamaServer | None
    status: str
    model_id: str | None
    error: str | None


def build_llm(
    settings: Settings,
    content: ContentBundle,
    client: httpx.AsyncClient,
    on_status: StatusSink,
    tracer: Tracer | None = None,
) -> LlmSetup:
    """Sets up the gateway for the configured provider without starting anything.

    `none` gives rule-based NPCs. `remote` needs a base URL and a model name. `local` needs the
    llama-server binary and a packaged model whose checksum matches; its server is returned for
    the caller to start.

    Args:
        on_status: Called with status updates from the local llama-server.
        client: The HTTP client used by the provider.
        content: The loaded content bundle.
        settings: The process settings.
        tracer: Optional tracer passed to the gateway.
    """
    tier = content.llm.hardware[settings.hardware_tier]
    repair_message = content.llm.repair_message
    if settings.provider == "remote" and settings.remote_base_url and settings.remote_model:
        key = settings.remote_key
        remote = OpenAICompatibleProvider(settings.remote_base_url, settings.remote_model, lambda: key, client)
        max_parallel = content.tuning.latency.remote_concurrency
        gateway = Gateway(remote, Cassette(), settings.remote_model, repair_message, max_parallel, tracer=tracer)
        return LlmSetup(
            gateway=gateway,
            server=None,
            status="missing",
            model_id=settings.remote_model,
            error=None,
        )
    if settings.provider != "local" or settings.llama_binary is None or settings.local_model_id is None:
        return LlmSetup(gateway=None, server=None, status="missing", model_id=None, error=None)
    manifest = load_manifest(settings.models_dir)
    checks = {c.entry.model_id: c for c in check_models(settings.models_dir, manifest)}
    check = checks.get(settings.local_model_id)
    if check is None or not check.matches:
        return LlmSetup(
            gateway=None,
            server=None,
            status="error",
            model_id=settings.local_model_id,
            error="Weights failed the checksum",
        )
    log_path = (settings.data_dir or settings.models_dir) / LLAMA_LOG
    server = LlamaServer(
        LlamaServerConfig(
            binary=settings.llama_binary,
            model=settings.models_dir / check.entry.filename,
            tier=tier,
            log_path=log_path,
            backoff_s=content.tuning.latency.llama_restart_backoff_s,
            stop_timeout_s=content.tuning.latency.llama_stop_timeout_s,
            on_status=on_status,
        )
    )
    provider = LlamaCppProvider(server, client, settings.local_model_id)
    gateway = Gateway(provider, Cassette(), settings.local_model_id, repair_message, tier.parallel, tracer=tracer)
    return LlmSetup(
        gateway=gateway,
        server=server,
        status="loading",
        model_id=settings.local_model_id,
        error=None,
    )


async def probe(gateway: Gateway, content: ContentBundle) -> bool:
    """Sends one tiny test call that asks for JSON matching a schema.

    Returns:
        True if the endpoint answered `{"ok": true}` in time.
    """
    template = content.prompts[PROBE]
    messages = [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content=template.task.strip()),
    ]
    request = build_request(
        RequestSpec(
            profile=PROBE,
            sampling=content.llm.profiles[PROBE],
            priority=P1_BLOCKING,
            actor=None,
            t=0,
        ),
        messages,
        ProbeReply,
    )
    result = await gateway.call(request, ProbeReply, timeout_s=content.tuning.latency.p0_timeout_s)
    return result.value is not None and result.value.ok
