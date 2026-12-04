"""Tests the action precondition checks that content YAML names, such as `at_location` (docs/04 §5.0).

Each check gets at least one passing and one failing case.
"""

from collections.abc import Mapping

from hidden_agenda.content_schemas.models import CheckSpec
from hidden_agenda.core.models import ActionParams, Relationship
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.models import (
    AbilityState,
    Activity,
    AttackCooldown,
    PickFailure,
    PlayerWarning,
    SecretState,
)
from hidden_agenda.sim.rules.checks import lethal_gate_failures, run_check
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"


def run_at(builder: WorldBuilder, t: int | None = None) -> RunContext:
    """Starts a run from the built world, at game time `t` (minutes since 00:00 day 1) if given."""
    ctx = new_run(content(), builder.build(), 1)
    if t is not None:
        ctx.state.world.t = t
    return ctx


def check(ctx: RunContext, actor: str, spec: Mapping[str, object], **params: object) -> bool:
    """Runs one check, written as its YAML mapping, against the true world for the actor and parameters."""
    return run_check(
        ctx.rules(), proposal(actor, "wait", **params), CheckSpec.model_validate(spec), None
    )


def test_location_checks_compare_the_actors_room_and_its_neighbours() -> None:
    """`at_location` passes only for the actor's room and `adjacent` only for a neighbouring room."""
    ctx = run_at(WorldBuilder.start().at(HALE, "loc:corridor_a"))

    assert check(ctx, HALE, {"check": "at_location", "location": "loc:corridor_a"})
    assert not check(ctx, HALE, {"check": "at_location", "location": "loc:lab_b"})
    assert check(ctx, HALE, {"check": "adjacent", "location": "loc:quarters"})
    assert not check(ctx, HALE, {"check": "adjacent", "location": "loc:corridor_a"})


def test_has_admin_needs_an_admin_secret() -> None:
    """`has_admin` passes only for the holder of the system password secret."""
    ctx = run_at(WorldBuilder.start())
    assert not check(ctx, PLAYER, {"check": "has_admin"})

    ctx.state.world.secrets["secret:knows_password"] = SecretState(
        id="secret:knows_password", holder=PLAYER
    )

    assert check(ctx, PLAYER, {"check": "has_admin"})
    assert not check(ctx, HALE, {"check": "has_admin"})


def test_skill_and_tagged_item_checks() -> None:
    """`skill_at_least` compares the skill level, and `has_tag_item` passes only if the actor holds a tagged item."""
    ctx = run_at(WorldBuilder.start().give("item:sidearm", HALE))
    ctx.state.world.actors[HALE].skills.technical = 2

    assert check(ctx, HALE, {"check": "skill_at_least", "skill": "technical", "at_least": 2})
    assert not check(ctx, HALE, {"check": "skill_at_least", "skill": "technical", "at_least": 3})
    assert check(ctx, HALE, {"check": "has_tag_item", "tag": "lethal"})
    assert not check(ctx, REYES, {"check": "has_tag_item", "tag": "lethal"})


def test_target_holds_reads_truth_or_the_known_world() -> None:
    """`target_holds` sees Reyes's hidden mic in the true world but not in Hale's view of it."""
    ctx = run_at(WorldBuilder.start().give("item:spare_mic", REYES, concealment=3))
    spec = CheckSpec(check="target_holds", target="$target", item="$item")
    reyes_mic = proposal(HALE, "wait", target=REYES, item="item:spare_mic")

    assert run_check(ctx.rules(), reyes_mic, spec, None)
    known = build_known_world(ctx.state, HALE, None)
    assert not run_check(ctx.rules(), reyes_mic, spec, known)


def test_ability_checks_respect_uses_cooldown_and_unlocking() -> None:
    """Ability checks fail for an ability not held, with no uses left, still cooling down, or still locked."""
    ctx = run_at(WorldBuilder.start())
    hale = ctx.state.world.actors[HALE]
    hale.abilities = [AbilityState(ability_id="guard", uses_left=1)]

    assert check(ctx, HALE, {"check": "has_ability", "ability": "guard"})
    assert check(ctx, HALE, {"check": "uses_left", "ability": "guard"})
    assert not check(ctx, HALE, {"check": "has_ability", "ability": "eavesdrop"})

    hale.abilities = [AbilityState(ability_id="guard", uses_left=0)]
    assert not check(ctx, HALE, {"check": "uses_left", "ability": "guard"})
    hale.abilities = [AbilityState(ability_id="guard", ready_t=ctx.state.world.t + 5)]
    assert not check(ctx, HALE, {"check": "uses_left", "ability": "guard"})
    hale.abilities = [AbilityState(ability_id="guard", unlocked=False)]
    assert not check(ctx, HALE, {"check": "has_ability", "ability": "guard"})


def test_time_and_flag_checks() -> None:
    """`time_at_least` compares game time with a number or a tuning value; `flag_is` reads world flags."""
    ctx = run_at(WorldBuilder.start(), t=700)

    assert check(ctx, HALE, {"check": "time_at_least", "at_least": 700})
    assert not check(ctx, HALE, {"check": "time_at_least", "at_least": 701})
    assert not check(ctx, HALE, {"check": "time_at_least", "value": "storyteller.act3_t"})
    assert check(ctx, HALE, {"check": "flag_is", "flag": "lockdown", "value": False})
    assert check(ctx, HALE, {"check": "flag_is", "flag": "alarm_cooldown_until"})

    ctx.state.world.flags.alarm_cooldown_until = 710
    assert not check(ctx, HALE, {"check": "flag_is", "flag": "alarm_cooldown_until"})


def test_command_checks_follow_the_commander_and_backing() -> None:
    """Command checks track who commands, whether they can act, who is security and who is backed to succeed."""
    ctx = run_at(WorldBuilder.start().access(HALE, "security"))
    world = ctx.state.world
    commander = "char:okafor"
    assert check(ctx, PLAYER, {"check": "commander_unable"})
    world.command.commander = commander

    assert check(ctx, commander, {"check": "is_commander"})
    assert not check(ctx, PLAYER, {"check": "is_commander"})
    assert check(ctx, HALE, {"check": "is_security"})
    assert not check(ctx, PLAYER, {"check": "commander_unable"})
    unbacked = {"check": "command_field", "field": "backed_successor", "value": False}
    assert check(ctx, PLAYER, unbacked)

    world.actors[commander].status = "restrained"
    world.command.backed_successor = PLAYER
    world.command.backing_expires_t = world.t + 10

    assert check(ctx, PLAYER, {"check": "commander_unable"})
    assert check(ctx, PLAYER, {"check": "is_backed_successor"})
    assert not check(ctx, HALE, {"check": "is_backed_successor"})
    world.t += 10
    assert not check(ctx, PLAYER, {"check": "is_backed_successor"})


def test_manifest_seat_and_suspicion_checks() -> None:
    """Checks read who is on the manifest, whether a seat is free, and a target's suspicion level."""
    ctx = run_at(WorldBuilder.start())
    world = ctx.state.world
    world.manifest = [PLAYER]

    assert check(ctx, PLAYER, {"check": "on_manifest"})
    assert check(ctx, HALE, {"check": "on_manifest", "value": False})
    assert check(ctx, HALE, {"check": "seats_free"})
    world.manifest = [f"char:seat{seat}" for seat in range(ctx.tuning.rules.max_seats)]
    assert not check(ctx, HALE, {"check": "seats_free"})

    world.actors[REYES].suspicion = "suspect"
    suspect = {"check": "suspicion_is", "target": "$target", "level": "suspect"}
    guilty = {"check": "suspicion_is", "target": "$target", "level": "guilty"}
    assert check(ctx, HALE, suspect, target=REYES)
    assert not check(ctx, HALE, guilty, target=REYES)


def test_meeting_cooldown_check() -> None:
    """`meeting_cooldown_clear` fails while the meeting cooldown is running."""
    ctx = run_at(WorldBuilder.start())
    assert check(ctx, HALE, {"check": "meeting_cooldown_clear"})

    ctx.state.world.flags.meeting_cooldown_until = ctx.state.world.t + 1
    assert not check(ctx, HALE, {"check": "meeting_cooldown_clear"})


def test_not_guarded_hides_a_guard_out_of_sight() -> None:
    """`not_guarded` fails in truth once Hale guards Reyes, but passes in the view of a player who cannot see it."""
    builder = WorldBuilder.start().at(HALE, "loc:lab_b").at(REYES, "loc:lab_b")
    ctx = run_at(builder.at(PLAYER, "loc:corridor_a"))
    world = ctx.state.world
    spec = CheckSpec(check="not_guarded", target="$target")
    grab = proposal(PLAYER, "wait", target=REYES)
    assert run_check(ctx.rules(), grab, spec, None)

    world.actors[HALE].activity = Activity(
        action_id="act:g",
        action_def_id="guard",
        params=ActionParams(target=REYES),
        started_t=world.t,
        ends_t=world.t + 60,
        intent_id=None,
        source="script",
    )

    assert not run_check(ctx.rules(), grab, spec, None)
    assert run_check(ctx.rules(), grab, spec, build_known_world(ctx.state, PLAYER, None))


def test_attack_and_pick_cooldowns() -> None:
    """Attack and lock-pick cooldown checks fail while their cooldown runs, and pass again afterwards."""
    ctx = run_at(WorldBuilder.start())
    world = ctx.state.world

    assert check(ctx, HALE, {"check": "no_cooldown", "target": "$target"}, target=REYES)
    world.attack_cooldowns = [AttackCooldown(attacker=HALE, target=REYES, until_t=world.t + 5)]
    assert not check(ctx, HALE, {"check": "no_cooldown", "target": "$target"}, target=REYES)

    assert check(ctx, HALE, {"check": "no_pick_retry", "door": "$door"}, door="door:office")
    world.pick_failures = [PickFailure(actor=HALE, door="door:office", t=world.t)]
    assert not check(ctx, HALE, {"check": "no_pick_retry", "door": "$door"}, door="door:office")
    world.t += ctx.tuning.rules.pick_retry_min
    assert check(ctx, HALE, {"check": "no_pick_retry", "door": "$door"}, door="door:office")



def armed_hale_alone_with_player(t: int) -> RunContext:
    """Starts a run at game time `t` with a stressed, hostile Hale holding the sidearm, alone with the player in Lab B.
    """
    builder = WorldBuilder.start().at(HALE, "loc:lab_b").at(PLAYER, "loc:lab_b")
    for actor in content().characters:
        if actor not in {HALE, PLAYER}:
            builder = builder.at(actor, "loc:mess")
    ctx = run_at(builder.give("item:sidearm", HALE), t=t)
    ctx.state.world.actors[HALE].stress = 0.9
    ctx.state.minds.relationships.setdefault(HALE, {})[PLAYER] = Relationship(affinity=-0.9)
    return ctx


def test_kill_against_the_player_needs_the_time_and_a_warning() -> None:
    """Killing the player is too early before 10:00, and after it still needs the player to have been warned."""
    gates = {"check": "lethal_gates", "target": "$target"}
    warned = {"check": "player_warned", "target": "$target"}
    early = armed_hale_alone_with_player(t=595)

    assert lethal_gate_failures(early.rules(), HALE, PLAYER) == ["too_early"]
    assert not check(early, HALE, warned, target=PLAYER)

    late = armed_hale_alone_with_player(t=605)
    assert check(late, HALE, gates, target=PLAYER)
    assert not check(late, HALE, warned, target=PLAYER)

    late.state.world.warnings = [PlayerWarning(attacker=HALE, t=600, kind="threat")]
    assert check(late, HALE, warned, target=PLAYER)


def test_lethal_gates_name_what_fails() -> None:
    """An unarmed, calm Hale fails the lethal gates on means, motive and temperament, and each is named."""
    ctx = run_at(WorldBuilder.start().at(HALE, "loc:lab_b").at(REYES, "loc:lab_b"))

    failures = lethal_gate_failures(ctx.rules(), HALE, REYES)

    assert {"means", "motive", "trait"} <= set(failures)
    
