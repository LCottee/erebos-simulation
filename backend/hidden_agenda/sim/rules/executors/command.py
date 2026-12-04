"""Executors for chain-of-command actions that change several command fields or flags at once (docs/04 §9).

The command state tracks who commands the station, who is backed to succeed them, whether security
has agreed to martial law, and whether the once-per-run veto and lockdown have been used.
"""

from hidden_agenda.core.models import Proposal
from hidden_agenda.sim.models import CommandChanged, Event, FlagSet, RuleContext, StateChange
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor


@register_executor("back_successor")
def back_successor(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Backs the target as the next commander for `rules.backing_expires_min` minutes."""
    del pending
    target = proposal.params.target or ""
    expires = ctx.world.t + ctx.tuning.rules.backing_expires_min
    command = ctx.world.command.model_copy(
        update={"backed_successor": target, "backing_expires_t": expires}
    )
    return [make_event(ctx, proposal, [CommandChanged(command=command)], targets=[target])]


@register_executor("assent_martial_law")
def assent_martial_law(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Records the security officer's consent, which the commander needs to declare martial law."""
    del pending
    command = ctx.world.command.model_copy(update={"security_assents": True})
    return [make_event(ctx, proposal, [CommandChanged(command=command)], targets=[])]


@register_executor("lockdown")
def lockdown(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Seals every door to everyone but the commander for `rules.lockdown_max_min` minutes.

    Also records that the once-per-run lockdown has been used.
    """
    del pending
    until = ctx.world.t + ctx.tuning.rules.lockdown_max_min
    changes: list[StateChange] = [
        FlagSet(flag="lockdown", value=True),
        FlagSet(flag="lockdown_until_t", value=until),
        CommandChanged(command=ctx.world.command.model_copy(update={"lockdown_used": True})),
    ]
    return [make_event(ctx, proposal, changes, targets=[])]
