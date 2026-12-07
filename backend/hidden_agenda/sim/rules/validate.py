"""Validates and executes proposed actions: the single path every NPC and player action goes through.

A proposal is an actor's request to perform an action with bound parameters. `validate` checks it
against the true world state, then `execute` returns the events that record its outcome; only those
events change the world (docs/04 §5.0, AGENTS.md invariant 8).
"""

from hidden_agenda.content_schemas.models import ActionDef
from hidden_agenda.core.models import Proposal
from hidden_agenda.epistemics.models import KnowledgeAdded, KnowledgeEntry
from hidden_agenda.sim.derived import door_between
from hidden_agenda.sim.models import (
    AbilityUsed,
    Activity,
    ActorActivity,
    ChannelsSet,
    Event,
    PlayerChannels,
    RuleContext,
    StateChange,
    ValidationResult,
)
from hidden_agenda.sim.rules.checks import CHECKS, ability_ready, run_check
from hidden_agenda.sim.rules.common import (
    Pending,
    action_cost,
    current_fact,
    fact_added,
    make_event,
    ticks_for,
)
from hidden_agenda.sim.rules.effects import run_effects
from hidden_agenda.sim.rules.executors import EXECUTORS
from hidden_agenda.sim.rules.legal import UNBOUND_KINDS, bound_value, param_values, who_allowed

STARTED_SUFFIX = ".started"
TARGET_FIELDS = ("target", "item", "location", "container", "door")
DOOR_FAILURE_REASON = "failed door_state"


def validate(ctx: RuleContext, proposal: Proposal) -> ValidationResult:
    """Checks a proposal against the true world state.

    Confirms the action definition exists, the actor may use it, any ability it spends is ready,
    every parameter value is available, and every precondition passes.

    Returns:
        A result with `ok` set, and on failure a short `reason` such as "failed same_room".
    """
    definition = ctx.content.actions.get(proposal.def_id)
    reason: str | None
    if definition is None:
        reason = f"unknown action {proposal.def_id}"
    elif proposal.actor not in ctx.world.actors or not who_allowed(ctx, definition, proposal.actor):
        reason = "not allowed"
    elif definition.uses and not ability_ready(ctx, proposal.actor, definition.uses.ability_id):
        reason = "failed uses_left"
    else:
        reason = unavailable_param_reason(ctx, definition, proposal)
        if reason is None:
            failed = next(
                (
                    check.check
                    for check in definition.preconditions
                    if check.check not in CHECKS or not run_check(ctx, proposal, check, None)
                ),
                None,
            )
            reason = f"failed {failed}" if failed is not None else None
    return ValidationResult(ok=reason is None, reason=reason)


def unavailable_param_reason(ctx: RuleContext, definition: ActionDef, proposal: Proposal) -> str | None:
    """Returns a reason if a parameter value is not currently available in the true world, or None if all are.

    Free text must fit the definition's length limit, cameras must all be listable, and every other
    bound value must be one its source lists now.
    """
    for param in definition.params:
        if param.kind in UNBOUND_KINDS:
            limit = definition.text_param.max_length if definition.text_param else 0
            available = len(proposal.params.text or "") <= limit
        elif param.kind == "camera":
            allowed = set(param_values(ctx, proposal.actor, param, None))
            available = bool(proposal.params.cameras) and set(proposal.params.cameras) <= allowed
        else:
            value = bound_value(proposal.params, param, ctx)
            optional = param.optional and value is None
            available = optional or value in param_values(ctx, proposal.actor, param, None)
        if not available:
            return f"{param.name} is not available"
    return None


def finishes_activity(ctx: RuleContext, proposal: Proposal) -> bool:
    """Checks whether this proposal is the final step of the actor's current multi-tick activity."""
    activity = ctx.world.actors[proposal.actor].activity
    return activity is not None and proposal.id is not None and activity.action_id == proposal.id


def execute(ctx: RuleContext, proposal: Proposal) -> list[Event]:
    """Executes a validated proposal and returns the events it produces, without changing the world.

    An action longer than one tick first only starts an activity (a `<action>.started` event). At the
    activity's last tick the runtime proposes it again with the same id, and this call then applies the
    action's effects and clears the activity. A successful action that uses an ability spends one use.
    """
    definition = ctx.content.actions[proposal.def_id]
    tick_min = ctx.tuning.rules.tick_min
    ticks = ticks_for(action_cost(definition, proposal, ctx.world, ctx.tuning), tick_min)
    finishing = finishes_activity(ctx, proposal)
    controls_channels = any(effect.effect == "set_channels" for effect in definition.effects)
    if ticks > 1 and not finishing:
        activity = Activity(
            action_id=proposal.id or "",
            action_def_id=definition.id,
            params=proposal.params,
            started_t=ctx.world.t,
            ends_t=ctx.world.t + (ticks - 1) * tick_min,
            intent_id=proposal.intent_id,
            source=proposal.source,
        )
        changes: list[StateChange] = [ActorActivity(actor=proposal.actor, activity=activity)]
        if controls_channels:
            changes.append(ChannelsSet(channels=PlayerChannels(cameras=proposal.params.cameras)))
        started = make_event(ctx, proposal, changes, targets=[])
        return [started.model_copy(update={"type": definition.id + STARTED_SUFFIX})]
    pending = Pending()
    if definition.executor is not None:
        events = EXECUTORS[definition.executor](ctx, proposal, pending)
    else:
        targets = [value for field in TARGET_FIELDS if isinstance(value := getattr(proposal.params, field), str)]
        events = [make_event(ctx, proposal, run_effects(ctx, proposal, pending), targets=targets)]
    if finishing and events:
        cleared: list[StateChange] = [ActorActivity(actor=proposal.actor, activity=None)]
        events[0] = events[0].model_copy(update={"changes": [*cleared, *events[0].changes]})
    if finishing and controls_channels and events:
        events[0] = events[0].model_copy(
            update={"changes": [*events[0].changes, ChannelsSet(channels=PlayerChannels())]}
        )
    if definition.uses and events and events[0].outcome != "failure":
        spent = AbilityUsed(actor=proposal.actor, ability_id=definition.uses.ability_id)
        events[0] = events[0].model_copy(update={"changes": [*events[0].changes, spent]})
    return events


def locked_door_knowledge(ctx: RuleContext, proposal: Proposal, result: ValidationResult) -> list[StateChange]:
    """Returns the changes that teach a mover the door blocking its move is locked.

    The result is a new `door_seen <door> locked` fact plus a sight entry in the mover's private
    knowledge, or an empty list if the proposal did not fail on a door.
    """
    destination = proposal.params.location
    if result.reason != DOOR_FAILURE_REASON or destination is None:
        return []
    door = door_between(ctx.world, ctx.world.actors[proposal.actor].location, destination)
    if door is None:
        return []
    fact = fact_added(current_fact(ctx, "door_seen", door.id, "locked"), Pending())
    entry = KnowledgeEntry(fact_id=fact.fact.id, channel="sight", t=ctx.world.t)
    return [fact, KnowledgeAdded(actor=proposal.actor, entry=entry)]


def failure_event(ctx: RuleContext, proposal: Proposal, result: ValidationResult) -> Event:
    """Returns the event recording a proposal that failed validation, with the reason as its text.

    If the proposal was finishing an activity, the activity ends. A move stopped by a locked door
    teaches the mover that the door is locked (docs/00_decisions.md, Q-12).
    """
    changes: list[StateChange] = locked_door_knowledge(ctx, proposal, result)
    if finishes_activity(ctx, proposal):
        changes.append(ActorActivity(actor=proposal.actor, activity=None))
    event = make_event(ctx, proposal, changes, targets=[], text=result.reason)
    return event.model_copy(update={"outcome": "failure"})
