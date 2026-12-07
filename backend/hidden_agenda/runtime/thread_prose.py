"""Writes the narrative prose for the post-game debrief's story threads (docs/06 §B2, §B3).

A thread is a chain of causally linked events the player mostly did not see. After the run ends,
each shown thread gets one `thread_prose` LLM call at the lowest (after-the-run background)
priority. The gateway retries once on a failed check; prose that fails
`debrief.prose.prose_problem` twice is dropped and the thread keeps its plain template lines.
"""

from hidden_agenda.debrief.models import Thread, ThreadProse
from hidden_agenda.debrief.prose import prose_problem, thread_messages
from hidden_agenda.debrief.report import (
    display_names,
    event_line,
    intentions,
    ranked_threads,
    thread_entities,
)
from hidden_agenda.llm.gateway import Gateway, build_request
from hidden_agenda.llm.models import P3_BACKGROUND, RequestSpec
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.scenario.draft import clock_text

PROFILE = "thread_prose"
MIN_NAME_WORD = 4


def outsider_words(names: dict[str, str], insiders: set[str]) -> list[str]:
    """Returns names the thread's prose must not mention.

    These are the full names of entities outside the thread, plus their capitalised words of at
    least `MIN_NAME_WORD` letters that do not also appear in an insider's name.

    Args:
        names: Display name by entity id.
        insiders: Ids of the entities that take part in the thread.
    """
    insider_words = {word for entity in insiders for word in names.get(entity, entity).split()}
    forbidden: set[str] = set()
    for entity, name in names.items():
        if entity in insiders:
            continue
        forbidden.add(name)
        forbidden |= {w for w in name.split() if len(w) >= MIN_NAME_WORD and w[0].isupper() and w not in insider_words}
    return sorted(forbidden)


async def write_thread_prose(ctx: RunContext, gateway: Gateway, thread: Thread) -> str | None:
    """Returns one thread's checked prose, still containing its `[evt:id]` markers, or None to keep the template."""
    names = display_names(ctx)
    by_id = {event.id: event for event in ctx.events}
    plans = intentions(ctx.events)
    insiders = thread_entities(thread, by_id)
    lines = [(e, f"{clock_text(by_id[e].t)} {event_line(by_id[e], plans, names)}") for e in thread.events]
    messages = thread_messages(ctx.content.prompts[PROFILE], sorted(names.get(i, i) for i in insiders), lines)
    request = build_request(
        RequestSpec(
            profile=PROFILE,
            sampling=ctx.content.llm.profiles[PROFILE],
            priority=P3_BACKGROUND,
            actor=None,
            t=ctx.state.world.t,
        ),
        messages,
        ThreadProse,
    )
    outsiders = outsider_words(names, insiders)
    words = ctx.tuning.debrief.prose_words
    result = await gateway.call(
        request,
        ThreadProse,
        check=lambda p: prose_problem(p.prose, thread.events, outsiders, words),
        run_id=ctx.run_id,
        trace=ctx.active_trace,
    )
    return result.value.prose if result.value is not None else None


async def write_all_prose(ctx: RunContext, gateway: Gateway) -> dict[str, str]:
    """Returns checked prose for every thread the debrief shows, keyed by the thread's root event id."""
    prose: dict[str, str] = {}
    for thread in ranked_threads(ctx):
        written = await write_thread_prose(ctx, gateway, thread)
        if written is not None:
            prose[thread.root] = written
    return prose
