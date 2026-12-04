"""Data models used while building the debrief (docs/06 §B2)."""

from pydantic import BaseModel


class Thread(BaseModel):
    """One causal chain of events picked for the debrief's Threads section.

    `root` is the event id of the outcome the chain explains, `events` the chain's event ids in
    time order, `score` how interesting it is, and `actors` the actor ids involved.
    """

    root: str
    events: list[str]
    score: float
    actors: list[str]


# The docstring is sent to the LLM as part of the output JSON Schema.
class ThreadProse(BaseModel):
    """The scriptwriter's report prose for one thread, with `[evt:id]` markers."""

    prose: str
    
