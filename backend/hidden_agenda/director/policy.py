"""The Storyteller's pacing rules: decides each tick how to steer NPCs towards the player's story (docs/06 §A5).

The Storyteller (also called the director) never writes facts. It may only hold an NPC's dramatic
action until the player can see it, add temporary utility bonuses that make NPCs favour certain
options, deal pre-generated cards, and hand out new objectives. It has two entry points:
`pre_resolution` runs before the tick's actions resolve (to hold actions), and `post_tick` runs
after the tick to apply every other rule. Rule labels such as "S1" and "rule 2" refer to docs/06.
"""

import numpy as np

from hidden_agenda.content_schemas.models import DeckCard, StorytellerTuning, Tuning
from hidden_agenda.core.models import UtilityTerm
from hidden_agenda.director.deck import card_span, choose_cards, trigger_holds
from hidden_agenda.director.models import Directive, DirectorInputs, PendingInfo, StoryMetrics

HOUR_MIN = 60
TROUBLE = {"suspect", "guilty"}
NEW_HOLD = "new hold"


def channels_now(inputs: DirectorInputs) -> set[str]:
    """Returns the rooms the player can currently see or hear (by being there, a camera feed or audio).

    During a conversation only the conversation's room counts, since the player is not watching
    the feeds (S1).
    """
    if inputs.player_in_conversation_at is not None:
        return {inputs.player_in_conversation_at}
    return set(inputs.player_channels)


def hold_one(
    pending: PendingInfo,
    inputs: DirectorInputs,
    started: int,
    tuning: StorytellerTuning,
    rng: np.random.Generator,
) -> bool:
    """Decides whether to hold back one NPC's dramatic action until the player can witness it (S1).

    Only dramatic proposals by NPCs in rooms the player cannot see are held. An action already
    held stays held until it reaches `max_hold_ticks`. A new hold needs room under the
    `s1_holds_per_hour` cap, and is skipped at random with probability `s1_skip_p` so some schemes
    still happen off-screen.

    Args:
        started: Number of new holds already started this tick, counted towards the hourly cap.
    """
    if (
        not pending.dramatic
        or pending.proposal.actor == inputs.player
        or pending.location in channels_now(inputs)
    ):
        return False
    if pending.holds_used:
        return pending.holds_used < tuning.max_hold_ticks
    recent = sum(1 for hold_t in inputs.state.hold_starts if inputs.t - hold_t < HOUR_MIN) + started
    return recent < tuning.s1_holds_per_hour and float(rng.random()) >= tuning.s1_skip_p


def pre_resolution(
    inputs: DirectorInputs, tuning: StorytellerTuning, rng: np.random.Generator
) -> list[Directive]:
    """Returns a `hold_action` directive for each dramatic NPC proposal the player cannot see this tick (S1)."""
    directives: list[Directive] = []
    for pending in inputs.pending:
        started = sum(1 for d in directives if d.reason == NEW_HOLD)
        if hold_one(pending, inputs, started, tuning, rng):
            reason = "held again" if pending.holds_used else NEW_HOLD
            directives.append(
                Directive(kind="hold_action", actor=pending.proposal.actor, reason=reason)
            )
    return directives


def gravity(
    metrics: StoryMetrics, inputs: DirectorInputs, tuning: StorytellerTuning
) -> list[Directive]:
    """Draws NPCs towards the player when the player has gone too long without contact (rule 1, "player gravity").

    Every NPC with an open objective gets a temporary utility bonus on options that target or visit
    the player. The `gravity_max_npcs` NPCs the player has not seen for longest (and who are not
    already in the player's room) get the high bonus; the rest get the base bonus. NPCs that
    already have an active player-gravity term are skipped. The terms allow aggressive options
    only for NPCs who have warned the player.
    """
    active = {term.actor for term in inputs.state.terms if term.term.applies_to == "targets_player"}
    with_player = {
        actor for actor, room in inputs.npc_locations.items() if room == inputs.player_location
    }
    seat_rank = {actor: rank for rank, actor in enumerate(inputs.seat_order)}
    ranked = sorted(
        (actor for actor in inputs.npcs_with_objectives if actor not in with_player),
        key=lambda actor: (
            -metrics.spotlight_debt.get(actor, 0),
            seat_rank.get(actor, len(seat_rank)),
            actor,
        ),
    )
    high = set(ranked[: tuning.gravity_max_npcs])
    directives: list[Directive] = []
    for actor in sorted(inputs.npcs_with_objectives):
        if actor in active:
            continue
        bonus = tuning.gravity_high if actor in high else tuning.gravity_base
        warned = actor in inputs.player_warned_by
        terms = [
            UtilityTerm(applies_to="targets_player", bonus=bonus, aggression=warned),
            UtilityTerm(applies_to="visits_player", bonus=bonus, aggression=warned),
        ]
        until = inputs.t + tuning.gravity_term_min
        directives.append(
            Directive(
                kind="utility_terms",
                actor=actor,
                terms=terms,
                until_t=until,
                reason="player contact gap",
            )
        )
    return directives


def opportunity(
    metrics: StoryMetrics,
    inputs: DirectorInputs,
    cards: dict[str, DeckCard],
    tuning: Tuning,
    rng: np.random.Generator,
) -> list[Directive]:
    """Deals the stagnating player one opportunity card, such as a dropped keycard (rule 2).

    Only player cards that are not yet dealt, whose time window is open and whose trigger holds
    are eligible. The draw favours card kinds dealt less often so far. Nothing is dealt within
    `stagnation_min` minutes of the previous deal.
    """
    last_deal_t = inputs.state.last_deal_t
    if last_deal_t is not None and inputs.t - last_deal_t < tuning.storyteller.stagnation_min:
        return []
    dealt = set(inputs.deck.dealt)
    dealt_kinds = [inputs.opportunity_kinds.get(card_id, "") for card_id in dealt]
    eligible: list[str] = []
    for card_id in inputs.eligible_cards:
        card = cards[card_id]
        start, end = card_span(card, inputs.deadline_t, tuning)
        live = start <= inputs.t <= end and (
            card.trigger is None or trigger_holds(card.trigger, metrics)
        )
        if card.audience == "player" and card_id not in dealt and live:
            eligible.append(card_id)
    if not eligible:
        return []
    weights = np.array([
        1.0 / (1 + dealt_kinds.count(inputs.opportunity_kinds.get(card_id, ""))) for card_id in eligible
    ])  # fmt: skip
    pick = eligible[int(rng.choice(len(eligible), p=weights / weights.sum()))]
    return [Directive(kind="deal_opportunity", card_id=pick, reason="player stagnating")]


def act_push(inputs: DirectorInputs, tuning: StorytellerTuning) -> list[Directive]:
    """Pushes NPCs to meet an unmet act target as the current act nears its end (rule 5).

    When fewer than `act_warning_min` minutes are left in the act, every NPC with options that meet
    an act target gets a utility bonus on them, and the NPC with the most such options is served
    first for strategic (LLM) thinking. Does nothing while such a bonus is already active.
    """
    active = any(term.term.applies_to == "meets_act_target" for term in inputs.state.terms)
    counts = {actor: count for actor, count in inputs.act_option_counts.items() if count > 0}
    if active or not counts or inputs.act_ends_t - inputs.t > tuning.act_warning_min:
        return []
    until = inputs.t + tuning.act_term_min
    term = UtilityTerm(applies_to="meets_act_target", bonus=tuning.act_bonus)
    directives = [
        Directive(
            kind="utility_terms",
            actor=actor,
            terms=[term],
            until_t=until,
            reason="act target unmet",
        )
        for actor in sorted(counts)
    ]
    seat_rank = {actor: rank for rank, actor in enumerate(inputs.seat_order)}
    best = min(
        counts, key=lambda actor: (-counts[actor], seat_rank.get(actor, len(seat_rank)), actor)
    )
    return [*directives, Directive(kind="prioritise", actor=best, reason="act target unmet")]


def live_goals(inputs: DirectorInputs, tuning: StorytellerTuning) -> list[Directive]:
    """Deals new situational objectives so nobody is left with nothing to play for (S10 and rule 6).

    The player gets one when their core objective failed more than `live_goal_lead_min` minutes
    before the deadline, or when they are suspected or detained. Each adrift NPC (one with no
    useful objective left) gets the first situational objective template that fits them.
    """
    directives: list[Directive] = []
    early = inputs.player_core_failed and inputs.deadline_t - inputs.t > tuning.live_goal_lead_min
    trouble = inputs.player_suspicion in TROUBLE or inputs.player_status == "detained"
    if inputs.player_templates and (early or trouble):
        directives.append(Directive(
            kind="deal_situational_objective", actor=inputs.player, template_id=inputs.player_templates[0],
            reason="core objective lost" if early else "player under suspicion",
        ))  # fmt: skip
    for actor in inputs.npcs_adrift:
        templates = inputs.npc_templates.get(actor, [])
        if templates:
            directives.append(
                Directive(
                    kind="deal_situational_objective",
                    actor=actor,
                    template_id=templates[0],
                    reason="adrift",
                )
            )
    return directives


def post_tick(
    metrics: StoryMetrics,
    inputs: DirectorInputs,
    tuning: Tuning,
    cards: dict[str, DeckCard],
    rng: np.random.Generator,
) -> list[Directive]:
    """Applies Storyteller rules 1–6 in order after a tick has finished, and returns their directives."""
    story = tuning.storyteller
    directives: list[Directive] = []
    if metrics.player_contact_gap > story.contact_gap_min:
        directives += gravity(metrics, inputs, story)
    if metrics.player_stagnation > story.stagnation_min:
        directives += opportunity(metrics, inputs, cards, tuning, rng)
    directives += choose_cards(inputs, metrics, cards, tuning)
    directives += act_push(inputs, story)
    return directives + live_goals(inputs, story)


def strategic_job_priority(
    urgent: bool,
    followup: bool,
    debt: int,
    salience: float,
    targets_player: bool,
    watched: bool,
    tuning: StorytellerTuning,
) -> float:
    """Scores an NPC's queued strategic (LLM) thinking job for when the budget cannot run them all (S11).

    Higher scores run first. Urgent jobs score highest, then follow-through jobs; the score also
    grows with the NPC's spotlight debt (capped), the salience of what triggered the job, and
    bonuses when the job targets the player or the player is watching the NPC.

    Args:
        followup: Whether the job follows through on an earlier decision.
        debt: The NPC's spotlight debt: minutes since the player last saw them act.
        salience: The salience of the events that queued the job.
        watched: Whether the NPC is in a room the player can currently see or hear.
    """
    urgency = tuning.s11_urgent if urgent else tuning.s11_followup if followup else 0.0
    return (
        urgency
        + min(debt, tuning.s11_debt_cap) / tuning.s11_debt_scale
        + salience
        + (tuning.s11_player_bonus if targets_player else 0.0)
        + (tuning.s11_watched_bonus if watched else 0.0)
    )
