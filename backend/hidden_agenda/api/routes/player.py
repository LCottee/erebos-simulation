"""Routes the player's client uses during a run (docs/08 §3, §5–§8).

Creating, listing and resuming runs, fetching the PlayerView, submitting actions, saving the
player's notes, and the WebSocket that streams every update of the run.
"""

import asyncio
import contextlib

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect

from hidden_agenda.api.dto.commands import (
    Command,
    CommandAccepted,
    CreateRun,
    RunCreated,
    RunList,
    RunMeta,
)
from hidden_agenda.api.dto.player import Envelope, PingPayload, PlayerNotes, PlayerView, ViewSince
from hidden_agenda.api.session import ApiError, RunManager

ACCEPTED = 202
UNAVAILABLE = 503
BROKEN_MODEL = {"missing", "error"}

router = APIRouter(prefix="/v1/runs")


def manager_of(request: Request) -> RunManager:
    """Returns the run manager stored on the app."""
    manager: RunManager = request.app.state.manager
    return manager


@router.post("", status_code=ACCEPTED)
async def create_run(body: CreateRun, request: Request) -> RunCreated:
    """Starts generating a new run; generation progress arrives on the WebSocket stream.

    Raises:
        ApiError: `model_unavailable` if the active provider is local and its model is missing or failed to load.
    """
    state = request.app.state
    if state.active.provider == "local" and state.llama.status in BROKEN_MODEL:
        raise ApiError(UNAVAILABLE, "model_unavailable", "The local model is not available.")
    session = manager_of(request).create(body.seed, body.player_name, body.abandon_active)
    return RunCreated(run_id=session.run_id, seed=session.seed, status="generating")


@router.get("")
async def list_runs(request: Request) -> RunList:
    """Lists the run the player can continue; there is at most one (D-17)."""
    resumable = manager_of(request).resumable()
    return RunList(runs=[resumable] if resumable else [])


@router.get("/{run_id}")
async def get_run(run_id: str, request: Request) -> RunMeta:
    """Returns one run's public metadata."""
    return manager_of(request).get(run_id).meta()


@router.post("/{run_id}/resume")
async def resume(run_id: str, request: Request) -> PlayerView:
    """Attaches to the run if it is loaded, otherwise loads it from its latest snapshot, and returns the view."""
    return manager_of(request).resume(run_id).view()


@router.get("/{run_id}/view", response_model=None)
async def view(run_id: str, request: Request, since: int | None = None) -> PlayerView | ViewSince:
    """Returns the full PlayerView, or with `since`, every envelope sent after that sequence number."""
    session = manager_of(request).get(run_id)
    return session.since(since) if since is not None else session.view()


@router.post("/{run_id}/actions", status_code=ACCEPTED)
async def submit(run_id: str, body: Command, request: Request) -> CommandAccepted:
    """Submits a player command that names one of the currently offered affordances."""
    return await manager_of(request).get(run_id).submit(body)


@router.put("/{run_id}/notes")
async def put_notes(run_id: str, body: PlayerNotes, request: Request) -> PlayerNotes:
    """Replaces the player's notes and evidence board. NPCs can never learn what is in them."""
    session = manager_of(request).get(run_id)
    session.notes = body
    return body


@router.websocket("/{run_id}/stream")
async def stream(socket: WebSocket, run_id: str) -> None:
    """Streams every envelope of the run to the client, starting with those still in the replay buffer.

    Sends a keep-alive ping whenever nothing else was sent for `ping_interval_s` seconds. Closes
    with code 4404 if the run is not loaded.
    """
    manager: RunManager = socket.app.state.manager
    session = manager.sessions.get(run_id)
    if session is None:
        await socket.close(code=4404)
        return
    await socket.accept()
    queue: asyncio.Queue[Envelope] = asyncio.Queue()
    session.subscribers.append(queue)
    for envelope in list(session.buffer):
        queue.put_nowait(envelope)
    ping_interval_s = session.protocol.ping_interval_s
    try:
        while True:
            try:
                envelope = await asyncio.wait_for(queue.get(), timeout=ping_interval_s)
            except TimeoutError:
                envelope = Envelope(
                    seq=None, t=0, type="system.ping", payload=PingPayload(seq=session.seq)
                )
            await socket.send_text(envelope.model_dump_json())
    except WebSocketDisconnect:
        pass
    finally:
        with contextlib.suppress(ValueError):
            session.subscribers.remove(queue)
