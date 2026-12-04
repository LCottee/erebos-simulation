"""Tests Storyteller opportunity cards and scheduled deck events.

An opportunity card is a pre-written chance (such as a dropped keycard) the Storyteller deals to a player
who has made no progress for a while. Deck events such as the boarding meeting fire at fixed times.
"""

from hidden_agenda.core.models import DeckState
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import eligible_cards
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import step_tick
from tests.builders import WorldBuilder, content, proposal

PLAYER, HALE = "char:player", "char:hale"
CARD = "opp:dropped_keycard"


def at_nine(*placements: tuple[str, str]) -> RunContext:
    """Starts a run at 09:00 with only Hale's keycard in the world and the given (actor, location) placements."""
    builder = WorldBuilder.start().only_keycard("item:keycard_hale")
    for actor, place in placements:
        builder = builder.at(actor, place)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 540
    return ctx


def wait(ctx: RunContext, ticks: int) -> None:
    """Has the player wait five minutes per tick for the given number of ticks."""
    for _ in range(ticks):
        step_tick(ctx, proposal(PLAYER, "wait", minutes=5))


def test_an_opportunity_whose_requirements_fail_is_never_eligible() -> None:
    """The dropped-keycard card is not eligible while its holder, Hale, is in Lab B and not in the player's room."""
    ctx = at_nine((PLAYER, "loc:mess"), (HALE, "loc:lab_b"))
    ctx.state.world.items["item:keycard_hale"].holder = HALE
    ctx.state.world.deck = DeckState(drawn=[CARD])

    assert eligible_cards(ctx) == []


def test_a_stagnating_player_is_dealt_a_card_within_the_window() -> None:
    """A player who makes no progress past the stagnation limit is dealt the card, and the keycard drops in the mess."""
    ctx = at_nine((PLAYER, "loc:mess"), (HALE, "loc:mess"))
    ctx.state.world.items["item:keycard_hale"].holder = HALE
    ctx.state.world.deck = DeckState(drawn=[CARD])
    ticks = ctx.tuning.storyteller.stagnation_min // ctx.tuning.rules.tick_min + 3

    wait(ctx, ticks)

    assert ctx.state.world.deck.dealt == [CARD]
    assert ctx.state.world.items["item:keycard_hale"].holder == "loc:mess"


def test_the_boarding_meeting_fires_an_hour_before_the_landing() -> None:
    """The boarding-meeting deck card fires at 17:00 and opens a boarding meeting."""
    ctx = at_nine((PLAYER, "loc:mess"))
    ctx.state.world.t = 1000
    ctx.state.world.deck = DeckState(drawn=["deck:boarding_meeting"])

    wait(ctx, 6)

    card = next(e for e in ctx.events if e.type == "deck_card")
    assert card.t == 17 * 60
    assert ctx.state.world.meeting is not None and ctx.state.world.meeting.kind == "boarding"
    
