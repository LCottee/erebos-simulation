"""Developer-only debugging routes, added only when the server starts with `--dev` (docs/08 §3).

They deliberately expose the hidden truth: the scenario generator's plan, the full world state,
each actor's mind and every recorded LLM call. `/v1/dev/trace` serves a static trace viewer page
that reads `run_id` and `token` from its query string and calls the JSON routes below.
"""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from hidden_agenda.api.session import ApiError, RunManager
from hidden_agenda.core.models import Intention, Relationship
from hidden_agenda.epistemics.models import Belief, KnowledgeEntry
from hidden_agenda.llm.models import CallRecord
from hidden_agenda.scenario.models import ScenarioTruth
from hidden_agenda.sim.models import World

router = APIRouter(prefix="/v1/dev")
TRACE_PAGE = Path(__file__).parent / "static" / "trace.html"


class TruthDump(BaseModel):
    """The whole hidden truth of a run: the generator's scenario plan and the live world state."""

    truth: ScenarioTruth | None
    world: World


class ActorDump(BaseModel):
    """Everything in one actor's mind: knowledge, beliefs, current private intention and relationships."""

    knowledge: list[KnowledgeEntry]
    beliefs: list[Belief]
    intention: Intention | None
    relationships: dict[str, Relationship]


def manager_of(request: Request) -> RunManager:
    """Returns the run manager stored on the app."""
    manager: RunManager = request.app.state.manager
    return manager


@router.get("/trace")
async def trace() -> HTMLResponse:
    """Serves the trace viewer page."""
    return HTMLResponse(TRACE_PAGE.read_text(encoding="utf-8"))


@router.get("/runs/{run_id}/trace")
async def trace_url(run_id: str, request: Request) -> dict[str, str | None]:
    """Returns the Langfuse URL for a run, when developer tracing is active."""
    manager_of(request).get(run_id)
    tracer = request.app.state.tracer
    return {"url": tracer.trace_url(run_id)}


@router.get("/runs/{run_id}/truth")
async def truth(run_id: str, request: Request) -> TruthDump:
    """Returns the scenario generator's hidden plan and the live world state."""
    ctx = manager_of(request).get(run_id).run_context()
    return TruthDump(truth=ctx.truth, world=ctx.state.world)


@router.get("/runs/{run_id}/actors/{actor_id}")
async def actor(run_id: str, actor_id: str, request: Request) -> ActorDump:
    """Returns one actor's knowledge, beliefs, current intention and relationships.

    Raises:
        ApiError: `not_found` if the actor does not exist.
    """
    ctx = manager_of(request).get(run_id).run_context()
    minds = ctx.state.minds
    if actor_id not in ctx.state.world.actors:
        raise ApiError(404, "not_found", "Not found.")
    return ActorDump(
        knowledge=minds.knowledge.get(actor_id, []),
        beliefs=list(minds.beliefs.get(actor_id, {}).values()),
        intention=ctx.state.world.intentions.get(actor_id),
        relationships=minds.relationships.get(actor_id, {}),
    )


@router.get("/runs/{run_id}/llm")
async def llm_log(run_id: str, request: Request) -> list[CallRecord]:
    """Returns every prompt and response recorded by the gateway of this process."""
    session = manager_of(request).get(run_id)
    return session.gateway.cassette.records if session.gateway else []
