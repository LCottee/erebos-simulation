"""Tests the event deck: cards drawn at run start and queued to fire at set times (docs/06 §A3).

A card fires only if its requirements still hold, applies its effects, and logs what people can observe.
"""

import asyncio

from hidden_agenda.core.models import DeckState
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.storyteller import fire_queued
from hidden_agenda.runtime.turn import advance
from tests.builders import WorldBuilder, content

PLAYER, HALE, REYES = "char:player", "char:hale", "char:reyes"
TICK = "evt:000001"


def queued(*cards: str) -> RunContext:
    """Starts a run with the player and Hale in the mess, Reyes in the garage, and the given cards queued to fire."""
    ctx = new_run(
        content(),
        WorldBuilder.start()
        .only_keycard("item:keycard_hale")
        .at(PLAYER, "loc:mess")
        .at(HALE, "loc:mess")
        .at(REYES, "loc:garage")
        .build(),
        1,
    )
    ctx.state.world.deck = DeckState(drawn=list(cards), queued=list(cards))
    return ctx


def test_a_card_whose_requirements_fail_never_fires_and_a_critical_one_says_why() -> None:
    """With the radio down, the aircraft-approach card lapses and, being critical, logs why it failed."""
    ctx = queued("deck:aircraft_approach")
    ctx.state.world.flags.radio_up = False

    fire_queued(ctx, TICK)

    assert ctx.state.world.deck.lapsed == ["deck:aircraft_approach"]
    assert ctx.state.world.radio_log == []
    assert any(e.type == "deck_card_failed" and "critical" in (e.text or "") for e in ctx.events)


def test_a_fired_card_applies_its_effects_and_logs_its_observable_line() -> None:
    """The storm-front card lowers visibility, pushes the deadline back 90 minutes and logs a weather bulletin."""
    ctx = queued("deck:storm_front")
    deadline = ctx.state.world.deadline_t
    ctx.rolls.min_p = ctx.rolls.max_p = 1.0

    fire_queued(ctx, TICK)

    world = ctx.state.world
    assert world.flags.outdoor_visibility == "low"
    assert world.deadline_t == deadline + 90
    assert world.logs[-1].text_key == "weather_bulletin"
    assert world.deck.fired == ["deck:storm_front"]


def test_a_staged_drop_is_seen_by_the_room_only() -> None:
    """Hale dropping the keycard for the dropped-keycard card is seen by the player in the room, not by Reyes."""
    ctx = queued("opp:dropped_keycard")
    ctx.state.world.items["item:keycard_hale"].holder = HALE

    fire_queued(ctx, TICK)

    drop = next(e for e in ctx.events if e.type == "drop_item")
    seen = {perception.actor for perception in drop.perceived_by}
    assert ctx.state.world.items["item:keycard_hale"].holder == "loc:mess"
    assert drop.actor == HALE and PLAYER in seen and REYES not in seen


def fired_cards(seed: int) -> list[tuple[int, str | None]]:
    """Plays a fresh run for 480 minutes and returns (game time, text) for every deck card that fired."""
    ctx = start_run(content(), seed, "Ash")
    asyncio.run(advance(ctx, 480))
    return [(e.t, e.text) for e in ctx.events if e.type == "deck_card"]


def test_the_same_seed_fires_the_same_cards() -> None:
    """Two runs with the same seed fire the same deck cards at the same times."""
    first = fired_cards(5)

    assert first and first == fired_cards(5)
