"""Named precondition checks that action definitions in `content/actions/` list (docs/04 §5.0).

Each check answers one yes/no question about a proposed action, such as "is the target in the same
room?". A plain check reads only the actor's own state or the fixed station map. A hidden check
reads something the actor may not know, such as whether a door is locked or where an item is.
When listing an actor's options, hidden checks receive the actor's `KnownWorld` (what it believes)
and answer from that; when validating a proposal they receive None and answer from the true world.
"""

from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel, ConfigDict

from hidden_agenda.content_schemas.models import CheckSpec
from hidden_agenda.core.models import KnownWorld, Proposal, Relationship
from hidden_agenda.sim.demands import demand_fits
from hidden_agenda.sim.derived import (
    bugs_in,
    cell_door,
    door_between,
    door_locked_for,
    door_passable,
    guard_of,
    inventory,
    meeting_present,
    owed_favour,
)
from hidden_agenda.sim.models import AbilityState, RuleContext
from hidden_agenda.sim.rules.common import resolve_token

ADMIN_TAG = "admin"
SECURITY_TAG = "security"
LETHAL_TAG = "lethal"
MEANS_PREFIX = "means:"
CANNOT_ACT_STATUSES = {"dead", "incapacitated", "critical", "restrained", "detained", "departed"}
MEETING_VERDICT_ACTIONS = {"restrain", "detain"}
CheckFn = Callable[..., bool]
CheckFnType = TypeVar("CheckFnType", bound=CheckFn)


class CheckEntry(BaseModel):
    """A registered check function and whether it reads hidden state (and so takes a `KnownWorld`)."""

    model_config = ConfigDict(frozen=True)

    fn: CheckFn
    hidden: bool


CHECKS: dict[str, CheckEntry] = {}


def register_check(name: str, hidden: bool = False) -> Callable[[CheckFnType], CheckFnType]:
    """Returns a decorator that registers a check under the name action definitions use for it.

    Plain checks take `(ctx, proposal, spec)`; hidden ones also take `known: KnownWorld | None`.
    """

    def register(fn: CheckFnType) -> CheckFnType:
        CHECKS[name] = CheckEntry(fn=fn, hidden=hidden)
        return fn

    return register


def run_check(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Runs the check a check spec names and returns whether it passes.

    Args:
        known: The actor's beliefs about the world, or None to answer from the true world.
            Only hidden checks receive it.
        ctx: The active run or rule context.
        proposal: The proposal being resolved.
        spec: The check specification.
    """
    entry = CHECKS[spec.check]
    if entry.hidden:
        return entry.fn(ctx, proposal, spec, known)
    return entry.fn(ctx, proposal, spec)


@register_check("can_act")
def can_act(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor's status allows the action and it is not busy with a different activity."""
    del spec
    actor = ctx.world.actors[proposal.actor]
    definition = ctx.content.actions[proposal.def_id]
    activity = actor.activity
    busy = activity is not None and (proposal.id is None or activity.action_id != proposal.id)
    return actor.status in definition.allowed_statuses and not busy


@register_check("holds")
def holds(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the item."""
    item_id = resolve_token(spec.item, proposal)
    return item_id is not None and ctx.world.items[item_id].holder == proposal.actor


@register_check("under_item_limit")
def under_item_limit(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor can carry another item."""
    del spec
    actor = ctx.world.actors[proposal.actor]
    return len(inventory(ctx.world, actor.id)) < actor.item_limit


@register_check("at_terminal")
def at_terminal(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is in a room with a station computer terminal."""
    del spec
    return ctx.world.locations[ctx.world.actors[proposal.actor].location].has_terminal


@register_check("has_access")
def has_access(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds an access tag, or may operate a given door.

    Without `door`, the actor needs the spec's `tag`. With `door`, the actor needs that door's own
    access tag, or the `systems` tag if the door is not restricted.
    """
    access = ctx.world.actors[proposal.actor].access
    door_id = resolve_token(spec.door, proposal)
    if door_id is None:
        return spec.tag is not None and spec.tag in access
    door = ctx.world.doors[door_id]
    own_tag = door.required_access is not None and door.required_access in access
    return own_tag or ("systems" in access and not door.restricted)


@register_check("same_room", hidden=True)
def same_room(
    ctx: RuleContext,
    proposal: Proposal,
    spec: CheckSpec,
    known: KnownWorld | None,
) -> bool:
    """Checks that the target is in the same room as the actor."""
    target = resolve_token(spec.target, proposal)
    actors = ctx.world.actors
    if target is None or target not in actors:
        return False
    location = known.actor_locations.get(target) if known is not None else actors[target].location
    here = known.me.location if known is not None else actors[proposal.actor].location
    return location == here


@register_check("target_status", hidden=True)
def target_status(
    ctx: RuleContext,
    proposal: Proposal,
    spec: CheckSpec,
    known: KnownWorld | None,
) -> bool:
    """Checks that the target's status is one of `statuses`."""
    target = resolve_token(spec.target, proposal)
    if target is None:
        return False
    status = (
        known.actor_statuses.get(target)
        if known is not None
        else (ctx.world.actors[target].status if target in ctx.world.actors else None)
    )
    return status in spec.statuses


@register_check("not_avoided")
def not_avoided(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target is not currently refusing to talk to the player; NPCs are never refused."""
    target = resolve_token(spec.target, proposal) or ""
    human = ctx.world.actors[proposal.actor].controller == "human"
    return not human or ctx.world.avoiding.get(target, ctx.world.t) <= ctx.world.t


@register_check("in_conversation")
def in_conversation(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is part of the player's open conversation, as the player or the partner."""
    del spec
    conversation = ctx.world.conversation
    player = next((actor.id for actor in ctx.world.actors.values() if actor.controller == "human"), None)
    return conversation is not None and proposal.actor in {conversation.partner, player}


@register_check("door_state", hidden=True)
def door_state(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks a door: with `location`, that the actor can get there; with `door`, that its locked state is `value`.

    From a KnownWorld, a door the actor has no reading for passes, and otherwise its last seen state is used.
    """
    destination = resolve_token(spec.location, proposal)
    if destination is not None:
        return way_passable(ctx, proposal.actor, destination, known)
    door_id = resolve_token(spec.door, proposal)
    if door_id is None:
        return False
    if known is None:
        return door_locked_for(ctx.world, ctx.world.doors[door_id], None) == spec.value
    reading = known.door_locked.get(door_id)
    return reading is None or reading == spec.value


def way_passable(ctx: RuleContext, actor_id: str, destination: str, known: KnownWorld | None) -> bool:
    """Returns whether the actor can move from its current room into an adjacent `destination` room.

    From a KnownWorld, a door counts as passable unless the actor last saw it locked and lacks its tag.
    """
    world = ctx.world
    actor = world.actors[actor_id]
    door = door_between(world, actor.location, destination)
    if door is None:
        return destination in world.locations[actor.location].adjacent
    if known is None:
        return door_passable(world, door, actor.id)
    has_tag = door.required_access is not None and door.required_access in actor.access
    return not known.door_locked.get(door.id) or has_tag


@register_check("any_of", hidden=True)
def any_of(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks that at least one of the nested checks in `any_of` passes."""
    return any(run_check(ctx, proposal, nested, known) for nested in spec.any_of)


@register_check("item_not_tagged")
def item_not_tagged(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the item does not carry the tag (for example `indestructible`)."""
    item_id = resolve_token(spec.item, proposal)
    return item_id is not None and spec.tag not in ctx.world.items[item_id].tags


def evidence_names_target(ctx: RuleContext, evidence: str, target: str | None) -> bool:
    """Checks whether a piece of evidence points at the target.

    Args:
        evidence: An item id (matched on its properties, e.g. fingerprints), a station log line id,
            a recording's event id, or a fact id; for the last three the target must be the subject
            or object of the recorded proposition.
        target: An actor id such as `char:okafor`.
        ctx: The active run or rule context.
    """
    world, minds = ctx.world, ctx.minds
    if evidence in world.items:
        return any(prop.value == target for prop in world.items[evidence].properties)
    props = [line.prop for line in world.logs if line.id == evidence]
    fact_ids = [
        fact_id for recording in world.recordings if recording.event_id == evidence for fact_id in recording.facts
    ]
    if evidence in minds.facts:
        fact_ids.append(evidence)
    props += [minds.facts[fact_id].prop for fact_id in fact_ids if fact_id in minds.facts]
    return any(target in (prop.subject, prop.object) for prop in props)


@register_check("evidence_names")
def evidence_names(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the evidence in the `record` or `item` parameter points at the target."""
    evidence = proposal.params.record or proposal.params.item or ""
    return evidence_names_target(ctx, evidence, resolve_token(spec.target, proposal))


@register_check("at_location")
def at_location(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is at the location."""
    return ctx.world.actors[proposal.actor].location == resolve_token(spec.location, proposal)


@register_check("adjacent")
def adjacent(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the location is adjacent to the actor's room."""
    here = ctx.world.locations[ctx.world.actors[proposal.actor].location]
    return resolve_token(spec.location, proposal) in here.adjacent


@register_check("has_admin")
def has_admin(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor knows a secret tagged `admin`, i.e. the station admin password (docs/04 §4.2)."""
    del spec
    return any(
        secret.holder == proposal.actor and ADMIN_TAG in ctx.content.secrets[secret.id].tags
        for secret in ctx.world.secrets.values()
    )


@register_check("access_or_admin")
def access_or_admin(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the access tag or knows the admin password."""
    return spec.tag in ctx.world.actors[proposal.actor].access or has_admin(ctx, proposal, spec)


@register_check("skill_at_least")
def skill_at_least(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor's `skill` is at least `at_least`."""
    skills = ctx.world.actors[proposal.actor].skills
    return int(getattr(skills, spec.skill or "", 0)) >= (spec.at_least or 0)


@register_check("has_tag_item")
def has_tag_item(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor carries an intact item with the tag."""
    world = ctx.world
    return any(spec.tag in world.items[item_id].tags for item_id in inventory(world, proposal.actor))


@register_check("target_holds", hidden=True)
def target_holds(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks that the target holds the item; from a KnownWorld, where the actor last saw it."""
    target = resolve_token(spec.target, proposal)
    item_id = resolve_token(spec.item, proposal)
    if target is None or item_id is None:
        return False
    if known is not None:
        return known.item_holders.get(item_id) == target
    item = ctx.world.items[item_id]
    return item.holder == target and not item.destroyed


def ability_state(ctx: RuleContext, actor_id: str, ability_id: str | None) -> AbilityState | None:
    """Returns the actor's state for an unlocked ability with this id, or None if it has no such unlocked ability."""
    return next(
        (
            ability
            for ability in ctx.world.actors[actor_id].abilities
            if ability.ability_id == ability_id and ability.unlocked
        ),
        None,
    )


@register_check("access_or_ability")
def access_or_ability(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the access tag or the role-card ability (e.g. `audit_logs`, docs/04 §5.2)."""
    actor = ctx.world.actors[proposal.actor]
    return spec.tag in actor.access or ability_state(ctx, proposal.actor, spec.ability) is not None


@register_check("has_ability")
def has_ability(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor's role card has the ability and it is unlocked."""
    return ability_state(ctx, proposal.actor, spec.ability) is not None


def ability_ready(ctx: RuleContext, actor_id: str, ability_id: str | None) -> bool:
    """Checks that the actor's ability is unlocked, has uses left and is not on cooldown.

    An ability whose `uses_left` is None has unlimited uses.
    """
    ability = ability_state(ctx, actor_id, ability_id)
    if ability is None:
        return False
    ready = ability.ready_t is None or ability.ready_t <= ctx.world.t
    return ready and (ability.uses_left is None or ability.uses_left > 0)


@register_check("uses_left")
def uses_left(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the ability is unlocked, has uses left and is not on cooldown."""
    return ability_ready(ctx, proposal.actor, spec.ability)


def time_threshold(ctx: RuleContext, spec: CheckSpec) -> int:
    """Returns the spec's `at_least` game minute, or else the tuning value `value` names (e.g. `storyteller.act3_t`)."""
    if spec.at_least is not None:
        return spec.at_least
    section, _, key = str(spec.value).partition(".")
    return int(getattr(getattr(ctx.tuning, section), key))


@register_check("time_at_least")
def time_at_least(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the game clock has reached `at_least` (or the tuning value named in `value`)."""
    del proposal
    return ctx.world.t >= time_threshold(ctx, spec)


@register_check("flag_is")
def flag_is(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the station flag equals `value`.

    With no `value`, checks instead that a timer flag (a game minute) is unset or has passed.
    """
    del proposal
    current = getattr(ctx.world.flags, spec.flag or "")
    if spec.value is None:
        return current is None or (isinstance(current, int) and current <= ctx.world.t)
    return bool(current == spec.value)


@register_check("is_commander")
def is_commander(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is the station commander; `value: false` checks that they are not."""
    actor_commands = ctx.world.command.commander == proposal.actor
    return actor_commands if spec.value is None else actor_commands == bool(spec.value)


@register_check("target_access")
def target_access(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target holds the access tag in `tag` (a `$parameter`); `value: false` checks that they do not."""
    target = resolve_token(spec.target, proposal) or ""
    has_tag = resolve_token(spec.tag, proposal) in ctx.world.actors[target].access
    return has_tag if spec.value is None else has_tag == bool(spec.value)


@register_check("systems_admin")
def systems_admin(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the `systems` access tag and knows the admin password."""
    return "systems" in ctx.world.actors[proposal.actor].access and has_admin(ctx, proposal, spec)


@register_check("is_security")
def is_security(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the `security` access tag."""
    del spec
    return SECURITY_TAG in ctx.world.actors[proposal.actor].access


@register_check("commander_unable", hidden=True)
def commander_unable(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks that there is no commander or the commander cannot act (dead, restrained, etc.).

    From a KnownWorld, uses the commander's status as the actor last saw it.
    """
    del proposal, spec
    commander = ctx.world.command.commander
    if commander is None:
        return True
    status = known.actor_statuses.get(commander) if known is not None else ctx.world.actors[commander].status
    return status in CANNOT_ACT_STATUSES


@register_check("is_backed_successor")
def is_backed_successor(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is the crew-backed successor to command and that backing has not expired."""
    del spec
    command = ctx.world.command
    backing_active = command.backing_expires_t is None or command.backing_expires_t > ctx.world.t
    return command.backed_successor == proposal.actor and backing_active


@register_check("command_field")
def command_field(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the command-state field named in `field` is set; `value: false` checks that it is unset."""
    del proposal
    is_set = bool(getattr(ctx.world.command, spec.field or ""))
    return is_set if spec.value is None else is_set == bool(spec.value)


@register_check("on_manifest")
def on_manifest(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target (or the actor) has a seat on the relief flight; `value: false` checks they do not."""
    person = resolve_token(spec.target, proposal) or proposal.actor
    seated = person in ctx.world.manifest
    return seated if spec.value is None else seated == bool(spec.value)


@register_check("seats_free")
def seats_free(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the relief flight manifest has a free seat."""
    del proposal, spec
    return len(ctx.world.manifest) < ctx.tuning.rules.max_seats


@register_check("suspicion_is")
def suspicion_is(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target's public suspicion level is `level` (or one of `statuses`)."""
    target = resolve_token(spec.target, proposal) or proposal.actor
    level = ctx.world.actors[target].suspicion
    return level == spec.level if spec.level is not None else level in spec.statuses


@register_check("in_meeting")
def in_meeting(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that a crew meeting is in session and the actor attends; `statuses`, if given, lists allowed phases."""
    meeting = ctx.world.meeting
    if meeting is None or meeting.phase in {"assembling", "ended"}:
        return False
    phase_ok = not spec.statuses or meeting.phase in spec.statuses
    return phase_ok and proposal.actor in meeting_present(ctx.world)


@register_check("nomination_valid")
def nomination_valid(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor may still nominate someone at the meeting, with a legal target and charge.

    Rules (docs/04 §7.2): fewer than `meeting.max_nominations` have been heard; each actor nominates once
    and each target is nominated once; only a `clear` charge may name oneself, and it needs a target who is
    suspected or detained; `no_confidence` must name the commander and a different successor.
    """
    meeting = ctx.world.meeting
    params = proposal.params
    target = resolve_token(spec.target, proposal) or ""
    if (
        target not in ctx.world.actors
        or meeting is None
        or proposal.actor in meeting.nominated_by
        or target in meeting.nominated
    ):
        return False
    if len(meeting.passed) >= ctx.tuning.meeting.max_nominations:
        return False
    nominee = ctx.world.actors[target]
    match params.charge:
        case "clear":
            valid = nominee.suspicion != "clear" or nominee.status == "detained"
        case "no_confidence":
            successor = params.successor
            valid = target == ctx.world.command.commander and successor not in {None, target}
        case "suspect" | "guilty":
            valid = target != proposal.actor and nominee.suspicion != "guilty"
        case _:
            valid = target != proposal.actor
    return valid


@register_check("not_voted")
def not_voted(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that a nomination is being voted on and the actor has not voted yet."""
    del spec
    meeting = ctx.world.meeting
    current = meeting.current if meeting is not None else None
    return current is not None and proposal.actor not in {*current.votes_yes, *current.votes_no}


@register_check("meeting_adjournable")
def meeting_adjournable(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the meeting has been open for at least `meeting.min_adjourn_min` minutes."""
    del proposal, spec
    meeting = ctx.world.meeting
    return meeting is not None and ctx.world.t - meeting.opens_t >= ctx.tuning.meeting.min_adjourn_min


@register_check("veto_target")
def veto_target(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the meeting has a passed nomination that can be vetoed."""
    del proposal, spec
    meeting = ctx.world.meeting
    return meeting is not None and any(nomination.passed for nomination in meeting.passed)


@register_check("meeting_cooldown_clear")
def meeting_cooldown_clear(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that no meeting is running and the station-wide cooldown before the next meeting has passed."""
    del proposal, spec
    cooldown_until = ctx.world.flags.meeting_cooldown_until
    no_meeting = ctx.world.meeting is None or ctx.world.meeting.phase == "ended"
    return no_meeting and (cooldown_until is None or cooldown_until <= ctx.world.t)


@register_check("not_guarded", hidden=True)
def not_guarded(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks that no one but the actor is guarding the target (or the actor itself if there is no target).

    From a KnownWorld, a guard only counts if the actor can see them in the room.
    """
    target = resolve_token(spec.target, proposal) or proposal.actor
    guard = guard_of(ctx.world, target)
    if guard is None or guard == proposal.actor:
        return True
    return known is not None and guard not in known.occupants


@register_check("no_cooldown")
def no_cooldown(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is not on cooldown after a failed attack on the target (docs/04 §16)."""
    target = resolve_token(spec.target, proposal)
    return not any(
        cooldown.attacker == proposal.actor and cooldown.target == target and cooldown.until_t > ctx.world.t
        for cooldown in ctx.world.attack_cooldowns
    )


@register_check("no_pick_retry")
def no_pick_retry(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that at least `rules.pick_retry_min` minutes have passed since the actor last failed to pick this lock."""
    door = resolve_token(spec.door, proposal)
    wait = ctx.tuning.rules.pick_retry_min
    return not any(
        failure.actor == proposal.actor and failure.door == door and ctx.world.t - failure.t < wait
        for failure in ctx.world.pick_failures
    )


@register_check("no_own_bug")
def no_own_bug(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor has not already planted a listening bug in its current room."""
    del spec
    world = ctx.world
    return proposal.actor not in bugs_in(world, world.actors[proposal.actor].location)


def lethal_gate_failures(ctx: RuleContext, actor_id: str, target_id: str) -> list[str]:
    """Returns which lethal gates block the actor from killing the target (docs/04 §16, D-18).

    A kill needs all of: a lethal item (`means`); no free witness unless the target is restrained or
    incapacitated (`opportunity`); room under the per-run death cap (`death_cap`); not attacking the
    player too early (`too_early`); and, for NPCs only, a reason (`motive`) and a temperament (`trait`).

    Returns:
        The names of the failed gates; an empty list means the kill is allowed.
    """
    world = ctx.world
    actor, target = world.actors[actor_id], world.actors[target_id]
    lethal = ctx.tuning.lethal
    failed: list[str] = []
    if not any(LETHAL_TAG in world.items[item_id].tags for item_id in inventory(world, actor_id)):
        failed.append("means")
    witnesses = [
        other.id
        for other in world.actors.values()
        if other.id not in {actor_id, target_id} and other.status == "free" and other.location == actor.location
    ]
    if witnesses and target.status not in {"restrained", "incapacitated"}:
        failed.append("opportunity")
    dead_or_dying = sum(other.status in {"dead", "critical"} for other in world.actors.values())
    if dead_or_dying >= lethal.max_deaths_per_run:
        failed.append("death_cap")
    if target.controller == "human" and world.t < ctx.tuning.storyteller.no_attack_before_t:
        failed.append("too_early")
    if actor.controller == "human":
        return failed
    relationship = ctx.minds.relationships.get(actor_id, {}).get(target_id, Relationship())
    named_in_objective = any(
        target_id in objective.bindings.values()
        for objective in world.objectives.get(actor_id, [])
        if objective.status == "open"
    )
    hostile = relationship.affinity <= lethal.max_affinity or relationship.fear >= lethal.min_fear
    if not (named_in_objective or hostile):
        failed.append("motive")
    traits = actor.traits
    ruthless = traits.ambition >= lethal.ruthless_min_ambition and traits.empathy <= lethal.ruthless_max_empathy
    volatile = traits.volatility >= lethal.min_volatility or actor.stress >= lethal.min_stress
    if not (volatile or ruthless):
        failed.append("trait")
    return failed


@register_check("lethal_gates")
def lethal_gates(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that every lethal gate passes for this attacker and target (see `lethal_gate_failures`)."""
    target = resolve_token(spec.target, proposal)
    return target is not None and not lethal_gate_failures(ctx, proposal.actor, target)


@register_check("player_warned")
def player_warned(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target is not the player, or that the player was given fair warning (storyteller rule S6).

    No attack on the player is allowed before `storyteller.no_attack_before_t`. After that, the attacker
    must have warned the player within `storyteller.warning_valid_min` minutes, unless this is a
    restrain or detain of a player the meeting found guilty.
    """
    world = ctx.world
    target = resolve_token(spec.target, proposal)
    if target is None or world.actors[target].controller != "human":
        return True
    if world.t < ctx.tuning.storyteller.no_attack_before_t:
        return False
    enforcing_verdict = proposal.def_id in MEETING_VERDICT_ACTIONS and world.actors[target].suspicion in {
        "suspect",
        "guilty",
    }
    warning_valid_min = ctx.tuning.storyteller.warning_valid_min
    return enforcing_verdict or any(
        warning.attacker == proposal.actor and world.t - warning.t <= warning_valid_min for warning in world.warnings
    )


@register_check("has_means")
def has_means(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor holds the `item` parameter and it is a weapon tagged `means:<kind>`.

    The kinds are `sedative`, `blunt` and `sidearm`.
    """
    del spec
    item_id = proposal.params.item or ""
    item = ctx.world.items.get(item_id)
    held = item is not None and item.holder == proposal.actor and not item.destroyed
    return held and item is not None and weapon_kind_of(item.tags) is not None


def weapon_kind_of(tags: set[str]) -> str | None:
    """Returns the weapon kind from an item's `means:<kind>` tag (e.g. `sedative`), or None if it is not a weapon."""
    return next(
        (tag.removeprefix(MEANS_PREFIX) for tag in sorted(tags) if tag.startswith(MEANS_PREFIX)),
        None,
    )


@register_check("restrain_allowed")
def restrain_allowed(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor may restrain the target (docs/04 §5.1).

    Security staff may always restrain. Anyone else needs the target incapacitated, or a second free
    person in the room to help.
    """
    world = ctx.world
    target = resolve_token(spec.target, proposal) or ""
    actor = world.actors[proposal.actor]
    if SECURITY_TAG in actor.access or world.actors[target].status == "incapacitated":
        return True
    return any(
        other.status == "free" and other.location == actor.location and other.id not in {actor.id, target}
        for other in world.actors.values()
    )


@register_check("may_release")
def may_release(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor may release the target: security, the commander, or whoever restrained or detained them."""
    world = ctx.world
    target = world.actors[resolve_token(spec.target, proposal) or ""]
    actor = world.actors[proposal.actor]
    commander = world.command.commander == actor.id
    return SECURITY_TAG in actor.access or commander or target.held_by == actor.id


@register_check("reacting")
def reacting(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the simulation is paused waiting for the actor's reaction to an attack on it."""
    del spec
    world = ctx.world
    paused = world.paused_tick
    waiting = paused is not None and paused.reason == "reaction" and bool(world.pending_reactions)
    return waiting and world.pending_reactions[0].attack_proposal.params.target == proposal.actor


@register_check("demand_fits")
def demand_fits_check(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target is able to meet the demand in the `demand` parameter."""
    demand = proposal.params.demand
    target = resolve_token(spec.target, proposal)
    return demand is not None and target is not None and demand_fits(ctx.world, demand, target)


@register_check("leverage_on")
def leverage_on(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the leverage card in the `leverage` parameter is the actor's, unspent, and about the target."""
    card = ctx.world.leverage.get(proposal.params.leverage or "")
    target = resolve_token(spec.target, proposal)
    return card is not None and card.holder == proposal.actor and not card.spent and card.about == target


@register_check("owes_favour")
def owes_favour(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target owes the actor a favour that has not been called in."""
    target = resolve_token(spec.target, proposal)
    return owed_favour(ctx.world, proposal.actor, target or "") is not None


@register_check("item_tagged")
def item_tagged(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the item carries the tag."""
    item_id = resolve_token(spec.item, proposal)
    return item_id is not None and spec.tag in ctx.world.items[item_id].tags


@register_check("item_held_by", hidden=True)
def item_held_by(
    ctx: RuleContext,
    proposal: Proposal,
    spec: CheckSpec,
    known: KnownWorld | None,
) -> bool:
    """Checks that the optional `item` parameter, if set, is held by the target."""
    item_id = proposal.params.item
    target = resolve_token(spec.target, proposal)
    if item_id is None:
        return True
    holder = known.item_holders.get(item_id) if known is not None else ctx.world.items[item_id].holder
    return holder == target


@register_check("camera_broken_here")
def camera_broken_here(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor's room has a camera and it is broken."""
    del spec
    world = ctx.world
    camera = world.locations[world.actors[proposal.actor].location].camera
    return camera is not None and world.cameras[camera].broken


@register_check("camera_working_here")
def camera_working_here(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor's room has a working camera."""
    del spec
    world = ctx.world
    camera = world.locations[world.actors[proposal.actor].location].camera
    return camera is not None and not world.cameras[camera].broken


@register_check("continuing")
def continuing(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the proposal continues the actor's current activity, so the action is never started fresh."""
    del spec
    activity = ctx.world.actors[proposal.actor].activity
    return activity is not None and activity.action_id == proposal.id


@register_check("detain_allowed", hidden=True)
def detain_allowed(
    ctx: RuleContext,
    proposal: Proposal,
    spec: CheckSpec,
    known: KnownWorld | None,
) -> bool:
    """Checks that the actor may lock the target in the cell (docs/04 §7.3).

    Anyone may detain a restrained or incapacitated target. Security staff or the commander may also
    detain anyone publicly suspected or found guilty, or anyone at all under martial law.
    """
    world = ctx.world
    target_id = resolve_token(spec.target, proposal) or ""
    target = world.actors[target_id]
    status = known.actor_statuses.get(target_id) if known is not None else target.status
    if status in {"restrained", "incapacitated"}:
        return True
    actor = world.actors[proposal.actor]
    authority = SECURITY_TAG in actor.access or world.command.commander == actor.id
    return authority and (target.suspicion != "clear" or bool(world.flags.martial_law))


@register_check("can_escape")
def can_escape(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the actor is in the cell, the cell door's lock is picked, and the actor has not escaped before."""
    del spec
    world = ctx.world
    actor = world.actors[proposal.actor]
    door = cell_door(world)
    picked = door is not None and door.picked_until_t is not None and door.picked_until_t > world.t
    return picked and door is not None and actor.location == door.b and not actor.escaped


@register_check("target_not_helpless_player")
def target_not_helpless_player(ctx: RuleContext, proposal: Proposal, spec: CheckSpec) -> bool:
    """Checks that the target is not the player while they are unconscious or critically wounded (docs/04 §5.1)."""
    target_id = resolve_token(spec.target, proposal)
    if target_id is None:
        return True
    target = ctx.world.actors[target_id]
    return not (target.controller == "human" and target.status in {"incapacitated", "critical"})


@register_check("container_access", hidden=True)
def container_access(ctx: RuleContext, proposal: Proposal, spec: CheckSpec, known: KnownWorld | None) -> bool:
    """Checks that the actor has the access tag for the container, or for the container holding the item.

    Containers without a required tag pass. The required tag is visible on the container, so this reads
    the true world even when given a KnownWorld.
    """
    del known
    world = ctx.world
    container_id = resolve_token(spec.container, proposal)
    item_id = resolve_token(spec.item, proposal)
    if container_id is None and item_id is not None:
        container_id = world.items[item_id].holder
    container = world.containers.get(container_id or "")
    if container is None:
        return True
    required = container.required_access
    return required is None or required in world.actors[proposal.actor].access
