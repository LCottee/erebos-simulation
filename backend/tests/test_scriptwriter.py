"""Tests the debrief prose writer for story threads (docs/06 §B2).

A thread is a chain of causally linked events shown in the debrief. A language model writes prose for it,
citing events with `[evt:id]` markers. The prose is checked, sent back once for repair if it fails, has its
markers removed for display, and falls back to a plain event list if the repair fails too.
"""

import asyncio
import json

from hidden_agenda.api.dto.debrief import SectionId
from hidden_agenda.api.dto.player import DebriefSectionReadyPayload
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import ProtocolSettings
from hidden_agenda.debrief.models import Thread
from hidden_agenda.debrief.prose import prose_problem, strip_markers
from hidden_agenda.debrief.report import display_names, intentions, thread_block
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.thread_prose import outsider_words, write_thread_prose
from hidden_agenda.sim.models import Event
from tests.builders import content

IDS = ["evt:900001", "evt:900002", "evt:900003"]
WORDS = [80, 240]


def thread_run() -> tuple[RunContext, Thread]:
    """Starts a run with three added events (Hale moves to Lab B, searches, accuses Vahl) and their thread."""
    ctx = start_run(content(), 3, "Ash")
    ctx.events += [
        Event(
            id=IDS[0],
            t=400,
            type="move",
            actor="char:hale",
            targets=["loc:lab_b"],
            location="loc:lab_b",
        ),
        Event(id=IDS[1], t=410, type="search", actor="char:hale", targets=[], location="loc:lab_b"),
        Event(
            id=IDS[2],
            t=420,
            type="accuse",
            actor="char:hale",
            targets=["char:vahl"],
            location="loc:lab_b",
        ),
    ]
    return ctx, Thread(root=IDS[2], events=IDS, score=3.0, actors=["char:hale"])


def report(ctx: RunContext, cite: str = IDS[0], rounds: int = 5) -> str:
    """Builds thread prose by repeating one sentence that cites the given event id `rounds` times."""
    names = display_names(ctx)
    sentence = f"{names['char:hale']} went to {names['loc:lab_b']} and accused {names['char:vahl']} there [{cite}]."
    return " ".join([sentence] * rounds)


def gateway_with(replies: list[str]) -> tuple[Gateway, MockProvider]:
    """Builds a gateway whose thread-prose calls get the given replies in order."""
    mock = MockProvider(replies={"ThreadProse": replies})
    return Gateway(mock, Cassette(), "mock", content().llm.repair_message, parallel=2), mock


def test_the_check_accepts_marked_prose_and_names_the_faults() -> None:
    """Well-cited prose of the right length passes; outside citations, uncited sentences, outsider names and short
    prose fail.
    """
    ctx, _thread = thread_run()
    good = report(ctx, rounds=9)

    assert prose_problem(good, IDS, ["Felix Brandt"], WORDS) is None
    assert prose_problem(report(ctx, cite="evt:000001", rounds=9), IDS, [], WORDS) is not None
    assert prose_problem(good + " Then nothing happened.", IDS, [], WORDS) is not None
    assert (
        prose_problem(good + " Felix Brandt saw it [evt:900001].", IDS, ["Felix Brandt"], WORDS)
        is not None
    )
    assert prose_problem(report(ctx, rounds=2), IDS, [], WORDS) is not None


def test_markers_are_stripped_for_display() -> None:
    """Event markers and the spaces before them are removed for display."""
    assert (
        strip_markers("Hale went in [evt:900001]. Vahl left [evt:900002] [evt:900003].")
        == "Hale went in. Vahl left."
    )


def test_outsiders_include_surnames_but_not_the_threads_own_words() -> None:
    """Names outside the thread are forbidden in full and word by word; names in the thread are not."""
    names = {"char:hale": "June Hale", "char:brandt": "Felix Brandt", "loc:lab_b": "Lab B"}

    words = outsider_words(names, {"char:hale", "loc:lab_b"})

    assert words == ["Brandt", "Felix", "Felix Brandt"]


def test_valid_prose_is_used_without_markers() -> None:
    """Valid prose from one call is used, shown without markers, and the prompt listed the thread's event ids."""
    ctx, thread = thread_run()
    prose = report(ctx, rounds=9)
    gateway, mock = gateway_with([json.dumps({"prose": prose})])

    written = asyncio.run(write_thread_prose(ctx, gateway, thread))
    events_by_id = {event.id: event for event in ctx.events}
    block = thread_block(thread, events_by_id, intentions(ctx.events), display_names(ctx), written)

    assert len(mock.calls) == 1
    assert written == prose
    assert "[evt:" not in block.prose and block.prose.startswith("June Hale went to")
    assert "[evt:900001]" in mock.calls[0].messages[-1].content


def test_prose_citing_an_outside_event_is_repaired_once_then_the_template_is_used() -> None:
    """Prose citing an event outside the thread is sent back once, then the plain event list is used."""
    ctx, thread = thread_run()
    bad = json.dumps({"prose": report(ctx, cite="evt:000001", rounds=9)})
    gateway, mock = gateway_with([bad, bad])

    written = asyncio.run(write_thread_prose(ctx, gateway, thread))
    events_by_id = {event.id: event for event in ctx.events}
    block = thread_block(thread, events_by_id, intentions(ctx.events), display_names(ctx), written)

    assert written is None
    assert len(mock.calls) == 2
    assert block.prose.startswith("06:40 June Hale move")


def test_the_session_lists_threads_as_pending_until_the_prose_is_written() -> None:
    """The threads section is pending while prose is written, then a section-ready message is sent."""
    bundle = content()
    mock = MockProvider(responders={"ThreadProse": lambda request: "not json"})
    session = RunSession(
        "run:test",
        3,
        "Ash",
        ProtocolSettings(),
        Gateway(mock, Cassette(), "mock", bundle.llm.repair_message, 2),
    )
    asyncio.run(session.generate(bundle, None))
    session.run_context().runtime.ended = True

    async def run_debrief() -> tuple[set[SectionId], set[SectionId]]:
        session.start_debrief()
        before = session.pending_sections()
        if session.debrief_task is not None:
            await session.debrief_task
        return before, session.pending_sections()

    before, after = asyncio.run(run_debrief())

    assert before == {"threads"} and after == set()
    assert [e.payload for e in session.buffer if e.type == "debrief.section_ready"] == [
        DebriefSectionReadyPayload(section_id="threads")
    ]
