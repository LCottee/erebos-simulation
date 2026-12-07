"""System routes: the packaged model list, choosing the LLM provider, and shutting down (docs/08 §9).

Before a new remote endpoint replaces the active provider, it must answer one tiny test call that
asks for JSON matching a schema. An accepted choice is saved by `api.credentials` and its gateway
is handed to the run manager. A newly chosen local model's server starts in the background and
reports its progress through `/v1/health`.
"""

import asyncio
from urllib.parse import urlparse

from fastapi import APIRouter, Request

from hidden_agenda.api.credentials import (
    ProviderCredentialError,
    public_provider,
    run_provider,
    save_provider,
    with_saved_provider,
)
from hidden_agenda.api.dto.system import ModelInventory, ModelSpec, ProviderPublic, ProviderUpdate
from hidden_agenda.api.providers import LlmSetup, build_llm, probe
from hidden_agenda.api.session import CONFLICT, INVALID, ApiError, RunManager
from hidden_agenda.api.settings import SavedProvider, Settings
from hidden_agenda.llm.manifest import check_models, load_manifest
from hidden_agenda.llm.providers.base import ProviderError

ACCEPTED = 202
UNAVAILABLE = 503
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

router = APIRouter(prefix="/v1/system")


@router.get("/models")
async def models(request: Request) -> ModelInventory:
    """Lists every packaged model and whether its file on disk matches the checksum in the manifest."""
    settings: Settings = request.app.state.settings
    checks = await asyncio.to_thread(
        check_models,
        settings.models_dir,
        load_manifest(settings.models_dir),
    )
    specs = [
        ModelSpec(
            model_id=check.entry.model_id,
            label=check.entry.label,
            filename=check.entry.filename,
            sha256=check.entry.sha256,
            size_bytes=check.entry.size_bytes,
            matches=check.matches,
            min_vram_gb=check.entry.min_vram_gb,
        )
        for check in checks
    ]
    return ModelInventory(models=specs, bytes_on_disk=sum(check.entry.size_bytes for check in checks if check.present))


@router.get("/provider")
async def get_provider(request: Request) -> ProviderPublic:
    """Returns the active provider choice, without the API key."""
    provider: ProviderPublic = request.app.state.provider
    return provider


def checked_choice(body: ProviderUpdate, settings: Settings, active: Settings) -> SavedProvider:
    """Validates the requested provider and returns it as the choice to try.

    If the request leaves out the API key, the key of the currently active settings is kept.

    Args:
        body: The requested provider.
        settings: Process settings, used for the models folder.
        active: The settings currently in use, including any saved provider choice.

    Raises:
        ApiError: `provider_rejected` for a remote URL that is not https (loopback addresses
            excepted), a remote choice without a model name, or a local model that is not packaged.
    """
    if body.kind == "remote":
        url = urlparse(body.remote_base_url or "")
        if url.scheme != "https" and url.hostname not in LOOPBACK_HOSTS:
            raise ApiError(INVALID, "provider_rejected", "The endpoint must use https.")
        if not body.remote_model:
            raise ApiError(INVALID, "provider_rejected", "Name the remote model.")
    key = body.api_key
    if key is None and body.remote_base_url == active.remote_base_url:
        key = active.remote_key
    packaged = {entry.model_id for entry in load_manifest(settings.models_dir).models}
    if body.kind == "local" and body.local_model_id not in packaged:
        raise ApiError(INVALID, "provider_rejected", "That model is not packaged with the game.")
    return SavedProvider(
        kind=body.kind, local_model_id=body.local_model_id, remote_base_url=body.remote_base_url,
        remote_model=body.remote_model, api_key=key,
    )  # fmt: skip


async def start_server(setup: LlmSetup, request: Request) -> None:
    """Starts the server of a newly chosen local model, if there is one; a failure is reported through `/v1/health`."""
    if setup.server is None:
        return
    try:
        await setup.server.start(request.app.state.content.tuning.latency.llama_ready_timeout_s)
    except ProviderError:
        request.app.state.on_status("error", "The local model failed to start")


@router.put("/provider")
async def put_provider(body: ProviderUpdate, request: Request) -> ProviderPublic:
    """Switches NPC cognition to a packaged local model or a remote endpoint, and saves the choice.

    Refused while a run is in progress. A remote endpoint must first answer a test call.

    Raises:
        ApiError: `run_still_active` while a run is in progress, or `provider_rejected` for a bad
            URL, an unknown model or a failed test call. A rejected choice leaves the active
            provider in place.
    """
    state = request.app.state
    manager: RunManager = state.manager
    if manager.active() is not None:
        raise ApiError(CONFLICT, "run_still_active", "Finish or abandon the current run first.")
    settings: Settings = state.settings
    choice = checked_choice(body, settings, state.active)
    candidate_settings = with_saved_provider(settings, choice)
    setup = await asyncio.to_thread(
        build_llm,
        candidate_settings,
        state.content,
        state.http,
        state.on_status,
        state.tracer,
    )
    if choice.kind == "remote" and (setup.gateway is None or not await probe(setup.gateway, state.content)):
        raise ApiError(INVALID, "provider_rejected", "The endpoint did not answer the test call.")
    if state.llm.server is not None:
        await state.llm.server.stop()
    try:
        save_provider(settings.data_dir, choice)
    except ProviderCredentialError as error:
        raise ApiError(
            UNAVAILABLE,
            "credential_store_failed",
            "The operating system could not save the provider key.",
        ) from error
    state.active, state.llm, state.provider = (
        candidate_settings,
        setup,
        public_provider(candidate_settings),
    )
    state.llama = state.llama.model_copy(
        update={"status": setup.status, "model_id": setup.model_id, "error": setup.error}
    )
    manager.gateway, manager.provider = setup.gateway, run_provider(candidate_settings)
    state.server_task = asyncio.create_task(start_server(setup, request))
    provider: ProviderPublic = state.provider
    return provider


@router.post("/shutdown", status_code=ACCEPTED)
async def shutdown(request: Request) -> None:
    """Saves every loaded run to disk, then asks Uvicorn to exit cleanly."""
    manager: RunManager = request.app.state.manager
    await manager.close()
    tracer = request.app.state.tracer
    tracer.shutdown(request.app.state.content.tuning.telemetry.flush_timeout_s)
    request.app.state.server.should_exit = True
