"""Tests interrupting a long player activity and refunding the unused time (docs/08 §6, docs/04 §5).

An activity such as a search costs game minutes up front. If something like an alarm interrupts it,
the player gets the unspent minutes back, and keeps partial results only if the action allows it.
"""

import asyncio

from hidden_agenda.core.models import ActionParams
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import AdvanceOptions, ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, find_interruption, interrupt_activity
from hidden_agenda.runtime.views import known_by
from hidden_agenda.sim.models import Event
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
VAHL = "char:vahl"
HIDDEN = ("item:glove_hale", "item:snowcat_keys")


def station(alarm_t: int | None) -> RunContext:
    """Starts a run at 10:00 with two items hidden in the mess where the player is, and every roll succeeding.

    Args:
        alarm_t: Game time (minutes since 00:00 day 1) at which Vahl triggers a fire alarm, or None for no alarm.
    """
    builder = WorldBuilder.start().at(PLAYER, "loc:mess").at(VAHL, "loc:control")
    for item in HIDDEN:
        builder = builder.give(item, "loc:mess", concealment=1)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 600
    ctx.rolls.min_p = ctx.rolls.max_p = 1.0
    if alarm_t is not None:
        fire = ActionParams(choice="fire")
        ctx.scripts = [ScriptStep(at_t=alarm_t, actor=VAHL, def_id="trigger_alarm", params=fire)]
    return ctx


def search(ctx: RunContext) -> tuple[int, list[Event]]:
    """Has the player search the mess for up to 20 minutes, stopping at the first interrupting event.

    Returns:
        The minutes spent plus any refunded minutes, and the interrupting events (empty if none).
    """
    interruptions: list[Event] = []

    def stop_when(events: list[Event]) -> bool:
        found = find_interruption(ctx, PLAYER, events)
        interruptions.extend([found] if found is not None else [])
        return found is not None

    start = ctx.state.world.t
    asyncio.run(
        advance(
            ctx,
            20,
            command=proposal(PLAYER, "search"),
            options=AdvanceOptions(stop_when=stop_when),
        )
    )
    refunded = interrupt_activity(ctx, PLAYER, interruptions[0].id) if interruptions else 0
    return ctx.state.world.t - start + refunded, interruptions


def found_items(ctx: RunContext) -> set[str]:
    """Returns the hidden items whose location the player now knows."""
    minds = ctx.state.minds
    props = [minds.facts[fact_id].prop for fact_id in known_by(minds, PLAYER) if fact_id in minds.facts]
    return {prop.subject for prop in props if prop.predicate == "is_in" and prop.subject in HIDDEN}


def test_an_alarm_halfway_through_a_search_stops_it_and_refunds_the_rest() -> None:
    """An alarm 10 minutes into a 20-minute search stops it, refunds 10 minutes, and keeps the one item found so far."""
    ctx = station(alarm_t=610)

    paid_plus_refund, interruptions = search(ctx)

    finished = next(e for e in ctx.events if e.type == "search")
    assert [e.type for e in interruptions] == ["trigger_alarm"]
    assert ctx.state.world.t == 610
    assert paid_plus_refund == 20
    assert ctx.state.world.actors[PLAYER].activity is None
    assert finished.outcome == "partial"
    assert found_items(ctx) == {HIDDEN[0]}


def test_without_an_interruption_the_search_runs_its_full_cost() -> None:
    """With no alarm, the search takes all 20 minutes, succeeds and finds both items."""
    ctx = station(alarm_t=None)

    _, interruptions = search(ctx)

    finished = next(e for e in ctx.events if e.type == "search")
    assert interruptions == []
    assert ctx.state.world.t == 620
    assert finished.outcome == "success"
    assert found_items(ctx) == set(HIDDEN)


def test_an_activity_without_partial_results_keeps_nothing_when_interrupted() -> None:
    """Interrupted camera monitoring refunds 20 minutes and produces no monitoring result at all."""
    ctx = station(alarm_t=610)
    ctx.state.world.actors[PLAYER].location = "loc:control"
    params = {"cameras": ["cam:02"], "minutes": 30}
    interruptions: list[Event] = []

    def stop_when(events: list[Event]) -> bool:
        found = find_interruption(ctx, PLAYER, events)
        interruptions.extend([found] if found is not None else [])
        return found is not None

    asyncio.run(
        advance(
            ctx,
            30,
            command=proposal(PLAYER, "monitor_feeds", **params),
            options=AdvanceOptions(stop_when=stop_when),
        )
    )
    refunded = interrupt_activity(ctx, PLAYER, interruptions[0].id)

    assert refunded == 20
    assert ctx.events[-1].type == "action_interrupted"
    assert not any(e.type == "monitor_feeds" for e in ctx.events)
    assert ctx.state.world.actors[PLAYER].activity is None
    assert ctx.state.world.player_channels.cameras == []
