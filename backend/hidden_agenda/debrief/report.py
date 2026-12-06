"""Builds the end-of-run classified debrief from the hidden truth and the event log (docs/06 §B1, docs/08 §10).

The debrief reveals everything the player did not see: the outcome, what really happened during
the night, the anomaly, each character's objectives and secrets, the most interesting causal
"threads", the player's own influence (built by `debrief.you`), and the evidence they missed.
Sections are filled from templates. A thread is shown as LLM-written prose (`debrief.prose`,
generated after the run at the lowest LLM priority) when that prose passed its checks, otherwise
as one line per event. Generating thread prose during play is not implemented yet.
"""

from collections import defaultdict

from hidden_agenda.api.dto.debrief import (
    DebriefBlock,
    DebriefManifest,
    DebriefSection,
    DebriefSectionRef,
    OutcomeMark,
    SectionId,
    ShareCard,
    TimelineEntry,
)
from hidden_agenda.api.dto.player import BoardEdge
from hidden_agenda.core.models import Intention
from hidden_agenda.debrief.models import Thread
from hidden_agenda.debrief.prose import strip_markers
from hidden_agenda.debrief.threads import extract_threads
from hidden_agenda.debrief.you import you_blocks
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.scenario.draft import clock_text
from hidden_agenda.sim.models import Event, IntentionSet

SHARE_TWISTS = 3
SHARE_TEXT_CHARS = 80
SECTION_TITLES: dict[SectionId, str] = {
    "outcome": "Station Outcome",
    "night": "The Truth of the Night",
    "anomaly": "Anomaly File",
    "personnel": "Personnel Files",
    "threads": "Threads",
    "you": "You",
    "missed": "Missed Evidence",
    "share": "Share Card",
}


DIRECTOR_PREFIX = "director."
STORYTELLER_TYPES = (DIRECTOR_PREFIX, "deck_card")


def display_names(ctx: RunContext) -> dict[str, str]:
    """Maps the ids of actors, locations, items and containers to their display names."""
    world = ctx.state.world
    names = {a.id: a.name for a in world.actors.values()}
    names |= {loc.id: loc.name for loc in world.locations.values()}
    names |= {i.id: i.name for i in world.items.values()}
    names |= {c.id: c.name for c in ctx.content.locations.containers}
    return names


def readable(text: str, names: dict[str, str]) -> str:
    """Replaces every whitespace-separated id in a line with its display name."""
    return " ".join(names.get(word, word) for word in text.split())


def summary(event: Event, names: dict[str, str]) -> str:
    """Returns one readable sentence for an event, e.g. "Okafor take Sample ERB-7.".

    Storyteller and deck-card events instead say what the Storyteller decided.
    """
    if event.type.startswith(STORYTELLER_TYPES):
        kind = event.type.removeprefix(DIRECTOR_PREFIX).replace("_", " ")
        return f"Storyteller, {kind}: {readable(event.text or '', names)}."
    who = names.get(event.actor or "", "The station")
    whom = ", ".join(names.get(t, t) for t in event.targets)
    verb = event.type.replace("_", " ")
    return f"{who} {verb}{' ' + whom if whom else ''}."


def intentions(events: list[Event]) -> dict[str, Intention]:
    """Collects every private intention any actor set during the run, keyed by intention id."""
    return {
        change.intention.id: change.intention
        for event in events
        for change in event.changes
        if isinstance(change, IntentionSet) and change.intention is not None
    }


def event_line(event: Event, plans: dict[str, Intention], names: dict[str, str]) -> str:
    """Returns an event's summary, followed by the actor's private intention when it is relevant.

    The intention behind the event is quoted only when it names at least one of the event's
    targets, e.g. "Brandt plant item Glove. (Brandt, 09:12: 'If Mara looks at June, ...')".

    Args:
        plans: Every intention set during the run, keyed by intention id.
        event: The event being rendered or inspected.
        names: Character display names keyed by actor id.
    """
    text = summary(event, names)
    plan = plans.get(event.intent_id or "")
    if plan is not None and set(plan.targets) & set(event.targets):
        text += f" ({names.get(plan.actor, plan.actor)}, {clock_text(plan.t)}: '{plan.text}')"
    return text


def thread_entities(thread: Thread, by_id: dict[str, Event]) -> set[str]:
    """Returns every id a thread's events mention: actors, targets and locations."""
    events = [by_id[event_id] for event_id in thread.events]
    return {entity for event in events for entity in [event.actor, event.location, *event.targets] if entity}


def ranked_threads(ctx: RunContext) -> list[Thread]:
    """Returns the threads the debrief shows, best first.

    The true culprit is passed in so threads in which a false belief about the culprit decided a
    vote score higher.
    """
    culprit = ctx.truth.roles.get("culprit") if ctx.truth is not None else None
    return extract_threads(ctx.events, ctx.player_id, ctx.tuning.debrief, culprit)


def thread_block(
    thread: Thread,
    by_id: dict[str, Event],
    plans: dict[str, Intention],
    names: dict[str, str],
    prose: str | None = None,
) -> DebriefBlock:
    """Renders one thread as a timeline card.

    Args:
        by_id: Every event of the run, keyed by event id.
        plans: Every intention set during the run, keyed by intention id.
        prose: Checked LLM-written prose for the thread; when None, the card's prose is the event
            lines joined together.
        names: Character display names keyed by actor id.
        thread: The debrief thread to render.
    """
    timeline: list[TimelineEntry] = []
    lines: list[str] = []
    for event_id in thread.events:
        event = by_id[event_id]
        text = event_line(event, plans, names)
        timeline.append(
            TimelineEntry(
                t=event.t,
                text=text,
                actor_ids=[a for a in [event.actor] if a],
                event_ids=[event.id],
            )
        )
        lines.append(f"{clock_text(event.t)} {text}")
    root = by_id[thread.root]
    return DebriefBlock(
        title=f"{clock_text(root.t)} — {summary(root, names)}",
        prose=strip_markers(prose) if prose else " ".join(lines),
        portrait_ids=thread.actors,
        timeline=timeline,
        outcome_marks=[],
    )


def outcome_block(ctx: RunContext, names: dict[str, str]) -> DebriefBlock:
    """Renders the outcome headline (who boarded the aircraft) and where the incident's item ended up."""
    world = ctx.state.world
    boarded = [names[a] for a in world.manifest if world.actors[a].status not in {"dead", "departed"}]
    template = next(
        (d.text for d in ctx.content.debrief_templates if d.section == "outcome"),
        "{boarded} boarded.",
    )
    headline = template.format_map(
        defaultdict(str, deadline=clock_text(world.deadline_t), boarded=", ".join(boarded) or "Nobody")
    )
    item = ctx.incident.item if ctx.incident else ""
    where = ""
    if item in world.items:
        item_name = names.get(item, item)
        holder_name = names.get(world.items[item].holder, world.items[item].holder)
        where = f" {item_name} ended the day in {holder_name}."
    return DebriefBlock(title="Outcome", prose=headline + where, portrait_ids=[], timeline=[], outcome_marks=[])


def personnel_blocks(ctx: RunContext, names: dict[str, str]) -> list[DebriefBlock]:
    """Renders one personnel file per character: incident role, objectives with outcomes, secrets kept or exposed."""
    world, content = ctx.state.world, ctx.content
    blocks: list[DebriefBlock] = []
    for actor in sorted(world.actors):
        marks = [
            OutcomeMark(
                text=content.objectives[o.objective_id].text,
                status="succeeded" if o.status == "succeeded" else "failed",
            )
            for o in world.objectives.get(actor, [])
        ]
        held = [s for s in world.secrets.values() if s.holder == actor]
        secrets = [
            f"{content.secrets[s.id].text} ({'exposed' if s.id in world.exposed_secrets else 'kept'})" for s in held
        ]
        role = ", ".join(slot for slot, who in (ctx.truth.roles.items() if ctx.truth else []) if who == actor)
        prose = " ".join([f"Role in the incident: {role}." if role else "", *secrets]).strip()
        blocks.append(
            DebriefBlock(
                title=names[actor],
                prose=prose,
                portrait_ids=[actor],
                timeline=[],
                outcome_marks=marks,
            )
        )
    return blocks


def missed_blocks(ctx: RunContext, names: dict[str, str]) -> list[DebriefBlock]:
    """Renders the evidence on the validator's evidence paths that the player never found.

    Evidence counts as found when the player saw its record or knows a fact about its item.
    Returns an empty list when the run has no truth.
    """
    truth = ctx.truth
    if truth is None:
        return []
    player = ctx.player_id
    seen_records = {r.record_id for r in ctx.state.minds.records_seen.get(player, [])}
    facts = ctx.state.minds.facts
    known_subjects = {
        facts[k.fact_id].prop.subject for k in ctx.state.minds.knowledge.get(player, []) if k.fact_id in facts
    }
    on_paths = {n for path in truth.paths for n in path}
    blocks: list[DebriefBlock] = []
    for node in truth.evidence:
        found = node.artifact in seen_records or node.artifact in known_subjects
        if node.id in on_paths and not found:
            where = names.get(node.location or "", node.location or "the station systems")
            implicated = names.get(node.implicates, node.implicates)
            text = f"Evidence ({node.kind.replace('_', ' ')}) implicating {implicated}, in {where}."
            blocks.append(
                DebriefBlock(
                    title=node.id,
                    prose=text,
                    portrait_ids=[node.implicates],
                    timeline=[],
                    outcome_marks=[],
                )
            )
    return blocks


def build_sections(
    ctx: RunContext, notes: str, board: list[BoardEdge], prose: dict[str, str] | None = None
) -> dict[SectionId, DebriefSection]:
    """Renders every debrief section once the run has ended.

    Args:
        notes: The player's free-text notes.
        board: The strings the player pinned between entities on their evidence board.
        prose: Checked LLM-written prose per thread, keyed by the thread's root event id.
        ctx: The active run or rule context.
    """
    names = display_names(ctx)
    by_id = {e.id: e for e in ctx.events}
    plans = intentions(ctx.events)
    written = prose or {}
    thread_blocks = [
        thread_block(thread, by_id, plans, names, written.get(thread.root)) for thread in ranked_threads(ctx)
    ]
    truth = ctx.truth
    night = [
        TimelineEntry(t=0, text=readable(line, names), actor_ids=[], event_ids=[])
        for line in (truth.night if truth else [])
    ]
    anomaly = truth.anomaly if truth else None
    anomaly_text = (
        f"Module: {anomaly.id}. "
        + " ".join(f"{key}: {readable(value, names)}." for key, value in sorted(anomaly.details.items()))
        if anomaly else "No anomaly file."
    )  # fmt: skip
    twists = [block.title[:SHARE_TEXT_CHARS] for block in thread_blocks[:SHARE_TWISTS]]
    twists += [""] * (SHARE_TWISTS - len(twists))
    outcome = outcome_block(ctx, names)
    portraits = sorted({p for block in thread_blocks[:SHARE_TWISTS] for p in block.portrait_ids})[:SHARE_TWISTS]
    blocks: dict[SectionId, list[DebriefBlock]] = {
        "outcome": [outcome],
        "night": [DebriefBlock(title="00:00\u201306:00", prose="", portrait_ids=[], timeline=night, outcome_marks=[])],
        "anomaly": [DebriefBlock(title="Anomaly", prose=anomaly_text, portrait_ids=[], timeline=[], outcome_marks=[])],
        "personnel": personnel_blocks(ctx, names),
        "threads": thread_blocks,
        "you": you_blocks(ctx, notes, board, names),
        "missed": missed_blocks(ctx, names),
        "share": [],
    }
    share = ShareCard(headline=outcome.prose[:SHARE_TEXT_CHARS], twists=twists, portrait_ids=portraits)
    return {
        section_id: DebriefSection(
            id=section_id, title=SECTION_TITLES[section_id], blocks=section_blocks,
            share=share if section_id == "share" else None,
        )
        for section_id, section_blocks in blocks.items()
    }  # fmt: skip


def manifest(
    run_id: str, sections: dict[SectionId, DebriefSection], pending: set[SectionId] | None = None
) -> DebriefManifest:
    """Returns the debrief's table of contents: the headline and each section's title and readiness.

    Args:
        pending: Sections still being generated, reported as not ready.
        run_id: The run identifier.
        sections: The rendered debrief sections.
    """
    headline = sections["outcome"].blocks[0].prose
    waiting = pending or set()
    refs = [
        DebriefSectionRef(id=section_id, title=section.title, ready=section_id not in waiting)
        for section_id, section in sections.items()
    ]
    return DebriefManifest(run_id=run_id, headline=headline, sections=refs)
