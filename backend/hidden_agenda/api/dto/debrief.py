"""Response bodies of the debrief, the end-of-run report that reveals what really happened (docs/08 §10).

They are served only after the `run.ended` message.
"""

from typing import Literal

from pydantic import BaseModel

SectionId = Literal["outcome", "night", "anomaly", "personnel", "threads", "you", "missed", "share"]


class DebriefSectionRef(BaseModel):
    """A section listed in the debrief manifest; `ready` is false while its prose is still being written."""

    id: SectionId
    title: str
    ready: bool


class DebriefManifest(BaseModel):
    """The debrief's table of contents: a headline and the list of sections."""

    run_id: str
    headline: str
    sections: list[DebriefSectionRef]


class TimelineEntry(BaseModel):
    """One timeline line in a debrief block, with the actors and events it refers to."""

    t: int
    text: str
    actor_ids: list[str]
    event_ids: list[str]


class OutcomeMark(BaseModel):
    """An objective and whether it succeeded."""

    text: str
    status: Literal["succeeded", "failed"]


class DebriefBlock(BaseModel):
    """One block of a debrief section: prose, portraits, a timeline and objective outcomes."""

    title: str
    prose: str
    portrait_ids: list[str]
    timeline: list[TimelineEntry]
    outcome_marks: list[OutcomeMark]


class ShareCard(BaseModel):
    """The content of the shareable summary image that the client draws: headline, twists and portraits."""

    headline: str
    twists: list[str]
    portrait_ids: list[str]


class DebriefSection(BaseModel):
    """One debrief section and its blocks."""

    id: SectionId
    title: str
    blocks: list[DebriefBlock]
    share: ShareCard | None = None
    
