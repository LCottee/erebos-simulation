"""Tests action effects, the named building blocks that action definitions use to change the world (docs/04 §5.0).

Each test calls one effect directly, applies its state changes as an event, and checks the resulting world.
"""

from collections.abc import Mapping

from hidden_agenda.api.project import logs_read
from hidden_agenda.content_schemas.models import EffectSpec
from hidden_agenda.core.models import ItemProperty, Proposition
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.ids import commit_ids
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal
from hidden_agenda.sim.apply import apply_event
from hidden_agenda.sim.models import AbilityState, Event, LogRecord, SecretState, StateChange
from hidden_agenda.sim.rules.common import Pending
from hidden_agenda.sim.rules.effects import EFFECTS
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"


def fresh_run(builder: WorldBuilder | None = None) -> RunContext:
    """Starts a run from the built world, or from the plain start-of-day world if no builder is given."""
    return new_run(content(), (builder or WorldBuilder.start()).build(), 1)


def effect(
    ctx: RunContext, actor: str, spec: Mapping[str, object], def_id: str = "wait", **params: object
) -> list[StateChange]:
    """Runs one effect, written as its YAML mapping, for the actor and applies its changes as a committed event.

    Returns:
        The state changes the effect produced, with their final ids.
    """
    changes = EFFECTS[str(spec["effect"])](
        ctx.rules(), proposal(actor, def_id, **params), EffectSpec.model_validate(spec), Pending()
    )
    event = commit_ids(
        Event(id="evt:pending", t=ctx.state.world.t, type="test", changes=changes), {}
    )
    apply_event(ctx.state, event)
    return event.changes


def test_destroy_item_leaves_the_remnant_its_definition_names() -> None:
    """Destroying the glove leaves the charred-scraps remnant its item definition names, still marked as Hale's."""
    ctx = fresh_run(WorldBuilder.start().at(HALE, "loc:lab_b"))
    world = ctx.state.world

    effect(ctx, HALE, {"effect": "destroy_item", "item": "item:glove_hale"})

    assert world.items["item:glove_hale"].destroyed
    [scraps] = [item for item in world.items.values() if item.kind == "remnant"]
    assert scraps.name == "Charred glove scraps"
    assert scraps.holder == "loc:lab_b"
    assert ItemProperty(key="owner", value=HALE) in scraps.properties


def test_destroy_item_without_a_remnant_leaves_nothing() -> None:
    """Destroying an item with no remnant adds no new item."""
    ctx = fresh_run()
    before = len(ctx.state.world.items)

    effect(ctx, PLAYER, {"effect": "destroy_item", "item": "item:spare_mic"})

    assert len(ctx.state.world.items) == before
    assert ctx.state.world.items["item:spare_mic"].destroyed


def test_create_item_ids_replay() -> None:
    """Creating an item in two identical runs gives it the same id, so replays match."""
    spec = {"effect": "create_item", "item": "item:spare_mic", "to": "loc:lab_b"}
    first = fresh_run()
    second = fresh_run()

    effect(first, PLAYER, spec)
    effect(second, PLAYER, spec)

    created = set(first.state.world.items) - set(content().items)
    assert created == set(second.state.world.items) - set(content().items)
    [item_id] = created
    assert first.state.world.items[item_id].holder == "loc:lab_b"


def test_add_item_property_names_the_actor() -> None:
    """Adding a fingerprint property with `$actor` fills in the acting character."""
    ctx = fresh_run()
    spec = {
        "effect": "add_item_property",
        "item": "$item",
        "property": {"key": "fingerprint", "value": "$actor"},
    }

    effect(ctx, HALE, spec, item="item:spare_mic")

    props = ctx.state.world.items["item:spare_mic"].properties
    assert ItemProperty(key="fingerprint", value=HALE) in props


def test_set_flag_plain_and_timed() -> None:
    """`set_flag` sets a plain value, or a time that many tuned minutes from now."""
    ctx = fresh_run()
    flags = ctx.state.world.flags

    effect(ctx, HALE, {"effect": "set_flag", "flag": "radio_up", "value": False})
    restore = {"effect": "set_flag", "flag": "power_restore_t", "value": "rules.brownout_min"}
    effect(ctx, HALE, restore)

    assert flags.radio_up is False
    assert flags.power_restore_t == ctx.state.world.t + ctx.tuning.rules.brownout_min


def test_broken_camera_cannot_be_switched_back_on() -> None:
    """A camera can be switched off and on, but once broken, switching it on does nothing."""
    ctx = fresh_run(WorldBuilder.start().at(HALE, "loc:lab_b"))
    camera_id = ctx.state.world.locations["loc:lab_b"].camera
    assert camera_id is not None

    effect(ctx, HALE, {"effect": "set_camera", "online": False}, cameras=[camera_id])
    assert not ctx.state.world.cameras[camera_id].online
    effect(ctx, HALE, {"effect": "set_camera", "online": True}, cameras=[camera_id])
    assert ctx.state.world.cameras[camera_id].online

    effect(ctx, HALE, {"effect": "break_camera"})
    switch_on = effect(ctx, HALE, {"effect": "set_camera", "online": True}, cameras=[camera_id])
    assert switch_on == []
    assert ctx.state.world.cameras[camera_id].broken
    assert not ctx.state.world.cameras[camera_id].online


def test_pick_door_holds_it_through_the_next_movement_band() -> None:
    """A picked door stays open for the tuned number of ticks plus the current one."""
    ctx = fresh_run()

    effect(ctx, HALE, {"effect": "pick_door", "door": "$door"}, door="door:office")

    door = ctx.state.world.doors["door:office"]
    rules = ctx.tuning.rules
    assert door.picked_until_t == ctx.state.world.t + rules.tick_min * (rules.pick_open_ticks + 1)


def test_set_access_grants_and_revokes() -> None:
    """`set_access` grants and then revokes the chosen access tag."""
    ctx = fresh_run()

    grant = {"effect": "set_access", "target": "$target", "value": True}
    revoke = {"effect": "set_access", "target": "$target", "value": False}

    effect(ctx, PLAYER, grant, target=REYES, choice="systems")
    assert "systems" in ctx.state.world.actors[REYES].access
    effect(ctx, PLAYER, revoke, target=REYES, choice="systems")
    assert "systems" not in ctx.state.world.actors[REYES].access


def test_suspicion_command_and_manifest_effects() -> None:
    """The effects set a suspicion level, hand over command (clearing any backing) and add a manifest seat."""
    ctx = fresh_run()
    world = ctx.state.world
    world.command.backed_successor = HALE

    suspect = {"effect": "set_suspicion", "target": "$target", "value": "suspect"}
    seat = {"effect": "set_manifest", "target": "$target", "value": True}

    effect(ctx, PLAYER, suspect, target=REYES)
    effect(ctx, PLAYER, {"effect": "set_command", "target": "$actor"})
    effect(ctx, PLAYER, seat, target=REYES)

    assert world.actors[REYES].suspicion == "suspect"
    assert world.command.commander == PLAYER
    assert world.command.backed_successor is None
    assert REYES in world.manifest


def test_order_and_spoofed_message() -> None:
    """An order is stored as issued, and a spoofed message shows the chosen fake sender."""
    ctx = fresh_run()
    world = ctx.state.world

    order = {"effect": "append_order", "target": "$target"}
    spoof = {"effect": "append_message", "target": "$target", "kind": "spoof"}

    effect(ctx, PLAYER, order, target=REYES, text="Stay in the mess.")
    effect(ctx, PLAYER, spoof, target=REYES, successor=HALE, text="Meet me at the hangar.")

    [issued] = world.orders
    assert (issued.issuer, issued.target, issued.text) == (PLAYER, REYES, "Stay in the mess.")
    [message] = world.messages
    assert (message.sender, message.shown_sender, message.recipient) == (PLAYER, HALE, REYES)


def test_open_meeting_assembles_and_starts_the_cooldown() -> None:
    """Opening a meeting starts assembly in the mess and the meeting cooldown."""
    ctx = fresh_run(WorldBuilder.start().at(HALE, "loc:mess"))
    world = ctx.state.world

    effect(ctx, HALE, {"effect": "open_meeting"})

    assert world.meeting is not None
    assert (world.meeting.phase, world.meeting.location, world.meeting.caller) == (
        "assembling",
        "loc:mess",
        HALE,
    )
    assert world.meeting.opens_t == world.t + ctx.tuning.meeting.assembly_min
    assert world.flags.meeting_cooldown_until == world.t + ctx.tuning.rules.meeting_cooldown_min


def test_expose_secret_records_it_and_states_a_fact() -> None:
    """Exposing a secret adds it to the exposed list and creates the fact of who holds it."""
    ctx = fresh_run()
    ctx.state.world.secrets["secret:debt"] = SecretState(id="secret:debt", holder=REYES)

    effect(ctx, PLAYER, {"effect": "expose_secret"}, secret="secret:debt")

    assert "secret:debt" in ctx.state.world.exposed_secrets
    props = [
        (fact.prop.predicate, fact.prop.subject, fact.prop.object)
        for fact in ctx.state.minds.facts.values()
    ]
    assert ("has_secret", REYES, "secret:debt") in props


def test_erased_log_line_is_never_read() -> None:
    """An erased log entry is skipped when the player reads the logs."""
    builder = WorldBuilder.start().at(PLAYER, "loc:control").access(PLAYER, "systems")
    ctx = fresh_run(builder)
    world = ctx.state.world
    line = Proposition(predicate="door_set", subject="door:office", object="unlocked", t_from=0)
    world.logs = [
        LogRecord(id="log:1", t=10, source="terminal", text_key="door_set", prop=line),
        LogRecord(id="log:2", t=20, source="terminal", text_key="door_set", prop=line),
    ]

    effect(ctx, PLAYER, {"effect": "erase_log"}, record="log:1")
    run_proposal(ctx, proposal(PLAYER, "read_logs", t_from=0, t_to=120))

    assert world.logs[0].erased
    assert [line.id for line in logs_read(ctx)] == ["log:2"]


def test_erase_footage_is_logged_unless_admin() -> None:
    """Erasing footage is logged, unless the eraser has admin rights."""
    ctx = fresh_run()
    world = ctx.state.world
    spec = {"effect": "erase_footage"}

    effect(ctx, PLAYER, spec, cameras=["cam:04"], t_from=120, t_to=240)
    world.secrets["secret:knows_password"] = SecretState(id="secret:knows_password", holder=PLAYER)
    effect(ctx, PLAYER, spec, cameras=["cam:04"], t_from=300, t_to=320)

    assert [(window.t_from, window.t_to, window.logged) for window in world.erased] == [
        (120, 240, True),
        (300, 320, False),
    ]


def test_use_ability_spends_one_use() -> None:
    """`use_ability` takes one use off the ability."""
    ctx = fresh_run()
    hale = ctx.state.world.actors[HALE]
    hale.abilities = [AbilityState(ability_id="guard", uses_left=2)]

    effect(ctx, HALE, {"effect": "use_ability", "ability": "guard"})

    assert hale.abilities[0].uses_left == 1


def test_start_activity_and_set_status() -> None:
    """`start_activity` sets an activity lasting the given minutes, and `set_status` restrains for a set time."""
    ctx = fresh_run()
    world = ctx.state.world

    effect(ctx, HALE, {"effect": "start_activity", "minutes": 60}, target=REYES)
    restrain = {"effect": "set_status", "target": "$target", "status": "restrained", "for_min": 30}
    effect(ctx, HALE, restrain, target=REYES)

    activity = world.actors[HALE].activity
    assert activity is not None and activity.ends_t == world.t + 60
    assert world.actors[REYES].status == "restrained"
    assert world.actors[REYES].status_until_t == world.t + 30
