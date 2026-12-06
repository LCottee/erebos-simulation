"""Decides when the drawn Storyteller event cards fire or lapse (docs/06 §A3, §A5 rules 3 and 4).

The deck holds pre-generated, truth-consistent event cards (a power brownout, a radio call, the
relief aircraft) drawn when the scenario was generated. These functions are pure: they return
directives, and the runtime applies them.
"""

from hidden_agenda.agents.routine import clock_minutes
from hidden_agenda.content_schemas.models import DeckCard, DeckTrigger, Tuning
from hidden_agenda.director.models import Directive, DirectorInputs, StoryMetrics


def lead_minutes(value: int | str, tuning: Tuning) -> int:
    """Reads a card's `before_deadline_min` value: either a number of minutes, or a `<section>.<key>` tuning name."""
    if isinstance(value, int):
        return value
    section, key = value.split(".", 1)
    return int(getattr(getattr(tuning, section), key))


def card_span(card: DeckCard, deadline_t: int, tuning: Tuning) -> tuple[int, int]:
    """Returns the first and last game minute a card may fire, from its deadline offset, fixed time or window.

    A card with none of these may fire any time up to the deadline.
    """
    if card.before_deadline_min is not None:
        due = deadline_t - lead_minutes(card.before_deadline_min, tuning)
        return due, due
    if card.at is not None:
        return clock_minutes(card.at), clock_minutes(card.at)
    if card.window is not None:
        return clock_minutes(card.window[0]), clock_minutes(card.window[1])
    return 0, deadline_t


def trigger_holds(trigger: DeckTrigger, metrics: StoryMetrics) -> bool:
    """Checks whether every condition set on a card's trigger holds against this tick's metrics."""
    return (
        (trigger.min_quiet_minutes is None or metrics.stagnation >= trigger.min_quiet_minutes)
        and (trigger.tension_below is None or metrics.tension < trigger.tension_below)
        and (trigger.player_stagnation_min is None or metrics.player_stagnation >= trigger.player_stagnation_min)
    )


def postponing(inputs: DirectorInputs, tuning: Tuning) -> bool:
    """Checks whether non-critical cards are postponed: tension has stayed high for `high_tension_min` (rule 4)."""
    since = inputs.state.high_tension_since_t
    return since is not None and inputs.t - since >= tuning.storyteller.high_tension_min


def card_directive(
    card: DeckCard, inputs: DirectorInputs, metrics: StoryMetrics, tuning: Tuning, next_t: int
) -> Directive | None:
    """Decides whether one drawn card fires or lapses at the next tick, or keeps waiting (returns None).

    A card without a trigger fires at its drawn minute. A card with a trigger fires when the
    trigger holds, or on the last tick of its window regardless. A postponed card that reaches the
    end of its window lapses instead.

    Args:
        next_t: The game minute of the next tick.
        card: The drawn opportunity card.
        inputs: The current Storyteller inputs.
        metrics: The current run metrics.
        tuning: The relevant tuning values.
    """
    start, end = card_span(card, inputs.deadline_t, tuning)
    if next_t < start:
        return None
    postponed = postponing(inputs, tuning) and not card.critical
    closing = next_t >= end
    if card.trigger is None:
        due = next_t >= inputs.deck.fire_at.get(card.id, start)
        if due and not postponed:
            return Directive(kind="fire_card", card_id=card.id, reason="its time came")
    elif not postponed and (closing or (trigger_holds(card.trigger, metrics) and card.id in inputs.eligible_cards)):
        return Directive(
            kind="fire_card",
            card_id=card.id,
            reason="its trigger held" if not closing else "window closing",
        )
    return (
        Directive(kind="lapse_card", card_id=card.id, reason="postponed past its window")
        if closing and postponed
        else None
    )


def choose_cards(
    inputs: DirectorInputs, metrics: StoryMetrics, cards: dict[str, DeckCard], tuning: Tuning
) -> list[Directive]:
    """Returns fire and lapse decisions for every drawn card still pending.

    Player opportunity cards are skipped here; rule 2 deals them (see `policy.opportunity`).
    """
    deck = inputs.deck
    settled = {*deck.fired, *deck.lapsed, *deck.queued}
    next_t = inputs.t + tuning.rules.tick_min
    directives = [
        card_directive(cards[card_id], inputs, metrics, tuning, next_t)
        for card_id in deck.drawn
        if card_id not in settled and card_id in cards and cards[card_id].audience != "player"
    ]
    return [d for d in directives if d is not None]
