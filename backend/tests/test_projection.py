"""Tests how events the player perceives are turned into what the client shows (docs/08 §7–§8).

Covers camera feed cues (who walks past a watched camera and what they carry), on-screen alerts, and
the list of tape reels with the time each will be overwritten.
"""

import asyncio

from hidden_agenda.api.project import alerts, feed_cues, new_alerts, reels
from hidden_agenda.core.models import ActionParams
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.turn import advance
from hidden_agenda.sim.models import PlayerWarning
from tests.builders import content

HALE = "char:hale"
SAMPLE = "item:sample_erb7"


def walk_into_lab(watching: list[str], carrying: bool = False) -> tuple[RunContext, int]:
    """Has Hale walk from corridor A into Lab B while the player watches the given cameras from the control room.

    Returns:
        The run, and the index of the first event logged after setup.
    """
    ctx = start_run(content(), 3, "Ash")
    world = ctx.state.world
    world.actors[ctx.player_id].location = "loc:control"
    world.actors[HALE].location = "loc:corridor_a"
    world.player_channels.cameras = watching
    if carrying:
        world.items[SAMPLE].holder = HALE
    start = len(ctx.events)
    tick = ctx.tuning.rules.tick_min
    ctx.scripts = [
        ScriptStep(
            at_t=world.t + tick,
            actor=HALE,
            def_id="move",
            params=ActionParams(location="loc:lab_b"),
        )
    ]
    asyncio.run(advance(ctx, 2 * tick))
    assert world.actors[HALE].location == "loc:lab_b"
    return ctx, start


def test_a_watched_camera_cues_an_npc_walking_through() -> None:
    """A watched camera on Hale's route gives one walking cue with nothing carried."""
    ctx, start = walk_into_lab(["cam:04"])

    cues = [cue for cue in feed_cues(ctx, ctx.events[start:]) if cue.actor_id == HALE]

    assert [(cue.camera, cue.anim) for cue in cues] == [("cam:04", "walk")]
    assert cues[0].carry_desc is None


def test_an_unwatched_camera_gives_no_cue() -> None:
    """Watching a camera that does not cover Hale's route gives no cue for Hale."""
    ctx, start = walk_into_lab(["cam:07"])

    assert [cue for cue in feed_cues(ctx, ctx.events[start:]) if cue.actor_id == HALE] == []


def test_a_carried_item_shows_its_look_never_its_name() -> None:
    """A cue for Hale carrying the sample describes "a metal case" and never names the sample."""
    ctx, start = walk_into_lab(["cam:04"], carrying=True)

    cue = next(cue for cue in feed_cues(ctx, ctx.events[start:]) if cue.actor_id == HALE)

    assert cue.anim == "carry"
    assert cue.carry_desc == "a metal case"
    assert SAMPLE not in cue.model_dump_json()
    assert "ERB-7" not in cue.model_dump_json()


def test_a_threat_alert_lasts_while_the_warning_is_valid() -> None:
    """A threat warning shows as a threat alert naming Hale, and disappears once the warning expires."""
    ctx = start_run(content(), 3, "Ash")
    world = ctx.state.world
    world.warnings = [PlayerWarning(attacker=HALE, t=world.t, kind="threat")]

    live = alerts(ctx)
    world.t += ctx.tuning.storyteller.warning_valid_min + 1

    assert [(alert.severity, alert.actor_id) for alert in live] == [("threat", HALE)]
    assert "threatened you" in live[0].text
    assert alerts(ctx) == []


def test_an_alarm_heard_anywhere_becomes_an_alert_without_naming_the_unseen_caller() -> None:
    """A fire alarm raised where the player cannot see becomes an alarm alert that names no one."""
    ctx = start_run(content(), 3, "Ash")
    world = ctx.state.world
    world.actors[HALE].location = "loc:control"
    start = len(ctx.events)
    tick = ctx.tuning.rules.tick_min
    ctx.scripts = [
        ScriptStep(
            at_t=world.t + tick,
            actor=HALE,
            def_id="trigger_alarm",
            params=ActionParams(choice="fire"),
        )
    ]
    asyncio.run(advance(ctx, 2 * tick))

    alarm = next(
        alert for alert in new_alerts(ctx, ctx.events[start:]) if alert.severity == "alarm"
    )

    assert alarm.actor_id is None
    assert alarm.text == "Station alarm sounding"


def test_reels_list_unexpired_blocks_with_their_overwrite_time() -> None:
    """Every camera lists reels; each covers past footage and is overwritten after the retention time."""
    ctx = start_run(content(), 3, "Ash")
    rules = ctx.tuning.rules
    world = ctx.state.world

    listed = [reel for reel in reels(ctx) if reel.camera == "cam:01"]

    assert listed[0].t_from == 0
    assert all(reel.overwrites_t == reel.t_to + rules.recording_retention_min for reel in listed)
    assert all(reel.overwrites_t > world.t and reel.t_from <= world.t for reel in listed)
    assert {reel.camera for reel in reels(ctx)} == set(world.cameras)
