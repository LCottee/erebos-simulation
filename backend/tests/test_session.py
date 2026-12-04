"""Tests game time the server advances by itself inside a session (docs/08 §2, §6).

Covers simulation ticks held back from the player's timeline while they are in a conversation, an alarm
ending a conversation, and a run moving forward on its own while the player is incapacitated.
"""

import asyncio

from hidden_agenda.api.dto.player import ActionInterruptedPayload, LogLine, ViewDelta
from hidden_agenda.api.session import RunSession
from hidden_agenda.core.models import ActionParams
from hidden_agenda.runtime.models import ScriptStep
from tests.test_play_flow import mock_session, submit_verb


def timelapse_ids(session: RunSession) -> list[str]:
    """Returns the event ids the session has shown the player as time-lapse log lines."""
    return [
        envelope.payload.id
        for envelope in session.buffer
        if isinstance(envelope.payload, LogLine) and envelope.type == "timelapse.line"
    ]


def bystander(session: RunSession) -> str:
    """Returns the first actor, by id, who is neither the player nor the player's conversation partner."""
    ctx = session.run_context()
    conversation = ctx.state.world.conversation
    assert conversation is not None
    return next(
        actor
        for actor in sorted(ctx.state.world.actors)
        if actor not in {ctx.player_id, conversation.partner}
    )


def test_conversation_ticks_are_held_until_the_conversation_ends() -> None:
    """A bystander's move during a conversation happens but is shown in the time-lapse only after it ends."""
    session, _ = mock_session()
    ctx = session.run_context()
    submit_verb(session, "converse")
    mover = bystander(session)
    exit_to = ctx.state.world.locations[ctx.state.world.actors[mover].location].adjacent[0]
    ctx.scripts = [
        ScriptStep(
            at_t=ctx.state.world.t + ctx.tuning.rules.tick_min,
            actor=mover,
            def_id="move",
            params=ActionParams(location=exit_to),
        )
    ]
    marker = len(session.buffer)

    submit_verb(session, "say", text="Did you sleep?", command_number=1)

    moved = next(
        event for event in reversed(ctx.events) if event.type == "move" and event.actor == mover
    )
    deltas = [
        envelope.payload
        for envelope in list(session.buffer)[marker:]
        if isinstance(envelope.payload, ViewDelta)
    ]
    assert ctx.state.world.actors[mover].location == exit_to
    assert moved.id not in timelapse_ids(session)
    assert (
        deltas[0].patch.clock is not None
        and deltas[0].patch.clock.pending_min == ctx.tuning.rules.conversation_exchange_min
    )
    assert deltas[0].patch.mode in {None, "in_conversation"}
    assert session.view().clock.pending_min == 0

    submit_verb(session, "end_conversation", command_number=2)

    assert moved.id in timelapse_ids(session)
    assert session.held_from is None


def test_an_alarm_during_a_conversation_ends_it_and_is_shown() -> None:
    """A fire alarm during a conversation ends it, interrupts the player with the alarm, and frees the player."""
    session, _ = mock_session()
    ctx = session.run_context()
    submit_verb(session, "converse")
    caller = bystander(session)
    ctx.state.world.actors[caller].location = "loc:control"
    alarm_at = ctx.state.world.t + ctx.tuning.rules.tick_min
    ctx.scripts = [
        ScriptStep(
            at_t=alarm_at, actor=caller, def_id="trigger_alarm", params=ActionParams(choice="fire")
        )
    ]

    submit_verb(session, "say", text="Did you sleep?", command_number=1)

    alarm = next(e for e in ctx.events if e.type == "trigger_alarm")
    stopped = next(
        envelope.payload
        for envelope in session.buffer
        if isinstance(envelope.payload, ActionInterruptedPayload)
    )
    assert ctx.state.world.conversation is None
    assert stopped.alert is not None and stopped.alert.id == alarm.id
    assert stopped.refunded_min == 0
    assert stopped.alert.severity == "alarm"
    assert session.held_from is None and timelapse_ids(session)
    assert session.view().mode == "free"


def test_an_incapacitated_player_s_run_advances_until_the_status_clears() -> None:
    """While the player is incapacitated, the session runs ticks on its own and stops once the player is free."""
    session, _ = mock_session()
    ctx = session.run_context()
    player = ctx.state.world.actors[ctx.player_id]
    start = ctx.state.world.t
    player.status, player.status_until_t = "incapacitated", start + 15
    assert session.view().mode == "resolving"
    marker = len(session.buffer)

    asyncio.run(session.drive())

    assert ctx.state.world.t >= start + 15
    assert ctx.state.world.actors[ctx.player_id].status == "free"
    assert session.view().mode == "free"
    assert sum(envelope.type == "view.delta" for envelope in list(session.buffer)[marker:]) >= 3
