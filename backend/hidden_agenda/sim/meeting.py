"""Runs station meetings one phase per tick, and computes how NPCs vote (docs/04 §7.2).

A meeting works like a small trial. The crew gathers (assembly), then people take turns "on the
floor" in a fixed order and may nominate someone on a charge such as `suspect` or `guilty`. The
nominee gets one reply (the defence), everyone present votes, and when the floor closes the
leading passed nomination takes effect. NPC nominations and votes are a deterministic formula,
not a language-model call.

Each tick advances one phase. When it is the player's turn, the step pauses the tick with a
`meeting_turn` pause, and the next tick continues from the player's answer.
"""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.sim.derived import human_id, inventory, meeting_present, route_next, voting_crew
from hidden_agenda.sim.models import (
    ActorStatusChanged,
    ActorSuspicion,
    CommandChanged,
    Event,
    ManifestChanged,
    Meeting,
    MeetingArchived,
    MeetingChanged,
    Nomination,
    PausedTick,
    RuleContext,
    StateChange,
    TickPaused,
    World,
)
from hidden_agenda.sim.rules.checks import evidence_names_target
from hidden_agenda.sim.rules.common import PENDING_EVENT, Pending
from hidden_agenda.sim.rules.executors.interface import show_evidence

ACTIVE_PHASES = {"open", "nomination", "voting", "resolved"}
ACCUSING_CHARGES = {"suspect", "guilty", "no_confidence", "strike_seat"}
CULPRIT_PREDICATE = "is_culprit_of"
AFTER_ALL_BANDS = 7
Awaiting = Literal["nominate", "vote", "address"]


class VoteResult(BaseModel):
    """One NPC's formula vote: the choice, each weighted term of the score, and the largest term's name."""

    yes: bool
    terms: dict[str, float]
    reason: str


def initiative(world: World, actors: list[str]) -> list[str]:
    """Sorts actors into floor order: the player first, then most assertive first, then by seat order."""

    def key(actor_id: str) -> tuple[int, float, int]:
        actor = world.actors[actor_id]
        return (
            0 if actor.controller == "human" else 1,
            -actor.traits.assertiveness,
            actor.seat_order,
        )

    return sorted(actors, key=key)


def culprit_belief(ctx: RuleContext, voter: str, nominee: str) -> float | None:
    """Returns the voter's highest confidence that the nominee is the culprit, or None if it has no such belief.

    Only beliefs in claims of the form "nominee `is_culprit_of` ..." count, not negated ones.
    """
    claims = ctx.minds.claims
    confidences = [
        belief.confidence
        for belief in ctx.minds.beliefs.get(voter, {}).values()
        if belief.claim_id in claims
        and claims[belief.claim_id].prop.predicate == CULPRIT_PREDICATE
        and claims[belief.claim_id].prop.subject == nominee
        and not claims[belief.claim_id].prop.negated
    ]
    return max(confidences, default=None)


def evidence_against(ctx: RuleContext, actor_id: str, nominee: str) -> str | None:
    """Returns the id of the first piece of evidence the actor has that points at the nominee, or None.

    Evidence is an item the actor carries or a log line or camera recording it has reviewed;
    carried items are checked first.
    """
    seen_record_ids = [seen.record_id for seen in ctx.minds.records_seen.get(actor_id, [])]
    candidates = [*inventory(ctx.world, actor_id), *sorted(set(seen_record_ids))]
    return next(
        (evidence_id for evidence_id in candidates if evidence_names_target(ctx, evidence_id, nominee)),
        None,
    )


def npc_nomination(ctx: RuleContext, actor_id: str, meeting: Meeting) -> Nomination | None:
    """Decides an NPC's nomination on its floor turn, or returns None if it passes.

    The NPC nominates the present person it most believes is the culprit, if that belief clears
    a threshold that is lower for more assertive NPCs. The charge is `guilty` when the belief is
    high and the NPC has evidence to show, else `suspect`; it passes rather than repeat `suspect`
    against someone already suspected.
    """
    tuning = ctx.tuning.meeting
    world = ctx.world
    threshold = tuning.nominate_threshold * (1.5 - world.actors[actor_id].traits.assertiveness)
    candidates = [
        (belief, -world.actors[other].seat_order, other)
        for other in meeting_present(world)
        if other != actor_id
        and other not in meeting.nominated
        and world.actors[other].suspicion != "guilty"
        and (belief := culprit_belief(ctx, actor_id, other)) is not None
    ]
    if not candidates:
        return None
    belief, _, nominee = max(candidates)
    if belief < threshold:
        return None
    evidence = evidence_against(ctx, actor_id, nominee)
    guilty = belief >= tuning.nominate_guilty_threshold and evidence is not None
    if not guilty and world.actors[nominee].suspicion == "suspect":
        return None
    return Nomination(nominator=actor_id, nominee=nominee, charge="guilty" if guilty else "suspect")


def owed_vote(ctx: RuleContext, voter: str, nomination: Nomination) -> int:
    """Returns +1 if the voter has an open promise to vote yes on this nomination, -1 to vote no, else 0."""
    for commitment in sorted(ctx.world.commitments.values(), key=lambda c: c.id):
        if commitment.debtor != voter or commitment.status != "open":
            continue
        for term in commitment.terms:
            predicate = getattr(term, "pred", None)
            if (
                predicate == "voted"
                and getattr(term, "target", None) == nomination.nominee
                and getattr(term, "charge", None) in {None, nomination.charge}
            ):
                return 1 if getattr(term, "vote_yes", True) else -1
    return 0


def vote_of(ctx: RuleContext, voter: str, nomination: Nomination) -> VoteResult:
    """Computes one NPC's vote with the fixed vote formula (docs/04 §7.2).

    The score is a weighted sum of four terms: belief that the nominee is the culprit, how much
    the voter likes the nominator more than the nominee, any promise the voter made about this
    vote, and its objectives. The NPC votes yes when the score reaches the tuning threshold.
    The nominee always votes against an accusation of itself and for its own `clear`; the
    nominator always votes yes. The objective term is always 0 for now, until objectives can
    say what a verdict does for them.
    """
    if voter == nomination.nominee:
        yes = nomination.charge not in ACCUSING_CHARGES
        return VoteResult(yes=yes, terms={}, reason="defence")
    if voter == nomination.nominator:
        return VoteResult(yes=True, terms={}, reason="belief")
    tuning, weights = ctx.tuning.meeting, ctx.tuning.vote
    relationships = ctx.minds.relationships.get(voter, {})
    nominee_relationship = relationships.get(nomination.nominee)
    nominator_relationship = relationships.get(nomination.nominator)
    nominee_affinity = nominee_relationship.affinity if nominee_relationship else 0.0
    nominator_affinity = nominator_relationship.affinity if nominator_relationship else 0.0
    belief = culprit_belief(ctx, voter, nomination.nominee)
    match nomination.charge:
        case "suspect" | "guilty":
            belief_term = min(1.0, (belief or 0.0) / tuning.nominate_threshold)
        case "clear":
            belief_term = 0.0 if belief is None else max(0.0, 1 - belief / tuning.nominate_threshold)
        case "no_confidence":
            commander = ctx.world.command.commander
            trust = relationships[commander].trust if commander in relationships else 0.5
            belief_term = 1 - trust
        case _:
            belief_term = 0.5 - 0.5 * nominee_affinity
    terms = {
        "belief": weights.w_belief * belief_term,
        "dislike": weights.w_affinity * (nominator_affinity - nominee_affinity),
        "debt": weights.w_commitment * owed_vote(ctx, voter, nomination),
        "objective": 0.0,
    }
    score = sum(terms.values())
    reason = max(sorted(terms), key=lambda term_name: abs(terms[term_name]))
    return VoteResult(yes=score >= weights.threshold, terms=terms, reason=reason)


def meeting_line(ctx: RuleContext, actor_id: str, reason: str, nomination: Nomination) -> str | None:
    """Returns the character's scripted meeting line for a reason, with names filled in.

    Lines come from the character's `meeting_lines` in content, keyed by reason (e.g. `belief`,
    `debt`, `defence`). Returns None if the character has no line for that reason.
    """
    persona = ctx.content.characters.get(actor_id)
    lines: list[str] = getattr(persona.meeting_lines, reason, []) if persona else []
    if not lines:
        return None
    names = {a.id: a.name for a in ctx.world.actors.values()}
    return lines[0].format(nominee=names.get(nomination.nominee, ""), nominator=names.get(nomination.nominator, ""))


def meeting_event(
    ctx: RuleContext,
    event_type: str,
    actor: str | None,
    changes: list[StateChange],
    text: str | None = None,
) -> Event:
    """Builds an event located in the meeting room (no location if there is no meeting)."""
    meeting = ctx.world.meeting
    return Event(
        id=PENDING_EVENT,
        t=ctx.world.t,
        type=event_type,
        actor=actor,
        location=meeting.location if meeting else None,
        text=text,
        changes=changes,
    )


def pause_for(ctx: RuleContext, awaiting: Awaiting, meeting: Meeting) -> list[Event]:
    """Pauses the tick until the player takes their meeting turn, saving the meeting as it stands.

    Args:
        ctx: The rule context.
        awaiting: Which choice the player must make: nominate, vote or address the room.
        meeting: The meeting state to save while paused.
    """
    paused = PausedTick(reason="meeting_turn", awaiting=awaiting, band=AFTER_ALL_BANDS, remaining=[])
    changes: list[StateChange] = [MeetingChanged(meeting=meeting), TickPaused(paused=paused)]
    return [meeting_event(ctx, "meeting_turn", None, changes)]


def assemble(ctx: RuleContext, meeting: Meeting) -> list[Event]:
    """Ends assembly and opens the floor; anyone whose route to the room is locked joins by intercom.

    Also sets the time the floor closes, if the meeting did not already have one.
    """
    world = ctx.world
    intercom = {
        a.id
        for a in world.actors.values()
        if a.status == "free" and a.location != meeting.location and route_next(world, a.id, meeting.location) is None
    }
    closes = meeting.closes_by_t or world.t + ctx.tuning.meeting.max_floor_min
    opened = meeting.model_copy(update={"phase": "open", "intercom": intercom, "closes_by_t": closes})
    return [meeting_event(ctx, "meeting_opened", meeting.caller, [MeetingChanged(meeting=opened)])]


def floor_turn(ctx: RuleContext, meeting: Meeting, answered: str | None, pending: Pending) -> list[Event]:
    """Gives floor turns in initiative order until someone nominates or the player must choose.

    The player gets a turn every round (to speak, pass, veto or adjourn); each NPC only until it
    has nominated once. A round in which someone nominated starts a new round; a round with no
    nomination closes the floor.

    Args:
        ctx: The rule context.
        meeting: The meeting, in its `open` phase.
        answered: The meeting turn the player answered this tick, if any.
        pending: Numbers placeholder ids for facts the nomination writes.
    """
    world = ctx.world
    player = human_id(world)
    had_turn = set(meeting.round_done)
    for actor_id in initiative(world, meeting_present(world)):
        if actor_id in had_turn or (actor_id in meeting.nominated_by and actor_id != player):
            continue
        if actor_id == player:
            if answered != "nominate":
                return pause_for(ctx, "nominate", meeting.model_copy(update={"round_done": had_turn}))
            had_turn.add(actor_id)
            continue
        had_turn.add(actor_id)
        nomination = npc_nomination(ctx, actor_id, meeting)
        if nomination is not None:
            return nominate_events(ctx, meeting, nomination, had_turn, pending)
    if meeting.round_nominated:
        reset = meeting.model_copy(update={"round_done": set(), "round_nominated": False})
        return [meeting_event(ctx, "meeting_round", None, [MeetingChanged(meeting=reset)])]
    closed = meeting.model_copy(update={"phase": "resolved", "round_done": had_turn})
    return [meeting_event(ctx, "floor_closed", None, [MeetingChanged(meeting=closed)])]


def nominate_events(
    ctx: RuleContext, meeting: Meeting, nomination: Nomination, had_turn: set[str], pending: Pending
) -> list[Event]:
    """Builds the event for an NPC's nomination, showing the room its evidence against the nominee if it has any.

    Args:
        ctx: The rule context.
        meeting: The meeting before the nomination.
        nomination: The NPC's nomination.
        had_turn: Everyone who has already had a floor turn this round.
        pending: Numbers placeholder ids for facts the evidence writes.
    """
    evidence = evidence_against(ctx, nomination.nominator, nomination.nominee)
    listeners = [a for a in meeting_present(ctx.world) if a != nomination.nominator]
    changes: list[StateChange] = []
    if evidence is not None:
        changes += show_evidence(ctx, nomination.nominator, evidence, listeners, pending)
        nomination = nomination.model_copy(update={"evidence_event_ids": [PENDING_EVENT]})
    updated = meeting.model_copy(
        update={
            "phase": "nomination",
            "current": nomination,
            "round_done": had_turn,
            "nominated_by": {*meeting.nominated_by, nomination.nominator},
            "nominated": {*meeting.nominated, nomination.nominee},
            "round_nominated": True,
        }
    )
    changes.append(MeetingChanged(meeting=updated))
    text = meeting_line(ctx, nomination.nominator, "belief", nomination)
    event = meeting_event(ctx, "nominate", nomination.nominator, changes, text)
    return [event.model_copy(update={"targets": [nomination.nominee]})]


def defence(ctx: RuleContext, meeting: Meeting, answered: str | None) -> list[Event]:
    """Gives the nominee its one reply, then moves the meeting to voting.

    A nominated player who is present is paused and asked to address the room; an NPC nominee
    speaks its scripted defence line.
    """
    current = meeting.current
    if current is None:
        return []
    voting = meeting.model_copy(update={"phase": "voting"})
    if current.nominee == human_id(ctx.world) and current.nominee in meeting_present(ctx.world):
        if answered != "address":
            return pause_for(ctx, "address", meeting)
        return [meeting_event(ctx, "meeting_defence", None, [MeetingChanged(meeting=voting)])]
    text = meeting_line(ctx, current.nominee, "defence", current)
    return [meeting_event(ctx, "address_room", current.nominee, [MeetingChanged(meeting=voting)], text)]


def tally(ctx: RuleContext, meeting: Meeting, answered: str | None) -> list[Event]:
    """Collects the room's votes in seat order, then records whether the nomination passed.

    The player, if present and not yet voted, is asked first. Each NPC votes by formula unless
    an override is set for it (a vote the NPC decided with a language-model call). The floor
    reopens for more nominations unless the per-meeting maximum has been heard.
    """
    world = ctx.world
    current = meeting.current
    if current is None:
        return []
    player = human_id(world)
    present = meeting_present(world)
    already_voted = {*current.votes_yes, *current.votes_no}
    if player in present and player not in already_voted and answered != "vote":
        return pause_for(ctx, "vote", meeting)
    yes_voters, no_voters = list(current.votes_yes), list(current.votes_no)
    events: list[Event] = []
    for voter in sorted(present, key=lambda a: world.actors[a].seat_order):
        if voter in already_voted or voter == player:
            continue
        result = vote_of(ctx, voter, current)
        result = result.model_copy(update={"yes": current.overrides.get(voter, result.yes)})
        (yes_voters if result.yes else no_voters).append(voter)
        event = meeting_event(ctx, "vote", voter, [], meeting_line(ctx, voter, result.reason, current))
        events.append(
            event.model_copy(
                update={
                    "targets": [current.nominee],
                    "utility_breakdown": result.terms,
                    "outcome": "success" if result.yes else "failure",
                }
            )
        )
    voted = current.model_copy(update={"votes_yes": yes_voters, "votes_no": no_voters, "voted_t": world.t})
    heard = verdict(ctx, meeting, voted, len(present))
    all_nominations_heard = len(heard) >= ctx.tuning.meeting.max_nominations
    phase = "resolved" if all_nominations_heard else "open"
    updated = meeting.model_copy(update={"phase": phase, "current": None, "passed": heard})
    events.append(meeting_event(ctx, "vote_counted", None, [MeetingChanged(meeting=updated)]))
    return events


def verdict(ctx: RuleContext, meeting: Meeting, nomination: Nomination, present_count: int) -> list[Nomination]:
    """Adds a voted nomination to the meeting's list of heard nominations and decides if it passed.

    It passes when the meeting has quorum, its yes votes are at least half the voting crew
    (present or not), and it has more yes votes than the current leading passed nomination.
    A tie with the leader cancels both. A `clear` can never displace a passed `suspect` or
    `guilty` nomination of the same person.

    Args:
        ctx: The rule context.
        meeting: The meeting; `meeting.passed` holds every nomination heard so far.
        nomination: The nomination whose votes were just counted.
        present_count: How many people attend the meeting, for the quorum check.

    Returns:
        All heard nominations in order, with this one last and `passed` flags updated.
    """
    heard = list(meeting.passed)
    crew_size = len(voting_crew(ctx.world))
    yes_count = len(nomination.votes_yes)
    has_majority = present_count >= ctx.tuning.meeting.quorum and 2 * yes_count >= crew_size
    leading = next((index for index in range(len(heard) - 1, -1, -1) if heard[index].passed), None)
    leading_yes_count = len(heard[leading].votes_yes) if leading is not None else -1
    blocked = nomination.charge == "clear" and any(
        earlier.passed and earlier.nominee == nomination.nominee and earlier.charge in {"suspect", "guilty"}
        for earlier in heard
    )
    if has_majority and not blocked and leading is not None and yes_count == leading_yes_count:
        heard[leading] = heard[leading].model_copy(update={"passed": False})
        return [*heard, nomination]
    passed = has_majority and not blocked and yes_count > leading_yes_count
    if passed:
        heard = [earlier.model_copy(update={"passed": False}) if earlier.passed else earlier for earlier in heard]
    return [*heard, nomination.model_copy(update={"passed": passed})]


def resolution_changes(ctx: RuleContext, nomination: Nomination) -> list[StateChange]:
    """Returns the state changes a passed nomination makes (docs/04 §7.2 resolution table).

    `suspect`, `guilty` and `clear` move the nominee's public suspicion level; `guilty` (only with
    evidence shown) also removes their aircraft seat, and `clear` releases them from detention.
    `no_confidence` backs the named successor to take command; `strike_seat` removes a seat.
    """
    world = ctx.world
    nominee = world.actors[nomination.nominee]
    changes: list[StateChange] = []
    match nomination.charge:
        case "suspect":
            changes = [ActorSuspicion(actor=nominee.id, level="suspect")]
        case "guilty" if nomination.evidence_event_ids:
            changes = [
                ActorSuspicion(actor=nominee.id, level="guilty"),
                ManifestChanged(actor=nominee.id, seated=False),
            ]
        case "clear":
            level = "suspect" if nominee.suspicion == "guilty" else "clear"
            changes = [ActorSuspicion(actor=nominee.id, level=level)]
            if nominee.status == "detained":
                changes.append(ActorStatusChanged(actor=nominee.id, status="free"))
        case "no_confidence":
            command = world.command.model_copy(update={"backed_successor": nomination.successor})
            changes = [CommandChanged(command=command)]
        case "strike_seat":
            changes = [ManifestChanged(actor=nominee.id, seated=False)]
    return changes


def resolve(ctx: RuleContext, meeting: Meeting) -> list[Event]:
    """Ends the meeting, applying the leading passed nomination if there is one, and archives it."""
    leading = next((n for n in reversed(meeting.passed) if n.passed), None)
    changes = resolution_changes(ctx, leading) if leading is not None else []
    text = f"{leading.charge}:{leading.nominee}" if leading is not None else None
    ended = meeting.model_copy(update={"phase": "ended", "current": None, "resolution": text})
    archive: list[StateChange] = [MeetingChanged(meeting=ended), MeetingArchived(meeting=ended)]
    event = meeting_event(ctx, "meeting_resolved", None, [*changes, *archive], text)
    return [event.model_copy(update={"targets": [leading.nominee] if leading else []})]


def meeting_step(ctx: RuleContext, answered: str | None, pending: Pending) -> list[Event]:
    """Advances the current meeting by one phase; does nothing if there is no meeting.

    A briefing (the morning talk-only meeting) closes its floor at once, with no nominations.

    Args:
        ctx: The rule context after this tick's proposed actions resolved.
        answered: The meeting turn the player was asked for at the start of this tick, if any.
        pending: Numbers the placeholder ids for facts the step writes; real ids are assigned
            when the events are committed.

    Returns:
        The meeting's events for this tick, in order.
    """
    world = ctx.world
    meeting = world.meeting
    events: list[Event] = []
    if meeting is not None and meeting.phase != "ended":
        match meeting.phase:
            case "assembling":
                events = assemble(ctx, meeting) if world.t >= meeting.opens_t else []
            case "open" if meeting.kind == "briefing" or world.t >= (meeting.closes_by_t or world.t + 1):
                closed = meeting.model_copy(update={"phase": "resolved"})
                events = [meeting_event(ctx, "floor_closed", None, [MeetingChanged(meeting=closed)])]
            case "open":
                events = floor_turn(ctx, meeting, answered, pending)
            case "nomination":
                events = defence(ctx, meeting, answered)
            case "voting":
                events = tally(ctx, meeting, answered)
            case _:
                events = resolve(ctx, meeting)
    return events
