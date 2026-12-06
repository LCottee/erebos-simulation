"""Builds the LLM prompt for a debrief thread's narrative, checks the answer and strips its markers (docs/06 §B2).

The LLM (called the scriptwriter here) retells one thread as a short story. The prose may name
only the thread's people and places, every sentence must end with `[evt:id]` markers citing
events in the thread, and its word count must be within `debrief.prose_words`. The markers are
removed before the prose is shown to the player.
"""

import re

from hidden_agenda.content_schemas.models import PromptTemplate
from hidden_agenda.llm.models import ChatMessage

MARKER = re.compile(r"\[(evt:[0-9]+)\]")
SENTENCE = re.compile(r"[^.!?]+[.!?]+(?:\s*\[evt:[0-9]+\])*")


def thread_messages(template: PromptTemplate, people: list[str], lines: list[tuple[str, str]]) -> list[ChatMessage]:
    """Builds the chat messages asking the LLM to narrate one thread.

    Args:
        people: Display names of the people and places the thread involves.
        lines: One `(event_id, readable_line)` pair per event; each line is shown prefixed by its marker.
        template: The prompt template to render.
    """
    bodies = {
        "people": "\n".join(people),
        "events": "\n".join(f"[{event_id}] {text}" for event_id, text in lines),
    }
    parts = [f"{template.headers[name]}\n{bodies[name]}" for name in template.sections]
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join([*parts, template.task.strip()])),
    ]


def strip_markers(prose: str) -> str:
    """Removes the `[evt:id]` markers from the prose and tidies the spaces they leave before punctuation."""
    return re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s*\[evt:[0-9]+\]", "", prose)).strip()


def prose_problem(prose: str, event_ids: list[str], outsiders: list[str], words: list[int]) -> str | None:
    """Checks the LLM's prose and returns why it is unusable, or None when it passes.

    The problem is phrased as an instruction to the LLM; the LLM gateway retries once when a check fails.

    Args:
        prose: The LLM's answer, still with its markers.
        event_ids: The thread's events; markers must cite only these.
        outsiders: Names and name words of entities outside the thread, which must not appear.
        words: The accepted [min, max] word count.
    """
    cited = MARKER.findall(prose)
    stray = sorted(set(cited) - set(event_ids))
    if stray:
        return f"cite only the listed events; not: {', '.join(stray)}"
    bare = [s.strip() for s in SENTENCE.findall(prose) if not MARKER.search(s)]
    if bare or not cited:
        return f"end every sentence with its event markers; missing after: {bare[0][:60] if bare else prose[:60]}"
    named = sorted(n for n in outsiders if n and re.search(rf"\b{re.escape(n)}\b", prose))
    if named:
        return f"mention only the people and places listed; not: {', '.join(named)}"
    count = len(strip_markers(prose).split())
    if not words[0] <= count <= words[1]:
        return f"write {words[0]} to {words[1]} words, not {count}"
    return None
