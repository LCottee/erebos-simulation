"""Tests actions done at the control-room terminal, such as cameras, logs, footage, messages and the radio
(docs/04 §5.2).

Most actions have one test where it is allowed and one where it is rejected. "Admin" means knowing the
system password (the `knows_password` secret).
"""

from hidden_agenda.core.models import Proposal, Proposition
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.sim.models import Event, LogRecord, SecretState
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"
QUINLAN = "char:quinlan"


def at_control(seed: int = 1, actor: str = PLAYER, t: int = 600) -> RunContext:
    """Starts a run with the actor in the control room at game time `t` (minutes since 00:00 day 1)."""
    ctx = new_run(content(), WorldBuilder.start().at(actor, "loc:control").build(), seed)
    ctx.state.world.t = t
    return ctx


def give_admin(ctx: RunContext, actor: str = PLAYER) -> None:
    """Gives the actor the system password secret, which grants admin rights at the terminal."""
    ctx.state.world.secrets["secret:knows_password"] = SecretState(id="secret:knows_password", holder=actor)


def only_event(events: list[Event]) -> Event:
    """Returns the single event in the list, failing if there is not exactly one."""
    [event] = events
    return event


def run_to_completion(ctx: RunContext, action: Proposal) -> list[Event]:
    """Runs an action; if it starts a timed activity, jumps to its end time and returns the finishing events."""
    events = run_proposal(ctx, action)
    activity = ctx.state.world.actors[action.actor].activity
    if activity is None:
        return events
    ctx.state.world.t = activity.ends_t
    return run_proposal(ctx, action.model_copy(update={"id": activity.action_id}))


def test_camera_toggle_switches_and_logs() -> None:
    """Toggling camera 04 takes it offline and logs the change."""
    ctx = at_control()

    event = only_event(run_proposal(ctx, proposal(PLAYER, "camera_toggle", cameras=["cam:04"])))

    assert event.outcome == "success"
    assert not ctx.state.world.cameras["cam:04"].online
    [log] = [record for record in ctx.state.world.logs if record.prop.predicate == "camera_set"]
    assert (log.prop.subject, log.prop.object) == ("cam:04", "offline")


def test_camera_toggle_needs_systems() -> None:
    """Toggling a camera without systems access is rejected."""
    ctx = at_control(actor=HALE)

    assert not validate(ctx.rules(), proposal(HALE, "camera_toggle", cameras=["cam:04"])).ok


def test_erase_footage_needs_systems_or_admin() -> None:
    """Erasing footage is rejected without access, and with admin rights it erases the window without logging it."""
    ctx = at_control(actor=HALE)
    erase = proposal(HALE, "erase_footage", cameras=["cam:05"], t_from=120, t_to=240)
    assert not validate(ctx.rules(), erase).ok

    give_admin(ctx, HALE)
    run_to_completion(ctx, erase)

    [wiped] = ctx.state.world.erased
    assert (wiped.camera, wiped.by, wiped.logged) == ("cam:05", HALE, False)


def test_forge_log_needs_admin_and_writes_a_forged_line() -> None:
    """Forging a log needs admin rights and writes one forged entry in the middle of the chosen window."""
    ctx = at_control()
    forge = proposal(PLAYER, "forge_log", target=REYES, location="loc:cold_store", t_from=120, t_to=240)
    assert validate(ctx.rules(), forge).reason == "failed has_admin"

    give_admin(ctx)
    run_to_completion(ctx, forge)

    [line] = [record for record in ctx.state.world.logs if record.forged]
    assert (line.prop.subject, line.prop.predicate, line.prop.object, line.t) == (
        "item:keycard_reyes",
        "door_open",
        "loc:cold_store",
        180,
    )


def forged_world(seed: int) -> RunContext:
    """Starts a run whose logs are six forged door entries placing Reyes in the cold store."""
    ctx = at_control(seed=seed)
    prop = Proposition(predicate="was_at", subject=REYES, object="loc:cold_store", t_from=150)
    ctx.state.world.logs = [
        LogRecord(
            id=f"log:{index}",
            t=150 + index,
            source="door",
            prop=prop,
            text_key="door_badge",
            forged=True,
        )
        for index in range(6)
    ]
    return ctx


def audited(seed: int) -> list[str]:
    """Has the player audit the forged logs and returns the subjects the player now knows were forged."""
    ctx = forged_world(seed)
    run_to_completion(ctx, proposal(PLAYER, "audit_logs", t_from=120, t_to=240))
    facts = ctx.state.minds.facts
    return sorted(
        str(facts[entry.fact_id].prop.subject)
        for entry in ctx.state.minds.knowledge.get(PLAYER, [])
        if facts[entry.fact_id].prop.predicate == "forged"
    )


def test_audit_detection_comes_from_the_seeded_stream() -> None:
    """The same seed detects the same forgeries, and detection varies with the rolls."""
    first, again = audited(3), audited(3)

    assert first == again
    assert 0 < len(first) < 6 or audited(4) != first


def test_audit_needs_systems_or_the_ability() -> None:
    """Auditing logs needs systems access or the audit ability: Hale has neither and is rejected, Quinlan is allowed."""
    ctx = at_control(actor=HALE)
    audit = proposal(HALE, "audit_logs", t_from=120, t_to=240)
    assert not validate(ctx.rules(), audit).ok

    quinlan = at_control(actor=QUINLAN)
    assert validate(quinlan.rules(), proposal(QUINLAN, "audit_logs", t_from=120, t_to=240)).ok


def test_review_recording_shows_what_the_tape_caught_except_erased_stretches() -> None:
    """Reviewing camera 04's tape for the night shows the player that Hale went into Lab B."""
    builder = WorldBuilder.start().at(HALE, "loc:corridor_a").at(PLAYER, "loc:control")
    ctx = new_run(content(), builder.build(), 1)
    world = ctx.state.world
    world.t = 120
    run_proposal(ctx, proposal(HALE, "move", location="loc:lab_b"))
    world.t = 130
    run_proposal(ctx, proposal(HALE, "move", location="loc:corridor_a"))
    world.t = 600

    run_to_completion(ctx, proposal(PLAYER, "review_recording", cameras=["cam:04"], t_from=120, t_to=240))

    facts = ctx.state.minds.facts
    seen = {
        (facts[entry.fact_id].prop.subject, facts[entry.fact_id].prop.object)
        for entry in ctx.state.minds.knowledge[PLAYER]
        if entry.channel == "feed"
    }
    assert (HALE, "loc:lab_b") in seen


def test_review_cost_scales_with_the_window() -> None:
    """Reviewing a two-hour window takes time proportional to its length."""
    ctx = at_control()
    review = proposal(PLAYER, "review_recording", cameras=["cam:04"], t_from=120, t_to=240)

    run_proposal(ctx, review)

    activity = ctx.state.world.actors[PLAYER].activity
    assert activity is not None
    rules = ctx.tuning.rules
    expected = 120 // rules.review_span_min * rules.review_min_per_span
    assert activity.ends_t - activity.started_t == expected - rules.tick_min


def test_send_and_spoof_message() -> None:
    """A sent message shows its real sender; spoofing needs admin rights and shows the chosen fake sender."""
    ctx = at_control()
    run_proposal(ctx, proposal(PLAYER, "send_message", target=REYES, text="Meet me."))
    spoof = proposal(PLAYER, "spoof_message", target=REYES, successor=HALE, text="It was me.")
    assert validate(ctx.rules(), spoof).reason == "failed has_admin"

    give_admin(ctx)
    run_proposal(ctx, spoof)

    assert [(message.sender, message.shown_sender) for message in ctx.state.world.messages] == [
        (PLAYER, PLAYER),
        (PLAYER, HALE),
    ]


def test_radio_contact_plays_each_script_once() -> None:
    """Calling HQ plays its scripted reply the first time and nothing the second."""
    ctx = at_control()
    call = proposal(PLAYER, "radio_contact", choice="hq")

    first = only_event(run_proposal(ctx, call))
    second = only_event(run_proposal(ctx, call))

    assert first.text and "HQ" in first.text
    assert second.text is None


def test_radio_contact_needs_the_radio_up() -> None:
    """Radio contact is rejected while the radio is down."""
    ctx = at_control()
    ctx.state.world.flags.radio_up = False

    assert validate(ctx.rules(), proposal(PLAYER, "radio_contact", choice="hq")).reason == ("failed flag_is")


def test_trigger_alarm_is_station_wide_and_cools_down() -> None:
    """An alarm is heard across the station and cannot be triggered again until its cooldown ends."""
    ctx = at_control()
    alarm = proposal(PLAYER, "trigger_alarm", choice="fire")

    event = only_event(run_proposal(ctx, alarm))

    assert {perception.actor for perception in event.perceived_by} >= {HALE, REYES}
    assert ctx.state.world.flags.alarm_cooldown_until == 600 + ctx.tuning.rules.alarm_cooldown_min
    assert validate(ctx.rules(), alarm).reason == "failed flag_is"


def test_watch_feed_points_the_player_channels() -> None:
    """Watching a feed sets the cameras the player is watching."""
    ctx = at_control()

    run_proposal(ctx, proposal(PLAYER, "watch_feed", cameras=["cam:02"]))

    assert ctx.state.world.player_channels.cameras == ["cam:02"]
