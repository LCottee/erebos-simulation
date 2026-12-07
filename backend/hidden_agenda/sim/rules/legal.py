"""Lists the actions an actor may choose, built only from what that actor knows (docs/04 §5.0).

NPCs never write free-form actions: they pick from this list of action options, each an action
definition with every parameter bound to a concrete value (e.g. `take` with `item:wrench`). Parameter
values come from the actor's `KnownWorld`, so an actor is never offered an item it has not found.
"""

import itertools

from hidden_agenda.content_schemas.models import ActionDef, CheckSpec, ParamDef
from hidden_agenda.core.models import ActionOption, ActionParams, Demand, KnownWorld, Proposal
from hidden_agenda.sim.demands import demand_key, demand_menu
from hidden_agenda.sim.derived import inventory, item_location, meeting_present
from hidden_agenda.sim.models import RuleContext
from hidden_agenda.sim.rules.checks import ability_ready, run_check

UNBOUND_KINDS = {"text"}
GONE_STATUSES = {"dead", "departed"}
BOOL_VALUES = ["true", "false"]
SPATIAL_SOURCES = {
    "own_inventory",
    "items_here",
    "items_held_here",
    "actors_here",
    "adjacent_locations",
    "containers_here",
    "doors_here",
    "doors_all",
    "cameras_all",
}


def who_allowed(ctx: RuleContext, definition: ActionDef, actor_id: str) -> bool:
    """Checks whether the action definition's `who` field (npc, player, commander, ...) lets this actor use it."""
    actor = ctx.world.actors[actor_id]
    human = actor.controller == "human"
    match definition.who:
        case "npc":
            allowed = not human
        case "player":
            allowed = human
        case "commander":
            allowed = ctx.world.command.commander == actor_id
        case "storyteller" | "system":
            allowed = False
        case "ability":
            unlocked_ids = {ability.ability_id for ability in actor.abilities if ability.unlocked}
            allowed = any(
                ability_def.def_id == definition.id
                for ability_id, ability_def in ctx.content.abilities.items()
                if ability_id in unlocked_ids
            )
        case _:
            allowed = True
    return allowed


def items_here(ctx: RuleContext, actor_id: str, known: KnownWorld | None) -> list[str]:
    """Returns the loose items in the actor's room: visible ones, plus hidden ones the actor has found.

    Items carried by people are excluded. With `known` None (the true world) every item in the room
    counts, which lets `validate` confirm the item is still there; with a KnownWorld, hidden items the
    actor has not found are left out.
    """
    world = ctx.world
    here = world.actors[actor_id].location
    return [
        item.id
        for item in sorted(world.items.values(), key=lambda entry: entry.id)
        if item_location(world, item.id) == here
        and item.holder != actor_id
        and item.holder not in world.actors
        and not item.destroyed
        and (known is None or item.concealment == 0 or known.item_holders.get(item.id) == item.holder)
    ]


def items_held_here(ctx: RuleContext, actor_id: str, known: KnownWorld | None) -> list[str]:
    """Returns the items that other people in the actor's room are carrying, as far as the actor knows.

    With `known` None (the true world) every carried item counts, which lets `validate` check the holder.
    """
    world = ctx.world
    here = world.actors[actor_id].location
    return sorted(
        item.id
        for item in world.items.values()
        if item.holder in world.actors
        and item.holder != actor_id
        and world.actors[item.holder].location == here
        and not item.destroyed
        and (known is None or known.item_holders.get(item.id) == item.holder)
    )


def param_values(ctx: RuleContext, actor_id: str, param: ParamDef, known: KnownWorld | None) -> list[str]:
    """Returns the candidate values for one action parameter, as strings, from the parameter's `source`.

    For example `items_here` lists item ids in the actor's room and `adjacent_locations` lists
    neighbouring room ids. Sources about people, secrets and evidence are handled by `social_values`.

    Args:
        known: The actor's beliefs, or None to list values from the true world (used by `validate`).
        actor_id: The actor id.
        ctx: The active run or rule context.
        param: The `param` input.
    """
    world = ctx.world
    if param.source in SPATIAL_SOURCES:
        return spatial_values(ctx, actor_id, param, known)
    match param.source:
        case "fixed_list":
            values = list(param.options)
        case "demand_menu":
            values = [demand_key(demand) for demand in demand_menu(world, actor_id, known)]
        case None if param.kind == "window":
            values = [slot.name for slot in ctx.content.time_slots if slot.t_to <= world.t]
        case None if param.kind == "bool":
            values = list(BOOL_VALUES)
        case _:
            values = social_values(ctx, actor_id, param, known)
    return values


def spatial_values(ctx: RuleContext, actor_id: str, param: ParamDef, known: KnownWorld | None) -> list[str]:
    """Returns values for parameters sourced from the station map or its contents."""
    world = ctx.world
    here = world.actors[actor_id].location
    match param.source:
        case "own_inventory":
            values = inventory(world, actor_id)
        case "items_here":
            values = items_here(ctx, actor_id, known)
        case "items_held_here":
            values = items_held_here(ctx, actor_id, known)
        case "actors_here":
            present = known.occupants if known is not None else list(world.actors)
            values = sorted(other for other in present if world.actors[other].location == here and other != actor_id)
        case "adjacent_locations":
            values = sorted(world.locations[here].adjacent)
        case "containers_here":
            values = sorted(container.id for container in world.containers.values() if container.location == here)
        case "doors_here":
            values = sorted(door.id for door in world.doors.values() if here in {door.a, door.b})
        case "doors_all":
            values = sorted(world.doors)
        case "cameras_all":
            values = sorted(world.cameras)
        case _:
            values = []
    return values


def social_values(
    ctx: RuleContext,
    actor_id: str,
    param: ParamDef,
    known: KnownWorld | None,
) -> list[str]:
    """Returns candidate parameter values for sources about people, secrets and evidence rather than the station map."""
    world, minds = ctx.world, ctx.minds
    match param.source:
        case "actors_reachable":
            statuses = (
                known.actor_statuses
                if known is not None
                else {actor.id: actor.status for actor in world.actors.values()}
            )
            values = sorted(
                other.id
                for other in world.actors.values()
                if other.id != actor_id and statuses.get(other.id) not in GONE_STATUSES
            )
        case "locations_all":
            values = sorted(world.locations)
        case "meeting_present":
            values = sorted(attendee for attendee in meeting_present(world) if attendee != actor_id)
        case "meeting_present_any":
            values = meeting_present(world)
        case "own_secrets":
            values = sorted(secret.id for secret in world.secrets.values() if secret.holder == actor_id)
        case "own_leverage":
            values = sorted(card.id for card in world.leverage.values() if card.holder == actor_id and not card.spent)
        case "own_evidence":
            seen = {record.record_id for record in minds.records_seen.get(actor_id, [])}
            values = sorted({*inventory(world, actor_id), *seen})
        case _:
            values = []
    return values


def bind(params: ActionParams, param: ParamDef, value: str, ctx: RuleContext) -> ActionParams:
    """Returns a copy of `params` with one parameter set from its string form, converted to the field's type.

    This is the inverse of `bound_value`; for example a `window` name becomes its `t_from`/`t_to` minutes.
    """
    match param.kind:
        case "window":
            slot = next(candidate for candidate in ctx.content.time_slots if candidate.name == value)
            updated = params.model_copy(update={"t_from": slot.t_from, "t_to": slot.t_to})
        case "camera":
            updated = params.model_copy(update={"cameras": [value]})
        case "minutes":
            updated = params.model_copy(update={"minutes": int(value)})
        case "bool":
            updated = params.model_copy(update={param.name: value == BOOL_VALUES[0]})
        case "demand":
            updated = params.model_copy(update={"demand": Demand.model_validate_json(value)})
        case "record" if value in ctx.world.items:
            updated = params.model_copy(update={"item": value})
        case _:
            updated = params.model_copy(update={param.name: value})
    return updated


def bound_value(params: ActionParams, param: ParamDef, ctx: RuleContext) -> str | None:
    """Returns the value bound to a parameter in the string form `param_values` lists, or None if unset."""
    match param.kind:
        case "window":
            slot = next(
                (
                    candidate
                    for candidate in ctx.content.time_slots
                    if (candidate.t_from, candidate.t_to) == (params.t_from, params.t_to)
                ),
                None,
            )
            value = slot.name if slot else None
        case "camera":
            value = params.cameras[0] if len(params.cameras) == 1 else None
        case "minutes":
            value = str(params.minutes) if params.minutes is not None else None
        case "bool":
            flag = getattr(params, param.name, None)
            value = None if flag is None else BOOL_VALUES[0] if flag else BOOL_VALUES[1]
        case "record":
            value = params.record or params.item
        case "demand":
            value = demand_key(params.demand) if params.demand else None
        case _:
            bound = getattr(params, param.name, None)
            value = bound if isinstance(bound, str) else None
    return value


def option_label(ctx: RuleContext, definition: ActionDef, proposal: Proposal) -> str:
    """Returns the human-readable label for an action option, filling the definition's label template.

    Entity ids in the parameters are replaced by display names, e.g. `char:okafor` becomes "Okafor".
    """
    world = ctx.world
    names = {
        **{actor.id: actor.name for actor in world.actors.values()},
        **{item.id: item.name for item in world.items.values()},
        **{loc.id: loc.name for loc in world.locations.values()},
    }
    values = {
        key: "" if value is None else names.get(str(value), str(value))
        for key, value in proposal.params.model_dump().items()
    }
    values["location"] = (
        values["location"] if proposal.params.location else names[world.actors[proposal.actor].location]
    )
    values["cameras"] = ", ".join(proposal.params.cameras)
    demand = proposal.params.demand
    if demand is not None:
        fields = demand.model_dump(exclude_none=True, exclude={"kind", "by_t"}).values()
        named = " ".join(names.get(str(field_value), str(field_value)) for field_value in fields)
        values["demand"] = f"{demand.kind.replace('_', ' ')} {named}".strip()
    return definition.label.format_map(values)


def binds_params(check: CheckSpec) -> bool:
    """Checks whether a precondition refers to a `$parameter`, so it must be run once per parameter binding."""
    return any(isinstance(value, str) and value.startswith("$") for value in check.model_dump().values())


def legal_actions(ctx: RuleContext, actor_id: str, known: KnownWorld) -> list[ActionOption]:
    """Returns every action option the actor may choose, from what it knows.

    For each action definition the actor may use, tries every combination of parameter values and
    keeps those whose preconditions pass, up to `options.max_bindings_per_def` per definition.
    Parameters are bound from the actor's KnownWorld and hidden checks read it, so an actor is never
    offered an action on an item it has not found; `validate` checks the true world when it runs.
    """
    max_bindings = ctx.tuning.options.max_bindings_per_def
    options: list[ActionOption] = []
    for def_id in sorted(ctx.content.actions):
        definition = ctx.content.actions[def_id]
        if definition.band == "instant" or not who_allowed(ctx, definition, actor_id):
            continue
        if definition.uses and not ability_ready(ctx, actor_id, definition.uses.ability_id):
            continue
        unbound_checks = [check for check in definition.preconditions if not binds_params(check)]
        unbound_proposal = Proposal(
            actor=actor_id,
            def_id=def_id,
            params=ActionParams(),
            intent_id=None,
            rationale=None,
            causes=[],
            source="strategic",
        )
        if not all(run_check(ctx, unbound_proposal, check, known) for check in unbound_checks):
            continue
        bound_checks = [check for check in definition.preconditions if binds_params(check)]
        bindable = [param for param in definition.params if param.kind not in UNBOUND_KINDS]
        candidates = [param_values(ctx, actor_id, param, known) for param in bindable]
        found = 0
        for combination in itertools.product(*candidates):
            params = ActionParams()
            for param, value in zip(bindable, combination, strict=True):
                params = bind(params, param, value, ctx)
            proposal = Proposal(
                actor=actor_id,
                def_id=def_id,
                params=params,
                intent_id=None,
                rationale=None,
                causes=[],
                source="strategic",
            )
            if found >= max_bindings:
                break
            if not all(run_check(ctx, proposal, check, known) for check in bound_checks):
                continue
            found += 1
            options.append(
                ActionOption(
                    option_id=f"{def_id}:{found}",
                    def_id=def_id,
                    params=params,
                    label=option_label(ctx, definition, proposal),
                    success=1.0,
                    risk=definition.utility.risk,
                    advances=definition.utility.advances,
                    entities=sorted(str(value) for value in combination),
                    targets_player=False,
                )
            )
    return options


def is_offered(ctx: RuleContext, proposal: Proposal, known: KnownWorld) -> bool:
    """Checks whether `legal_actions` could offer this proposal to the actor, ignoring the per-definition cap.

    Every bound parameter must be a value its source lists from what the actor knows, and every
    precondition must pass against the KnownWorld. Free text, claims and the camera list are checked
    by `validate`, not here. Instant actions and unknown definitions are always offered.
    """
    definition = ctx.content.actions.get(proposal.def_id)
    if definition is None or definition.band == "instant":
        return True
    actor_id = proposal.actor
    if not who_allowed(ctx, definition, actor_id):
        return False
    if definition.uses and not ability_ready(ctx, actor_id, definition.uses.ability_id):
        return False
    for param in definition.params:
        if param.kind in UNBOUND_KINDS or param.kind == "camera":
            continue
        value = bound_value(proposal.params, param, ctx)
        if param.optional and value is None:
            continue
        if value not in param_values(ctx, actor_id, param, known):
            return False
    return all(run_check(ctx, proposal, check, known) for check in definition.preconditions)
