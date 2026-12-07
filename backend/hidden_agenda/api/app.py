"""Builds the FastAPI app the Unity client talks to (docs/08).

Every route requires the bearer token from the process settings. Errors share one JSON body
shape, and the app's startup and shutdown create and stop the LLM provider and the run manager.
"""

import asyncio
import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from functools import partial
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, Request, WebSocketException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import HTTPConnection

from hidden_agenda.api import dev
from hidden_agenda.api.credentials import (
    load_saved,
    public_provider,
    run_provider,
    with_saved_provider,
)
from hidden_agenda.api.dto.errors import ErrorBody, ErrorDetail
from hidden_agenda.api.dto.shared import Affordance
from hidden_agenda.api.dto.system import Health, LlamaStatus
from hidden_agenda.api.providers import build_llm
from hidden_agenda.api.routes import debrief, player, system
from hidden_agenda.api.session import ApiError, RunManager
from hidden_agenda.api.settings import PROTOCOL, VERSION, Settings
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.llm.providers.base import ProviderError
from hidden_agenda.telemetry.factory import build_tracer

UNAUTHORIZED = 401
NOT_FOUND = 404
CONFLICT = 409
INVALID = 422
UNAVAILABLE = 503
HEALTH_PATH = "/v1/health"
PROTOCOL_HEADER = "x-ha-protocol"
POLICY_VIOLATION = 1008
ERROR_CODES = {UNAUTHORIZED: "unauthorized", NOT_FOUND: "not_found"}
ERROR_MESSAGES = {UNAUTHORIZED: "Unauthorized.", NOT_FOUND: "Not found."}
BEARER = "bearer "
DEV_PREFIX = "/v1/dev/"
QUERY_TOKEN = "token"
LlamaState = Literal["missing", "loading", "ready", "error"]
LLAMA_STATUSES: dict[str, LlamaState] = {
    "missing": "missing",
    "loading": "loading",
    "ready": "ready",
    "error": "error",
}


class AuthError(Exception):
    """Raised when a request has no bearer token or the wrong one."""


def error_response(status: int, code: str, message: str, affordances: list[Affordance] | None = None) -> JSONResponse:
    """Returns a JSON error response with the shared error body."""
    body = ErrorBody(error=ErrorDetail(code=code, message=message, affordances=affordances))
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"))


def require_token(connection: HTTPConnection) -> None:
    """Requires the process bearer token on every HTTP or WebSocket connection."""
    settings: Settings = connection.app.state.settings
    header = connection.headers.get("authorization", "")
    supplied = header[len(BEARER) :] if header.lower().startswith(BEARER) else ""
    if not supplied and settings.dev and connection.url.path.startswith(DEV_PREFIX):
        supplied = connection.query_params.get(QUERY_TOKEN, "")
    if hmac.compare_digest(supplied.encode(), settings.token.encode()):
        return
    if connection.scope["type"] == "websocket":
        raise WebSocketException(code=POLICY_VIOLATION)
    raise AuthError


def update_llama_status(app: FastAPI, status: str, detail: str | None) -> None:
    """Updates the player-visible state of the local model process."""
    model_id = app.state.llama.model_id
    app.state.llama = LlamaStatus(
        status=LLAMA_STATUSES.get(status, "error"),
        model_id=model_id,
        error=detail,
    )


def app_lifespan(
    settings: Settings,
    content: ContentBundle,
    transport: httpx.AsyncBaseTransport | None,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    """Builds the lifespan callback that owns backend process services."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        model_task: asyncio.Task[None] | None = None

        async def start_model() -> None:
            if setup.server is None:
                return
            try:
                await setup.server.start(content.tuning.latency.llama_ready_timeout_s)
            except ProviderError:
                on_status("error", "The local model failed to start")

        async with httpx.AsyncClient(timeout=None, transport=transport) as client:
            saved = load_saved(settings.data_dir)
            active_settings = with_saved_provider(settings, saved) if saved is not None else settings
            on_status = partial(update_llama_status, app)
            tracer = build_tracer(content.tuning.telemetry)
            app.state.tracer = tracer
            setup = await asyncio.to_thread(
                build_llm,
                active_settings,
                content,
                client,
                on_status,
                tracer,
            )
            app.state.http, app.state.active, app.state.llm = client, active_settings, setup
            app.state.provider = public_provider(active_settings)
            app.state.llama = LlamaStatus(
                status=LLAMA_STATUSES.get(setup.status, "error"),
                model_id=setup.model_id,
                error=setup.error,
            )
            app.state.manager = RunManager(
                content,
                settings.data_dir,
                settings.protocol,
                setup.gateway,
                tracer,
            )
            app.state.manager.provider = run_provider(active_settings)
            if setup.server is not None:
                model_task = asyncio.create_task(start_model())
            app.state.ready = True
            yield
            app.state.ready = False
            await app.state.manager.close()
            if model_task is not None and not model_task.done():
                model_task.cancel()
                with suppress(asyncio.CancelledError):
                    await model_task
            if app.state.llm.server is not None:
                await app.state.llm.server.stop()
            app.state.tracer.shutdown(content.tuning.telemetry.flush_timeout_s)

    return lifespan


def install_http_guards(app: FastAPI) -> None:
    """Installs protocol readiness middleware and shared error responses."""

    @app.middleware("http")
    async def check_protocol_and_readiness(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        client_protocol = request.headers.get(PROTOCOL_HEADER)
        if client_protocol is not None and client_protocol != str(PROTOCOL):
            return error_response(CONFLICT, "protocol_mismatch", "This client speaks a different protocol version.")
        if not app.state.ready and request.url.path != HEALTH_PATH:
            return error_response(UNAVAILABLE, "starting", "The station is starting up.")
        return await call_next(request)

    @app.exception_handler(AuthError)
    async def on_auth(request: Request, exc: AuthError) -> JSONResponse:
        del request, exc
        return error_response(UNAUTHORIZED, ERROR_CODES[UNAUTHORIZED], ERROR_MESSAGES[UNAUTHORIZED])

    @app.exception_handler(ApiError)
    async def on_api(request: Request, exc: ApiError) -> JSONResponse:
        del request
        return error_response(exc.status, exc.code, exc.message, exc.affordances)

    @app.exception_handler(StarletteHTTPException)
    async def on_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        del request
        code = ERROR_CODES.get(exc.status_code, "internal")
        return error_response(exc.status_code, code, ERROR_MESSAGES.get(exc.status_code, "Error."))

    @app.exception_handler(RequestValidationError)
    async def on_invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        del request, exc
        return error_response(INVALID, "invalid_request", "The request body is not valid.")


def create_app(settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """Builds the app. The developer routes, which expose hidden truth, are added only when `settings.dev` is set.

    Requests whose protocol header does not match this build are refused, and every route but
    the health check answers `starting` until startup has finished.

    Args:
        settings: Process settings, including the bearer token.
        transport: HTTP transport for outgoing LLM requests; tests pass a fake one, None uses the network.

    Returns:
        The FastAPI app.
    """
    content = load_content(settings.content_dir)
    app = FastAPI(
        title="Hidden Agenda",
        version=VERSION,
        dependencies=[Depends(require_token)],
        lifespan=app_lifespan(settings, content, transport),
    )
    app.state.settings = settings
    app.state.content = content
    app.state.on_status = partial(update_llama_status, app)
    app.state.provider = public_provider(settings)
    app.state.llama = LlamaStatus(status="missing", model_id=None, error=None)
    app.state.ready = False

    install_http_guards(app)

    @app.get(HEALTH_PATH)
    async def health() -> Health:
        llama: LlamaStatus = app.state.llama
        return Health(
            protocol=PROTOCOL,
            status="ready" if app.state.ready else "starting",
            version=VERSION,
            llama=llama,
        )

    app.include_router(player.router)
    app.include_router(debrief.router)
    app.include_router(system.router)
    if settings.dev:
        app.include_router(dev.router)
    return app
