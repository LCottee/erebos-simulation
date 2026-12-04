"""Executors for physical violence: restrain, release, incapacitate, sedate, kill, and the player's reaction.

An attack on the player never reaches these executors straight away. The tick pauses first and the
player gets one reaction (flee, resist, call for help or plead); the runtime carries out the attack
only if that reaction did not stop it (docs/04 §5.1, §16).
"""

from hidden_agenda.core.models import PendingReaction, Proposal, Relationship
from hidden_agenda.epistemics.models import RelationshipDelta
from hidden_agenda.sim.derived import door_between, door_passable, guard_of, human_id
from hidden_agenda.sim.models import (
    ActorImpaired,
    ActorMoved,
    ActorStatusChanged,
    AttackCooldown,
    CooldownSet,
    Event,
    ItemDestroyed,
    ReactionChanged,
    RuleContext,
    StateChange,
    TickPaused,
)
from hidden_agenda.sim.rules.checks import lethal_gate_failures, weapon_kind_of
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor
from hidden_agenda.sim.rules.executors.objects import contest

SEDATIVE = "sedative"
PLEAD_SUCCESS = "plead_success"


def attack_cooldown(ctx: RuleContext, attacker: str, target: str) -> list[StateChange]:
    """Stops the attacker from attacking the player again for `lethal.attack_cooldown_min` minutes.

    Applied after an attack on the player fails or is called off. Returns nothing when the target is
    an NPC.
    """
    if target != human_id(ctx.world):
        return []
    until = ctx.world.t + ctx.tuning.lethal.attack_cooldown_min
    return [CooldownSet(cooldown=AttackCooldown(attacker=attacker, target=target, until_t=until))]


def means_bonus(ctx: RuleContext, item_id: str | None) -> int:
    """Returns the attack bonus the weapon item gives (from `rolls.means_bonus`), or 0 with no weapon."""
    item = ctx.world.items.get(item_id or "")
    weapon_kind = weapon_kind_of(item.tags) if item is not None else None
    return ctx.tuning.rolls.means_bonus.get(weapon_kind, 0) if weapon_kind else 0


@register_executor("restrain")
def restrain(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Restrains the target for `rules.restrain_min` minutes or until someone releases them."""
    del pending
    target = proposal.params.target or ""
    until = ctx.world.t + ctx.tuning.rules.restrain_min
    change = ActorStatusChanged(actor=target, status="restrained", until_t=until, by=proposal.actor)
    return [make_event(ctx, proposal, [change], targets=[target])]


@register_executor("release")
def release(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Frees a restrained or detained target."""
    del pending
    target = proposal.params.target or ""
    return [
        make_event(
            ctx, proposal, [ActorStatusChanged(actor=target, status="free")], targets=[target]
        )
    ]


@register_executor("incapacitate")
def incapacitate(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Tries to knock the target out: a contest of the attacker's combat skill plus weapon bonus
    against the target's combat skill (docs/04 §16).

    A sedative is used up either way and, on success, leaves the target impaired after waking. A
    blow with another weapon can instead leave the target `critical` (dying), but only if every
    lethal gate (the conditions a kill would need) passes. On failure, an attack on the player puts
    the attacker on cooldown.
    """
    del pending
    world, tuning = ctx.world, ctx.tuning
    target = world.actors[proposal.params.target or ""]
    item_id = proposal.params.item or ""
    weapon_kind = weapon_kind_of(world.items[item_id].tags) or ""
    attacker = world.actors[proposal.actor]
    attack_score = attacker.skills.combat + means_bonus(ctx, item_id)
    changes: list[StateChange] = []
    if weapon_kind == SEDATIVE:
        changes.append(ItemDestroyed(item=item_id))
    if not contest(ctx, attack_score, target.skills.combat):
        changes += attack_cooldown(ctx, attacker.id, target.id)
        event = make_event(ctx, proposal, changes, targets=[target.id, item_id])
        return [event.model_copy(update={"outcome": "failure"})]
    minutes = tuning.rules.incapacitate_min.get(weapon_kind, tuning.rules.tick_min)
    until = world.t + minutes
    wounding = weapon_kind != SEDATIVE and not lethal_gate_failures(ctx, attacker.id, target.id)
    if wounding and ctx.rolls.chance("contest", tuning.rolls.critical_chance):
        changes.append(ActorStatusChanged(actor=target.id, status="critical"))
    else:
        changes.append(ActorStatusChanged(actor=target.id, status="incapacitated", until_t=until))
    if weapon_kind == SEDATIVE:
        changes.append(
            ActorImpaired(actor=target.id, until_t=until + tuning.rules.sedative_impaired_min)
        )
    return [make_event(ctx, proposal, changes, targets=[target.id, item_id])]


@register_executor("sedate")
def sedate(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Sedates a patient who is already held, so no contest is rolled.

    The dose is used up and the patient wakes impaired for `rules.sedative_impaired_min` minutes.
    """
    del pending
    rules = ctx.tuning.rules
    target = proposal.params.target or ""
    item_id = proposal.params.item or ""
    until = ctx.world.t + rules.incapacitate_min.get(SEDATIVE, rules.tick_min)
    changes: list[StateChange] = [
        ItemDestroyed(item=item_id),
        ActorStatusChanged(actor=target, status="incapacitated", until_t=until),
        ActorImpaired(actor=target, until_t=until + rules.sedative_impaired_min),
    ]
    return [make_event(ctx, proposal, changes, targets=[target, item_id])]


@register_executor("kill")
def kill(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Kills the target. The body stays where it fell."""
    del pending
    target = proposal.params.target or ""
    return [
        make_event(
            ctx, proposal, [ActorStatusChanged(actor=target, status="dead")], targets=[target]
        )
    ]


def help_responders(ctx: RuleContext, reaction: PendingReaction) -> list[str]:
    """Returns the NPCs who would answer the player's call for help, sorted by id.

    A responder is free to move, in or next to the room of the attack (within
    `rules.help_radius_hops`), not hostile to the player, and likes the player enough
    (docs/04 §16, `call_for_help`).
    """
    world, rules = ctx.world, ctx.tuning.rules
    player = human_id(world) or ""
    attack_room = world.locations[reaction.location]
    nearby_rooms = {attack_room.id} | (
        set(attack_room.adjacent) if rules.help_radius_hops >= 1 else set()
    )
    hostile = {
        cooldown.attacker
        for cooldown in world.attack_cooldowns
        if cooldown.target == player and cooldown.until_t > world.t
    }
    hostile |= {pending_reaction.attacker for pending_reaction in world.pending_reactions}
    responders: list[str] = []
    for actor in sorted(world.actors.values(), key=lambda a: a.id):
        if (
            actor.id == player
            or actor.id in hostile
            or actor.status != "free"
            or actor.location not in nearby_rooms
        ):
            continue
        affinity = ctx.minds.relationships.get(actor.id, {}).get(player, Relationship()).affinity
        if (
            affinity >= rules.help_min_affinity
            and actor.traits.empathy + affinity >= rules.help_min_will
        ):
            responders.append(actor.id)
    return responders


@register_executor("react")
def react(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Resolves the player's reaction to the first pending attack and unpauses the tick (docs/04 §16).

    The event's outcome tells the runtime what to do with the attack: `success` means it is stopped,
    `partial` that it is delayed a tick while responders arrive, and `failure` that it goes ahead.
    A plea is decided by `params.relent` (the attacker's recorded answer, when there is one), else
    by a roll against the attacker's plea disposition.
    """
    del pending
    world, rolls = ctx.world, ctx.tuning.rolls
    reaction, *remaining_reactions = world.pending_reactions
    player = world.actors[proposal.actor]
    attacker = world.actors[reaction.attacker]
    changes: list[StateChange] = []
    outcome = "failure"
    match proposal.params.choice:
        case "flee" if proposal.params.location in reaction.flee_destinations:
            guarded = guard_of(world, player.id) == attacker.id
            door = door_between(world, reaction.location, proposal.params.location or "")
            open_way = door is None or door_passable(world, door, player.id)
            if open_way and ctx.rolls.chance(
                "contest", rolls.flee_base - (rolls.flee_guarded_penalty if guarded else 0)
            ):
                changes.append(ActorMoved(actor=player.id, location=proposal.params.location or ""))
                outcome = "success"
        case "resist":
            attack_score = attacker.skills.combat + means_bonus(
                ctx, reaction.attack_proposal.params.item
            )
            if contest(ctx, player.skills.combat + rolls.resist_bonus, attack_score):
                outcome = "success"
        case "call_for_help":
            remaining_reactions = [
                reaction.model_copy(update={"responders": help_responders(ctx, reaction)}),
                *remaining_reactions,
            ]
            outcome = "partial"
        case "plead":
            relent = proposal.params.relent
            if relent is None:
                relent = ctx.rolls.chance("contest", plea_disposition(ctx, reaction))
            if relent:
                outcome = "success"
                changes += plea_moved(ctx, attacker.id, player.id)
        case _:
            pass
    if outcome == "success":
        changes += attack_cooldown(ctx, attacker.id, player.id)
    changes += [ReactionChanged(pending=remaining_reactions), TickPaused(paused=None)]
    event = make_event(ctx, proposal, changes, targets=[attacker.id], text=proposal.params.text)
    return [event.model_copy(update={"outcome": outcome})]


def plea_moved(ctx: RuleContext, attacker_id: str, player_id: str) -> list[StateChange]:
    """Returns how the attacker's feelings toward the player change after giving in to a plea.

    The amounts come from the `plead_success` relationship rule in content; nothing if it is absent.
    """
    rule = next((rule for rule in ctx.content.relationship_rules if rule.id == PLEAD_SUCCESS), None)
    if rule is None:
        return []
    return [
        RelationshipDelta(a=attacker_id, b=player_id, dim=dimension, delta=getattr(rule, dimension))
        for dimension in ("trust", "affinity", "fear")
        if getattr(rule, dimension) != 0.0
    ]


def plea_disposition(ctx: RuleContext, reaction: PendingReaction, earlier_pleas: int = 0) -> float:
    """Returns the probability (0 to 1) that the attacker stops when the player begs (docs/04 §16).

    It rises with the attacker's empathy and affinity for the player, falls with their stress, and
    shrinks by `plead.repeat_factor` for each earlier plea.
    """
    plead = ctx.tuning.plead
    attacker = ctx.world.actors[reaction.attacker]
    player = human_id(ctx.world) or ""
    affinity = ctx.minds.relationships.get(attacker.id, {}).get(player, Relationship()).affinity
    probability = (
        plead.base
        + plead.per_empathy * attacker.traits.empathy
        + plead.per_affinity * affinity
        - plead.per_stress * attacker.stress
        + plead.action_mod.get(reaction.action, 0.0)
    )
    return min(1.0, max(0.0, probability * plead.repeat_factor**earlier_pleas))


def reaction_odds(ctx: RuleContext, reaction: PendingReaction) -> dict[str, float]:
    """Returns, for each reaction choice, the chance it stops the attack.

    The API turns each chance into a rough odds word for the player, never a number.
    """
    world, rolls = ctx.world, ctx.tuning.rolls
    player = world.actors[human_id(world) or ""]
    attacker = world.actors[reaction.attacker]
    guarded = guard_of(world, player.id) == attacker.id
    skill_gap = player.skills.combat + rolls.resist_bonus - attacker.skills.combat
    skill_gap -= means_bonus(ctx, reaction.attack_proposal.params.item)
    return {
        "flee": rolls.flee_base - (rolls.flee_guarded_penalty if guarded else 0.0),
        "resist": min(1.0, max(0.0, 0.5 + rolls.contest_per_point * skill_gap)),
        "call_for_help": 1.0 if help_responders(ctx, reaction) else 0.0,
        "plead": plea_disposition(ctx, reaction),
    }
