"""Executors for station-terminal actions that need dice rolls, camera recordings or radio scripts (docs/04 §5.2).

Covers forging a door-log line, auditing the logs for forgeries, reviewing camera tape and
making a radio call.
"""

from hidden_agenda.core.models import Proposal, Proposition
from hidden_agenda.epistemics.conditions import EvalContext, evaluate
from hidden_agenda.epistemics.models import (
    KnowledgeAdded,
    KnowledgeEntry,
    RecordSeen,
    RecordSeenAdded,
)
from hidden_agenda.sim.derived import human_id
from hidden_agenda.sim.models import (
    Event,
    LogAppended,
    LogRecord,
    RadioUsed,
    RuleContext,
    RunState,
    StateChange,
)
from hidden_agenda.sim.rules.common import Pending, current_fact, fact_added, make_event
from hidden_agenda.sim.rules.executors.base import register_executor
from hidden_agenda.sim.truth_source import TruthSource

FORGED_PREDICATE = "forged"
FORGED_TEXT_KEY = "door_open"
FORGED_PREDICATE_LINE = "door_open"
AUDIT_TEXT_KEY = "log_edited"
AUDIT_PREDICATE = "log_edited"
FORGE_TRACE = "forge_log"


def window(ctx: RuleContext, proposal: Proposal) -> tuple[int, int]:
    """Returns the proposal's time window as (start, end) game minutes; by default the whole day so far."""
    params = proposal.params
    return params.t_from or 0, params.t_to if params.t_to is not None else ctx.world.t


@register_executor("forge_log")
def forge_log(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Adds a fake door-badge log line placing the target at a location, at the middle of the window.

    With the `trace.forge_log` probability, an audit line also records that the log was edited from
    this terminal just now, without naming who did it.
    """
    world = ctx.world
    t_from, t_to = window(ctx, proposal)
    forged_t = (t_from + t_to) // 2
    target = proposal.params.target or ""
    keycard = next(
        (
            item.id
            for item in sorted(world.items.values(), key=lambda value: value.id)
            if any(prop.key == "keycard_of" and prop.value == target for prop in item.properties)
        ),
        target,
    )
    prop = Proposition(
        subject=keycard,
        predicate=FORGED_PREDICATE_LINE,
        object=proposal.params.location,
        t_from=forged_t,
        t_to=forged_t,
    )
    forged = LogRecord(
        id=pending.next("log"),
        t=forged_t,
        source="door",
        prop=prop,
        text_key=FORGED_TEXT_KEY,
        forged=True,
    )
    changes: list[StateChange] = [LogAppended(record=forged)]
    if ctx.rolls.chance("contest", ctx.tuning.rolls.trace[FORGE_TRACE]):
        here = world.actors[proposal.actor].location
        audit = LogRecord(
            id=pending.next("log"),
            t=world.t,
            source="terminal",
            prop=Proposition(subject=here, predicate=AUDIT_PREDICATE, t_from=world.t, t_to=world.t),
            text_key=AUDIT_TEXT_KEY,
        )
        changes.append(LogAppended(record=audit))
    return [make_event(ctx, proposal, changes, targets=[])]


@register_executor("audit_logs")
def audit_logs(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Checks the logs in the window for tampering.

    Audit lines (left behind by forging) are always found. Each forged line is spotted with a chance
    that grows with the actor's technical skill, and the actor then knows a `forged` fact about it.
    """
    world = ctx.world
    rolls = ctx.tuning.rolls
    t_from, t_to = window(ctx, proposal)
    detect_chance = rolls.audit_detect_base + rolls.audit_detect_per_technical * (
        world.actors[proposal.actor].skills.technical
    )
    changes: list[StateChange] = []
    for record in world.logs:
        if not t_from <= record.t < t_to or record.erased:
            continue
        if record.prop.predicate == AUDIT_PREDICATE:
            seen = RecordSeen(kind="log", record_id=record.id, t=world.t)
            changes.append(RecordSeenAdded(actor=proposal.actor, seen=seen))
        elif record.forged and ctx.rolls.chance("contest", detect_chance):
            fact = fact_added(current_fact(ctx, FORGED_PREDICATE, record.id), pending)
            entry = KnowledgeEntry(fact_id=fact.fact.id, channel="log", t=world.t)
            changes += [fact, KnowledgeAdded(actor=proposal.actor, entry=entry)]
    return [make_event(ctx, proposal, changes, targets=[])]


@register_executor("review_recording")
def review_recording(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Plays back a camera's tape for the window, teaching the reviewer the facts it shows.

    Stretches of tape that were erased are skipped. Facts the reviewer already knew are not added again.
    """
    del pending
    world = ctx.world
    t_from, t_to = window(ctx, proposal)
    camera = proposal.params.cameras[0]
    erased_windows = [erased for erased in world.erased if erased.camera == camera]
    known = {entry.fact_id for entry in ctx.minds.knowledge.get(proposal.actor, [])}
    changes: list[StateChange] = []
    for entry in world.recordings:
        on_tape = entry.camera == camera and t_from <= entry.t < t_to
        if not on_tape or any(erased.t_from <= entry.t < erased.t_to for erased in erased_windows):
            continue
        seen = RecordSeen(kind="recording", record_id=entry.event_id, t=world.t)
        changes.append(RecordSeenAdded(actor=proposal.actor, seen=seen))
        changes += [
            KnowledgeAdded(
                actor=proposal.actor,
                entry=KnowledgeEntry(fact_id=fact_id, channel="feed", t=world.t),
            )
            for fact_id in entry.facts
            if fact_id not in known
        ]
        known |= set(entry.facts)
    return [make_event(ctx, proposal, changes, targets=[])]


@register_executor("radio_contact")
def radio_contact(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Radios the chosen outside party and plays their first unused scripted reply whose condition holds.

    If they have nothing left to say, the call is only static: the event carries no text.
    """
    del pending
    world = ctx.world
    source = TruthSource(state=RunState(world=world, minds=ctx.minds))
    eval_ctx = EvalContext(owner=proposal.actor, player_id=human_id(world) or "", source=source)
    script = next(
        (
            candidate
            for candidate in ctx.content.radio
            if candidate.party == proposal.params.choice
            and candidate.id not in world.radio_used
            and (candidate.condition is None or evaluate(candidate.condition, eval_ctx))
        ),
        None,
    )
    if script is None:
        return [make_event(ctx, proposal, [], targets=[])]
    changes: list[StateChange] = [RadioUsed(script_id=script.id)]
    return [make_event(ctx, proposal, changes, targets=[], text=" ".join(script.lines))]
