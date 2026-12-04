"""Debrief routes: the end-of-run report that reveals what really happened (docs/08 §10).

They answer only after the run has ended, because the debrief exposes the hidden truth.
"""

from fastapi import APIRouter, Request

from hidden_agenda.api.dto.debrief import DebriefManifest, DebriefSection, SectionId
from hidden_agenda.api.session import CONFLICT, ApiError, RunManager, RunSession
from hidden_agenda.debrief.report import build_sections, manifest

router = APIRouter(prefix="/v1/runs")


def ended_session(run_id: str, request: Request) -> RunSession:
    """Returns the run's session, but only once the run has ended.

    Raises:
        ApiError: `run_still_active` before the run has ended, so no part of the truth leaks early.
    """
    manager: RunManager = request.app.state.manager
    session = manager.get(run_id)
    if session.ctx is None or not session.ctx.runtime.ended:
        raise ApiError(CONFLICT, "run_still_active", "The run is still in progress.")
    return session


@router.get("/{run_id}/debrief")
async def get_manifest(run_id: str, request: Request) -> DebriefManifest:
    """Returns the debrief's headline and its list of sections, with which ones are ready to read."""
    session = ended_session(run_id, request)
    sections = build_sections(
        session.run_context(), session.notes.text, session.notes.board, session.prose
    )
    return manifest(run_id, sections, session.pending_sections())


@router.get("/{run_id}/debrief/sections/{section_id}")
async def get_section(run_id: str, section_id: SectionId, request: Request) -> DebriefSection:
    """Returns one rendered debrief section."""
    session = ended_session(run_id, request)
    return build_sections(
        session.run_context(), session.notes.text, session.notes.board, session.prose
    )[section_id]
