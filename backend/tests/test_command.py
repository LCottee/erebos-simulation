"""Tests who commands the station, how command passes on, and the commander-only actions (docs/04 §8, §9).

Commander actions include lockdown, martial law, orders, granting access and assigning seats on the relief
aircraft. Security (Quinlan) can back a successor so they may take command while the commander is fit.
"""

from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal, step_tick
from hidden_agenda.sim.derived import door_passable
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

VAHL = "char:vahl"
BRANDT = "char:brandt"
QUINLAN = "char:quinlan"
HALE = "char:hale"
PLAYER = "char:player"


def station(place: str = "loc:control") -> RunContext:
    """Starts a run at 10:00 with Vahl in command and Vahl, Brandt, Quinlan and Hale together in one place."""
    builder = WorldBuilder.start()
    for actor in (VAHL, BRANDT, QUINLAN, HALE):
        builder = builder.at(actor, place)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 600
    ctx.state.world.command.commander = VAHL
    return ctx


def is_valid(ctx: RunContext, actor: str, def_id: str, **params: object) -> bool:
    """Checks whether the actor's proposed action passes validation."""
    return validate(ctx.rules(), proposal(actor, def_id, **params)).ok


def test_assume_command_is_illegal_while_the_commander_is_fine() -> None:
    """Brandt cannot assume command while Vahl is fit and nobody has backed Brandt."""
    ctx = station()

    assert not is_valid(ctx, BRANDT, "assume_command", text="I'm in charge.")


def test_assume_command_once_the_commander_is_incapacitated() -> None:
    """Brandt takes command once Vahl is incapacitated."""
    ctx = station()
    ctx.state.world.actors[VAHL].status = "incapacitated"

    run_proposal(ctx, proposal(BRANDT, "assume_command", text="I'm in charge."))

    assert ctx.state.world.command.commander == BRANDT


def test_security_backing_lets_a_successor_take_the_chair_and_clears_the_backing() -> None:
    """Quinlan's backing lets Brandt take command from a fit Vahl, and the backing is used up."""
    ctx = station()

    run_proposal(ctx, proposal(QUINLAN, "back_successor", target=BRANDT))
    backed = ctx.state.world.command.model_copy()
    run_proposal(ctx, proposal(BRANDT, "assume_command", text="By Quinlan's word."))
    command = ctx.state.world.command

    assert backed.backed_successor == BRANDT
    assert backed.backing_expires_t == 600 + ctx.tuning.rules.backing_expires_min
    assert command.commander == BRANDT
    assert command.backed_successor is None


def test_only_security_can_back_a_successor() -> None:
    """Hale, who is not security, cannot back a successor."""
    ctx = station()

    assert not is_valid(ctx, HALE, "back_successor", target=BRANDT)


def test_backing_expires() -> None:
    """A backing lapses after its time limit, and Brandt can no longer assume command."""
    ctx = station()
    run_proposal(ctx, proposal(QUINLAN, "back_successor", target=BRANDT))
    ctx.state.world.t += ctx.tuning.rules.backing_expires_min

    step_tick(ctx, None, TickPlan(proposals=[]))

    assert ctx.state.world.command.backed_successor is None
    assert not is_valid(ctx, BRANDT, "assume_command", text="Too late?")


def test_hand_over_command_is_for_the_commander_only() -> None:
    """Only the commander can hand over command."""
    ctx = station()

    refused = is_valid(ctx, HALE, "hand_over_command", target=BRANDT)
    run_proposal(ctx, proposal(VAHL, "hand_over_command", target=BRANDT))

    assert not refused
    assert ctx.state.world.command.commander == BRANDT


def test_lockdown_seals_doors_for_all_but_the_commander_once_and_lifts() -> None:
    """A lockdown seals doors for everyone but the commander, can be lifted, and can be used only once."""
    ctx = station()
    world = ctx.state.world
    door = world.doors["door:mess"]

    run_proposal(ctx, proposal(VAHL, "lockdown"))
    sealed = (door_passable(world, door, HALE), door_passable(world, door, VAHL))
    until = world.flags.lockdown_until_t
    run_proposal(ctx, proposal(VAHL, "lift_lockdown"))

    assert sealed == (False, True)
    assert until == 600 + ctx.tuning.rules.lockdown_max_min
    assert not world.flags.lockdown
    assert world.command.lockdown_used
    assert not is_valid(ctx, VAHL, "lockdown")


def test_lockdown_lifts_by_itself_at_its_timer() -> None:
    """A lockdown ends on its own when its maximum duration passes."""
    ctx = station()
    run_proposal(ctx, proposal(VAHL, "lockdown"))
    ctx.state.world.t += ctx.tuning.rules.lockdown_max_min

    step_tick(ctx, None, TickPlan(proposals=[]))

    assert not ctx.state.world.flags.lockdown


def test_martial_law_needs_security_assent() -> None:
    """The commander can declare martial law only after security agrees."""
    ctx = station()

    before = is_valid(ctx, VAHL, "declare_martial_law")
    run_proposal(ctx, proposal(QUINLAN, "assent_martial_law"))
    run_proposal(ctx, proposal(VAHL, "declare_martial_law"))

    assert not before
    assert ctx.state.world.flags.martial_law


def test_martial_law_lets_security_detain_anyone() -> None:
    """Under martial law security may detain someone who is not a suspect."""
    ctx = station()
    before = is_valid(ctx, QUINLAN, "detain", target=HALE)
    ctx.state.world.flags.martial_law = True

    assert not before
    assert is_valid(ctx, QUINLAN, "detain", target=HALE)


def test_an_order_is_recorded_for_its_target() -> None:
    """An order is stored with its issuer, target and text."""
    ctx = station()

    run_proposal(ctx, proposal(VAHL, "order", target=HALE, text="Stay in your quarters."))
    order = ctx.state.world.orders[-1]

    assert (order.issuer, order.target, order.text) == (VAHL, HALE, "Stay in your quarters.")


def test_the_commander_grants_and_revokes_access_but_not_command() -> None:
    """The commander can grant and revoke security access but not command access; others cannot grant at all."""
    ctx = station()

    run_proposal(ctx, proposal(VAHL, "grant_access", target=HALE, choice="security"))
    granted = "security" in ctx.state.world.actors[HALE].access
    run_proposal(ctx, proposal(VAHL, "revoke_access", target=HALE, choice="security"))

    assert granted
    assert "security" not in ctx.state.world.actors[HALE].access
    assert not is_valid(ctx, VAHL, "grant_access", target=HALE, choice="command")
    assert not is_valid(ctx, HALE, "grant_access", target=BRANDT, choice="science")


def test_a_seat_cannot_be_assigned_when_none_is_free() -> None:
    """With every seat taken, assigning Hale a seat fails until the commander strikes someone else's."""
    ctx = station()
    world = ctx.state.world
    world.manifest = [actor for actor in sorted(world.actors) if actor != HALE]

    full = is_valid(ctx, VAHL, "assign_seat", target=HALE)
    run_proposal(ctx, proposal(VAHL, "strike_seat", target=BRANDT))
    run_proposal(ctx, proposal(VAHL, "assign_seat", target=HALE))

    assert len(ctx.content.characters) == ctx.tuning.rules.max_seats + 1
    assert not full
    assert BRANDT not in world.manifest
    assert HALE in world.manifest
    
