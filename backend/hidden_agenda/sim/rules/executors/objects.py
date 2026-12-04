"""Executors for physical actions decided by dice: picking a lock and stealing from a person (docs/04 §5.1, §16)."""

from hidden_agenda.content_schemas.models import EffectSpec
from hidden_agenda.core.models import Proposal
from hidden_agenda.sim.models import Event, PickFailed, PickFailure, RuleContext, StateChange
from hidden_agenda.sim.rules.checks import ability_state
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.effects import move_item, pick_door, trace_roll
from hidden_agenda.sim.rules.executors.base import register_executor

PICK_CARD = "pick_lock_bonus"
STEAL_TRACE = "trace.steal_from"
PERCEPTIVENESS_SCALE = 3


def contest(ctx: RuleContext, actor_score: int, opposing_score: int) -> bool:
    """Rolls an opposed skill contest on the `contest` random stream and returns whether the actor wins.

    Even scores win half the time; each point of difference shifts the chance by
    `rolls.contest_per_point` (docs/04 §16).
    """
    return ctx.rolls.chance(
        "contest", 0.5 + ctx.tuning.rolls.contest_per_point * (actor_score - opposing_score)
    )


def pick_chance(ctx: RuleContext, actor_id: str, door_id: str) -> float:
    """Returns the probability that the actor picks the door's lock.

    It grows with technical skill, gets a bonus if the actor's card has the `pick_lock_bonus`
    ability, and is lower for the isolation cell door.
    """
    rolls = ctx.tuning.rolls
    actor = ctx.world.actors[actor_id]
    bonus = rolls.pick_card_bonus if ability_state(ctx, actor_id, PICK_CARD) else 0
    chance = rolls.pick_base + rolls.pick_per_technical * (actor.skills.technical + bonus)
    return chance - rolls.isolation_pick_penalty if ctx.world.doors[door_id].cell else chance


@register_executor("pick_lock")
def pick_lock(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Rolls to pick a door's lock.

    On success the door is held open; on failure the attempt is recorded so the actor must wait
    before retrying, and the event's outcome is `failure`.
    """
    world = ctx.world
    door_id = proposal.params.door or ""
    actor = world.actors[proposal.actor]
    if ctx.rolls.chance("contest", pick_chance(ctx, actor.id, door_id)):
        spec = EffectSpec(effect="pick_door", door="$door")
        return [make_event(ctx, proposal, pick_door(ctx, proposal, spec, pending), [door_id])]
    failed: list[StateChange] = [
        PickFailed(failure=PickFailure(actor=actor.id, door=door_id, t=world.t))
    ]
    event = make_event(ctx, proposal, failed, [door_id], text="the lock held")
    return [event.model_copy(update={"outcome": "failure"})]


@register_executor("steal_from")
def steal_from(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Tries to take an item from the target: the thief's stealth against the target's perceptiveness.

    On success the thief takes the item and may leave a `handled_by` trace on it. A failed attempt
    is a `failure` event, which the target and anyone else present perceive.
    """
    world = ctx.world
    target = world.actors[proposal.params.target or ""]
    thief = world.actors[proposal.actor]
    targets = [target.id, proposal.params.item or ""]
    watchfulness = round(PERCEPTIVENESS_SCALE * target.traits.perceptiveness)
    if not contest(ctx, thief.skills.stealth, watchfulness):
        event = make_event(ctx, proposal, [], targets, text="caught reaching")
        return [event.model_copy(update={"outcome": "failure"})]
    take = EffectSpec(effect="move_item", item="$item", to="$actor")
    trace = EffectSpec(effect="trace_roll", item="$item", chance=STEAL_TRACE)
    changes = move_item(ctx, proposal, take, pending) + trace_roll(ctx, proposal, trace, pending)
    return [make_event(ctx, proposal, changes, targets)]
