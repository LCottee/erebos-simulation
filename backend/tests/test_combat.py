"""Tests violence and protection: guarding, restraining, incapacitating, critical wounds, killing, and the
player's chance to react to an attack (docs/04 §5.1, §16).
"""

import asyncio

from hidden_agenda.api.project import reaction_slice
from hidden_agenda.core.models import Relationship
from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.player import player_mode, player_options
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, run_proposal, step_tick
from hidden_agenda.sim.models import PlayerWarning
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"
QUINLAN = "char:quinlan"
BRANDT = "char:brandt"
WRENCH = "item:wrench"


def in_room(*actors: str, place: str = "loc:lab_b") -> RunContext:
    """Starts a run at 11:00 with the given actors in one location."""
    builder = WorldBuilder.start()
    for actor in actors:
        builder = builder.at(actor, place)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 660
    return ctx


def rolls_always(ctx: RunContext, succeed: bool) -> None:
    """Forces every chance roll to succeed or to fail."""
    ctx.rolls.min_p = ctx.rolls.max_p = 1.0 if succeed else 0.0


def armed_reyes(ctx: RunContext) -> None:
    """Gives Reyes the wrench and a combat skill high enough to win any fight."""
    world = ctx.state.world
    world.items[WRENCH].holder = REYES
    world.actors[REYES].skills = world.actors[REYES].skills.model_copy(update={"combat": 10})


def hostile(ctx: RunContext, actor: str, target: str) -> None:
    """Makes the actor strongly dislike the target."""
    ctx.state.minds.relationships.setdefault(actor, {})[target] = Relationship(affinity=-0.9)


def warned(ctx: RunContext, attacker: str) -> None:
    """Records that the attacker has threatened the player, which allows an attack on the player."""
    ctx.state.world.warnings.append(PlayerWarning(attacker=attacker, t=ctx.state.world.t, kind="threat"))


def attack(ctx: RunContext, def_id: str, **params: object) -> None:
    """Runs one tick in which Reyes proposes the given action."""
    step_tick(ctx, None, TickPlan(proposals=[proposal(REYES, def_id, **params)]))


def react(ctx: RunContext, choice: str, **params: object) -> None:
    """Submits the player's reaction to an attack (flee, resist, call for help or plead) and resolves it."""
    command = proposal(PLAYER, "react", choice=choice, **params).model_copy(update={"source": "player"})
    asyncio.run(advance(ctx, 0, command))


def test_a_guarded_target_cannot_be_attacked() -> None:
    """An attack on someone Quinlan is guarding is rejected."""
    ctx = in_room(QUINLAN, HALE, REYES)
    armed_reyes(ctx)
    run_proposal(ctx, proposal(QUINLAN, "guard", target=HALE))

    result = validate(ctx.rules(), proposal(REYES, "incapacitate", target=HALE, item=WRENCH))

    assert not result.ok


def test_a_restrained_player_only_has_speech_and_wait() -> None:
    """A restrained player is offered waiting but not moving, inspecting, searching or taking."""
    ctx = in_room(PLAYER, HALE)
    ctx.state.world.actors[PLAYER].status = "restrained"

    offered = {choice.option.def_id for choice in player_options(ctx)}

    assert "wait" in offered
    assert not offered & {"move", "inspect", "search", "take"}


def test_security_restrains_alone_and_releases() -> None:
    """Quinlan can restrain Hale without help and release Hale again."""
    ctx = in_room(QUINLAN, HALE)

    run_proposal(ctx, proposal(QUINLAN, "restrain", target=HALE))
    held = ctx.state.world.actors[HALE].status
    run_proposal(ctx, proposal(QUINLAN, "release", target=HALE))

    assert held == "restrained"
    assert ctx.state.world.actors[HALE].status == "free"


def test_sedated_detainee_wakes_detained_and_still_held() -> None:
    """A sedative temporarily incapacitates a held actor without erasing the detention."""
    ctx = in_room(BRANDT, HALE)
    world = ctx.state.world
    world.actors[HALE].status = "detained"
    world.actors[HALE].held_by = QUINLAN
    world.items["item:sedative_1"].holder = BRANDT

    run_proposal(ctx, proposal(BRANDT, "sedate", target=HALE, item="item:sedative_1"))
    asyncio.run(advance(ctx, ctx.tuning.rules.incapacitate_min["sedative"]))

    assert world.actors[HALE].status == "detained"
    assert world.actors[HALE].held_by == QUINLAN


def test_a_won_blow_incapacitates_or_wounds() -> None:
    """A won blow with a blunt weapon, without the lethal rolls, incapacitates for the blunt duration."""
    ctx = in_room(REYES, HALE)
    armed_reyes(ctx)
    rolls_always(ctx, succeed=False)

    [event] = run_proposal(ctx, proposal(REYES, "incapacitate", target=HALE, item=WRENCH))

    hale = ctx.state.world.actors[HALE]
    assert event.outcome == "success"
    assert hale.status == "incapacitated"
    assert hale.status_until_t == 660 + content().tuning.rules.incapacitate_min["blunt"]


def test_a_blow_wounds_only_when_the_lethal_gates_pass() -> None:
    """A blow from a hostile attacker whose lethal rolls succeed leaves the target critically wounded."""
    ctx = in_room(REYES, HALE)
    armed_reyes(ctx)
    rolls_always(ctx, succeed=True)
    hostile(ctx, REYES, HALE)

    run_proposal(ctx, proposal(REYES, "incapacitate", target=HALE, item=WRENCH))

    assert ctx.state.world.actors[HALE].status == "critical"


def test_an_untreated_critical_actor_dies_and_stabilise_saves_them() -> None:
    """A critical actor left untreated dies in time; one Brandt stabilises ends up incapacitated instead."""
    dying = in_room(BRANDT, HALE)
    dying.state.world.actors[HALE].status = "critical"
    dying.state.world.actors[HALE].critical_since_t = 660
    saved = in_room(BRANDT, HALE)
    saved.state.world.actors[HALE].status = "critical"
    saved.state.world.actors[HALE].critical_since_t = 660

    run_proposal(saved, proposal(BRANDT, "stabilise", target=HALE))
    for ctx in (dying, saved):
        asyncio.run(advance(ctx, content().tuning.rules.critical_to_dead_min))

    assert dying.state.world.actors[HALE].status == "dead"
    assert saved.state.world.actors[HALE].status == "incapacitated"


def test_killing_the_player_without_a_warning_is_refused() -> None:
    """An NPC cannot kill the player without first warning them."""
    ctx = in_room(REYES, PLAYER)
    armed_reyes(ctx)
    hostile(ctx, REYES, PLAYER)

    result = validate(ctx.rules(), proposal(REYES, "kill", target=PLAYER))

    assert not result.ok


def test_seeing_an_attack_warns_the_player() -> None:
    """A player who sees Reyes attack Hale gets an attack warning about Reyes."""
    ctx = in_room(REYES, HALE, PLAYER)
    armed_reyes(ctx)

    run_proposal(ctx, proposal(REYES, "incapacitate", target=HALE, item=WRENCH))

    assert [(warning.attacker, warning.kind) for warning in ctx.state.world.warnings] == [(REYES, "attack")]


def player_under_attack() -> RunContext:
    """Sets up the armed, hostile, already-warned Reyes alone with the player in the mess and trying to kill them."""
    ctx = in_room(REYES, PLAYER, place="loc:mess")
    for actor in ctx.state.world.actors.values():
        if actor.id not in {REYES, PLAYER}:
            actor.location = "loc:quarters"
    armed_reyes(ctx)
    hostile(ctx, REYES, PLAYER)
    warned(ctx, REYES)
    attack(ctx, "kill", target=PLAYER)
    return ctx


def test_a_warned_attack_pauses_the_tick_for_a_reaction() -> None:
    """An attack on a warned player pauses the game and offers the four reactions, with somewhere to flee."""
    ctx = player_under_attack()

    assert player_mode(ctx) == "reacting"
    assert ctx.state.world.actors[PLAYER].status == "free"
    choices = {choice.option.params.choice for choice in player_options(ctx)}
    assert choices == {"flee", "resist", "call_for_help", "plead"}
    reaction = reaction_slice(ctx)
    assert reaction is not None and reaction.attacker_id == REYES and "loc:corridor_a" in reaction.flee_destinations


def test_fleeing_to_an_adjacent_room_avoids_the_attack() -> None:
    """A successful flee moves the player next door unharmed and puts Reyes's attacks on cooldown."""
    ctx = player_under_attack()
    rolls_always(ctx, succeed=True)

    react(ctx, "flee", location="loc:corridor_a")

    world = ctx.state.world
    assert world.actors[PLAYER].status == "free"
    assert world.actors[PLAYER].location == "loc:corridor_a"
    assert any(cooldown.attacker == REYES and cooldown.target == PLAYER for cooldown in world.attack_cooldowns)
    assert player_mode(ctx) == "free"


def test_a_failed_plea_lets_the_attack_through() -> None:
    """A plea whose rolls fail lets the attack kill the player and end the run."""
    ctx = player_under_attack()
    ctx.rolls.min_p = ctx.rolls.max_p = 0.0

    react(ctx, "plead", text="Please, think of your family.")

    assert ctx.state.world.actors[PLAYER].status == "dead"
    assert ctx.runtime.ended


def test_calling_for_help_brings_a_responder_who_stops_the_attack() -> None:
    """Calling for help brings Brandt from next door, which stops the attack and puts Reyes on cooldown."""
    ctx = player_under_attack()
    world = ctx.state.world
    world.actors[BRANDT].location = "loc:corridor_a"
    world.actors[BRANDT].traits = world.actors[BRANDT].traits.model_copy(update={"empathy": 0.9})
    ctx.state.minds.relationships.setdefault(BRANDT, {})[PLAYER] = Relationship(affinity=0.2)

    react(ctx, "call_for_help")

    assert world.actors[BRANDT].location == "loc:mess"
    assert world.actors[PLAYER].status == "free"
    assert not world.pending_reactions
    assert any(cooldown.attacker == REYES for cooldown in world.attack_cooldowns)
