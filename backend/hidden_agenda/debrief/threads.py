"""Picks the most interesting causal chains ("threads") from the event log for the debrief (docs/06 §B2).

Every event records the events that caused it, so the log forms a causal graph. A thread starts
at an event that changed an outcome (someone harmed, a promise broken, an objective, suspicion
level, command or seat changed) and walks back through its causes. Candidates are scored for
betrayals, false beliefs, NPC-driven actions, actions against the player that the player never
saw, and changed objectives, and the best few with little overlap are kept. Selection is
deterministic.

The false-belief term counts votes decided mainly by the voter's belief about who the culprit
is, while that belief was wrong: a yes to a suspect or guilty charge against an innocent person,
or a yes to clear the real culprit. Agent actions record no utility breakdown yet, so the other
half of that term (an action driven by a false belief) has nothing to read.
"""

from collections import deque

from hidden_agenda.content_schemas.models import DebriefTuning
from hidden_agenda.debrief.models import Thread
from hidden_agenda.sim.models import ActorStatusChanged, CommitmentChanged, Event, MeetingChanged

ROOT_KINDS = {"objective_changed", "actor_suspicion", "command_changed", "manifest_changed"}
HARM_STATUSES = {"dead", "incapacitated", "critical"}
BARRIER_TYPES = {"tick"}
BETRAYAL_TERM = "betrays_ally"
BELIEF_TERM = "belief"
BLAMING = {"suspect", "guilty"}
CLEARING = "clear"


def is_root(event: Event) -> bool:
    """Checks whether an event can start a thread: it has a recorded cause and it changed an outcome."""
    if not event.causes:
        return False
    harmed = any(isinstance(c, ActorStatusChanged) and c.status in HARM_STATUSES for c in event.changes)
    return harmed or broke_promise(event) or any(c.kind in ROOT_KINDS for c in event.changes)


def broke_promise(event: Event) -> bool:
    """Checks whether the event marks a commitment as broken."""
    return any(isinstance(c, CommitmentChanged) and c.commitment.status == "broken" for c in event.changes)


def chain(root: Event, by_id: dict[str, Event], events: list[Event], limit: int) -> list[str]:
    """Collects the event ids of the thread rooted at `root`, in time order.

    Walks the root's causes breadth-first, without passing through simulation tick events, then
    adds other events carried out under the same private intention, up to `limit` events in total.

    Args:
        by_id: Every event of the run, keyed by event id.
        events: Every event of the run, in log order.
        limit: The maximum number of events to collect.
        root: The root event to start from.
    """
    picked = [root.id]
    queue = deque(root.causes)
    while queue and len(picked) < limit:
        event = by_id.get(queue.popleft())
        if event is None or event.id in picked or event.type in BARRIER_TYPES:
            continue
        picked.append(event.id)
        queue.extend(event.causes)
    intent = root.intent_id or next((by_id[e].intent_id for e in picked if by_id[e].intent_id), None)
    if intent is not None:
        shared = [event.id for event in events if event.intent_id == intent and event.id not in picked]
        picked += shared[: max(0, limit - len(picked))]
    return sorted(picked, key=lambda event_id: (by_id[event_id].t, event_id))


def false_belief_votes(events: list[Event], culprit: str | None) -> set[str]:
    """Returns the ids of vote events decided mainly by a false belief about who the culprit is.

    The charge being voted on comes from the last nomination the meeting state recorded before the
    vote. Returns an empty set when the culprit is unknown.
    """
    found: set[str] = set()
    charge: str | None = None
    for event in events:
        current = [
            c.meeting.current for c in event.changes
            if isinstance(c, MeetingChanged) and c.meeting is not None and c.meeting.current is not None
        ]  # fmt: skip
        charge = current[-1].charge if current else charge
        terms = event.utility_breakdown or {}
        if culprit is None or BELIEF_TERM not in terms or not event.targets or event.outcome != "success":
            continue
        decisive = max(sorted(terms), key=lambda term: abs(terms[term])) == BELIEF_TERM
        innocent = event.targets[0] != culprit
        if decisive and ((charge in BLAMING and innocent) or (charge == CLEARING and not innocent)):
            found.add(event.id)
    return found


def score(ids: list[str], by_id: dict[str, Event], player: str, tuning: DebriefTuning, misled: set[str]) -> float:
    """Scores how interesting a candidate thread is (docs/06 §B2); higher is better.

    Adds weighted counts of betrayals, false-belief votes, actions driven by an agent's intention,
    actions targeting the player that the player did not perceive, and objective changes, minus a
    penalty for each event beyond `score.length_free`.

    Args:
        ids: The candidate thread's event ids.
        misled: Ids of the votes decided by a false culprit belief.
        by_id: Events keyed by event id.
        player: The player actor id.
        tuning: The relevant tuning values.
    """
    weights = tuning.score
    events = [by_id[event_id] for event_id in ids]
    betrayals = sum(1 for e in events if broke_promise(e) or BETRAYAL_TERM in (e.utility_breakdown or {}))
    agent = sum(1 for e in events if e.intent_id)
    unaware = sum(1 for e in events if player in e.targets and all(p.actor != player for p in e.perceived_by))
    objectives = sum(1 for e in events for c in e.changes if c.kind == "objective_changed")
    over = max(0, len(events) - weights.length_free)
    return (
        weights.betrayal * betrayals
        + weights.false_belief * len(misled & set(ids))
        + weights.agent_action * agent
        + weights.player_unaware * unaware
        + weights.objective_changed * objectives
        - weights.length_penalty * over
    )


def extract_threads(
    events: list[Event], player: str, tuning: DebriefTuning, culprit: str | None = None
) -> list[Thread]:
    """Builds a candidate thread from every possible root event, scores them, and returns the best.

    Candidates with fewer than `min_thread_events` events are dropped. Up to `max_threads` are
    kept, best first, skipping any that share `max_overlap` or more of their events with one
    already chosen.

    Args:
        culprit: The true culprit's actor id, used to detect false-belief votes; None skips that term.
        events: The events to inspect.
        player: The player actor id.
        tuning: The relevant tuning values.
    """
    by_id = {e.id: e for e in events}
    misled = false_belief_votes(events, culprit)
    candidates: list[Thread] = []
    for root in events:
        if not is_root(root):
            continue
        ids = chain(root, by_id, events, tuning.max_thread_events)
        if len(ids) < tuning.min_thread_events:
            continue
        actors = sorted({actor for event_id in ids if (actor := by_id[event_id].actor) is not None})
        candidates.append(
            Thread(
                root=root.id,
                events=ids,
                score=score(ids, by_id, player, tuning, misled),
                actors=actors,
            )
        )
    candidates.sort(key=lambda c: (-c.score, c.root))
    chosen: list[Thread] = []
    for candidate in candidates:
        candidate_events = set(candidate.events)
        overlap = max(
            (len(candidate_events & set(c.events)) / len(candidate_events) for c in chosen),
            default=0.0,
        )
        if overlap < tuning.max_overlap:
            chosen.append(candidate)
        if len(chosen) >= tuning.max_threads:
            break
    return chosen
