"""Checks commitments between characters against the true state of the run (docs/02 §4).

A commitment is a promise, deal, threat or demand from a debtor (who must do something) to a
creditor (who is owed it). Its terms are condition trees. An `achieve` commitment is kept once its
terms hold and broken if the deadline passes first; a `maintain` commitment (such as "say nothing
about my secret") is broken as soon as its terms stop holding and kept if they still hold at the
deadline.
"""

from hidden_agenda.epistemics.conditions import EvalContext, evaluate
from hidden_agenda.sim.models import Event, RunState
from hidden_agenda.sim.truth_source import TruthSource
from hidden_agenda.social.models import CommitmentOutcome

GONE_STATUSES = {"dead", "departed"}


def evaluate_commitments(
    state: RunState, tick_events: list[Event], tick_cause: str, player_id: str
) -> list[CommitmentOutcome]:
    """Checks every open commitment's terms and returns those that were kept, broken or voided.

    A commitment becomes void if either party is dead or has left the station, or if it would be
    broken but is marked `void_if_no_meeting` and no meeting has been held. The creditor learns of a broken
    `maintain` commitment only if it perceived one of the debtor's events this tick; a missed
    `achieve` deadline is always plain to the creditor, because the thing they asked for did not
    happen.

    Args:
        state: The run state.
        tick_events: Events committed this tick, with perception already filled in.
        tick_cause: The id of this tick's clock event, recorded as the cause of deadline outcomes.
        player_id: The player's actor id, for the `player` token in terms.

    Returns:
        One outcome per commitment that changed status.
    """
    world = state.world
    source = TruthSource(state=state, events=tick_events)
    outcomes: list[CommitmentOutcome] = []
    for commitment_id in sorted(world.commitments):
        commitment = world.commitments[commitment_id]
        if commitment.status != "open":
            continue
        if {
            world.actors[commitment.debtor].status,
            world.actors[commitment.creditor].status,
        } & GONE_STATUSES:
            outcomes.append(
                CommitmentOutcome(
                    commitment=commitment.model_copy(update={"status": "void"}),
                    event_type="commitment_void",
                    causes=[tick_cause],
                    perceived_by=[],
                )
            )
            continue
        ctx = EvalContext(
            owner=commitment.debtor, player_id=player_id, source=source, after_t=commitment.after_t
        )
        terms_hold = all(evaluate(term, ctx) for term in commitment.terms)
        debtor_events = [event for event in tick_events if event.actor == commitment.debtor]
        seen_by_creditor = [
            event.id
            for event in debtor_events
            if commitment.creditor in {perception.actor for perception in event.perceived_by}
        ]
        outcome = judge(commitment.mode, terms_hold, world.t >= commitment.deadline_t)
        if outcome is None:
            continue
        if (
            outcome == "broken"
            and commitment.void_if_no_meeting
            and not meeting_held(state, commitment.after_t)
        ):
            outcomes.append(
                CommitmentOutcome(
                    commitment=commitment.model_copy(update={"status": "void"}),
                    event_type="commitment_void",
                    causes=[tick_cause],
                    perceived_by=[],
                )
            )
            continue
        perceived = (
            [commitment.creditor]
            if outcome != "broken" or commitment.mode == "achieve" or seen_by_creditor
            else []
        )
        known_broken_by = (
            commitment.known_broken_by | set(perceived)
            if outcome == "broken"
            else commitment.known_broken_by
        )
        outcomes.append(
            CommitmentOutcome(
                commitment=commitment.model_copy(
                    update={"status": outcome, "known_broken_by": known_broken_by}
                ),
                event_type="commitment_broken" if outcome == "broken" else "commitment_kept",
                causes=[event.id for event in debtor_events] or [tick_cause],
                perceived_by=perceived,
            )
        )
    return outcomes


def judge(mode: str, holds: bool, deadline_passed: bool) -> str | None:
    """Decides a commitment's new status from its mode, its terms and the deadline (docs/02 §4 table).

    Args:
        mode: `achieve` or `maintain`.
        holds: Whether all the commitment's terms hold now.
        deadline_passed: Whether the commitment's deadline has been reached.

    Returns:
        `kept`, `broken`, or None if the commitment stays open.
    """
    if mode == "achieve":
        if holds:
            return "kept"
        return "broken" if deadline_passed else None
    if not holds:
        return "broken"
    return "kept" if deadline_passed else None


def meeting_held(state: RunState, since_t: int) -> bool:
    """Returns whether a called or boarding meeting has opened since game minute `since_t`.

    The morning briefing does not count. Used for vote demands, which cannot be broken if no vote
    took place (docs/04 §6).
    """
    world = state.world
    meetings = [*world.past_meetings, *([world.meeting] if world.meeting else [])]
    return any(meeting.opens_t >= since_t and meeting.kind != "briefing" for meeting in meetings)
