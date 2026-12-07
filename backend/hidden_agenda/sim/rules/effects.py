"""The effect library: small, named state changes that action definitions list in their YAML.

An action definition (`content/actions/`) says what an action does as a list of effect entries,
each naming an effect registered here plus its settings (an `EffectSpec`). Values such as
`$actor` or `$item` in those settings are tokens: they stand for the acting character or for a
parameter bound on the proposal. Each effect returns state changes; it never mutates the world
itself (docs/04 §5.0).
"""

from collections.abc import Callable
from typing import Literal, cast

from hidden_agenda.content_schemas.models import EffectSpec
from hidden_agenda.core.models import (
    ActorStatus,
    ItemProperty,
    Proposal,
    Proposition,
    StationFlagName,
    SuspicionLevel,
)
from hidden_agenda.epistemics.models import KnowledgeAdded, KnowledgeEntry
from hidden_agenda.sim.derived import door_between, item_location
from hidden_agenda.sim.models import (
    AbilityUsed,
    Activity,
    ActorAccess,
    ActorActivity,
    ActorMoved,
    ActorStatusChanged,
    ActorSuspicion,
    CameraBroken,
    CameraOnline,
    ChannelsSet,
    ClockSet,
    CommandChanged,
    DoorLocked,
    DoorPicked,
    ErasedWindow,
    FlagSet,
    FootageErased,
    Item,
    ItemCreated,
    ItemDestroyed,
    ItemMoved,
    ItemPropertyAdded,
    LogAppended,
    LogErased,
    LogRecord,
    ManifestChanged,
    Meeting,
    MeetingChanged,
    Message,
    MessageSent,
    Order,
    OrderIssued,
    PlayerChannels,
    RadioEntry,
    RadioReceived,
    RadioUsed,
    RuleContext,
    SecretExposed,
    StateChange,
)
from hidden_agenda.sim.rules.common import Pending, current_fact, fact_added, resolve_token

EffectFn = Callable[[RuleContext, Proposal, EffectSpec, Pending], list[StateChange]]
EFFECTS: dict[str, EffectFn] = {}
KEYCARD_KEY = "keycard_of"
CHANCE_PREFIX = "trace."
TUNING_PREFIX = "rules."
REMNANT_KIND = "remnant"
ADMIN_TAG = "admin"
SPOOF_KIND = "spoof"
HERE_TOKEN = "$here"


def register_effect(name: str) -> Callable[[EffectFn], EffectFn]:
    """Returns a decorator that adds an effect function to `EFFECTS` under the name YAML uses."""

    def wrap(effect: EffectFn) -> EffectFn:
        EFFECTS[name] = effect
        return effect

    return wrap


def run_effects(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[StateChange]:
    """Runs every effect listed in the proposal's action definition, in order.

    Returns:
        All their state changes concatenated, in effect order.
    """
    changes: list[StateChange] = []
    for spec in ctx.content.actions[proposal.def_id].effects:
        changes.extend(EFFECTS[spec.effect](ctx, proposal, spec, pending))
    return changes


def bound_value(token: str | None, proposal: Proposal) -> str:
    """Resolves a token the action definition guarantees is bound, such as `$item`.

    Raises:
        ValueError: If the proposal has no value for the token, which means the content is wrong.
    """
    value = resolve_token(token, proposal)
    if value is None:
        msg = f"{proposal.def_id}: effect param {token} is unbound"
        raise ValueError(msg)
    return value


@register_effect("move_actor")
def move_actor(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Moves the actor to the destination and records a `was_at` fact for it.

    If the door crossed has a badge reader (`logged`), it also writes a door log line naming the
    keycard the actor carries. An actor carrying no keycard leaves no log line.
    """
    world = ctx.world
    actor = world.actors[proposal.actor]
    destination = bound_value(spec.location, proposal)
    changes: list[StateChange] = [
        ActorMoved(actor=actor.id, location=destination),
        fact_added(current_fact(ctx, "was_at", actor.id, destination), pending),
    ]
    door = door_between(world, actor.location, destination)
    keycard = next(
        (
            item.id
            for item in sorted(world.items.values(), key=lambda i: i.id)
            if item.holder == actor.id and ItemProperty(key=KEYCARD_KEY, value=actor.id) in item.properties
        ),
        None,
    )
    if door is not None and door.logged and keycard is not None:
        prop = Proposition(subject=keycard, predicate="door_open", object=destination, t_from=world.t, t_to=world.t)
        record = LogRecord(id=pending.next("log"), t=world.t, source="door", prop=prop, text_key="door_open")
        changes.append(LogAppended(record=record))
    if actor.controller == "human":
        changes.append(ChannelsSet(channels=PlayerChannels()))
    return changes


@register_effect("move_item")
def move_item(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Moves an item to a new holder and records facts describing the move.

    The holder can be the actor (facts `took` and `has`), another actor (`has`), or a container
    or room (`planted` and `is_in`). The setting `to: $here` means the actor's current room.
    """
    item_id = bound_value(spec.item, proposal)
    actor_id = proposal.actor
    new_holder = ctx.world.actors[actor_id].location if spec.to == HERE_TOKEN else bound_value(spec.to, proposal)
    if new_holder == actor_id:
        new_props = [
            current_fact(ctx, "took", actor_id, item_id),
            current_fact(ctx, "has", actor_id, item_id),
        ]
    elif new_holder in ctx.world.actors:
        new_props = [current_fact(ctx, "has", new_holder, item_id)]
    else:
        new_props = [
            current_fact(ctx, "planted", actor_id, item_id),
            current_fact(ctx, "is_in", item_id, new_holder),
        ]
    moved: list[StateChange] = [ItemMoved(item=item_id, holder=new_holder, concealment=spec.concealment or 0)]
    return moved + [fact_added(prop, pending) for prop in new_props]


@register_effect("trace_roll")
def trace_roll(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Rolls whether the actor leaves a `handled_by` trace (physical evidence) on the item.

    NPCs roll with a bonus so their schemes are easier for the player to uncover. Returns nothing
    if the roll misses or the item already carries the actor's trace.
    """
    del pending
    item_id = bound_value(spec.item, proposal)
    trace = ItemProperty(key="handled_by", value=proposal.actor)
    if trace in ctx.world.items[item_id].properties or not trace_hit(ctx, proposal, spec.chance or ""):
        return []
    return [ItemPropertyAdded(item=item_id, property=trace)]


def trace_hit(ctx: RuleContext, proposal: Proposal, chance_key: str) -> bool:
    """Rolls whether an action leaves a trace, on the `contest` random stream.

    Args:
        chance_key: A `trace.<id>` key naming the base chance in `tuning.rolls.trace`. NPC actors
            add `rolls.npc_trace_bonus` to it.
        ctx: The active run or rule context.
        proposal: The proposal being resolved.
    """
    rolls = ctx.tuning.rolls
    bonus = rolls.npc_trace_bonus if ctx.world.actors[proposal.actor].controller != "human" else 0.0
    return ctx.rolls.chance("contest", rolls.trace[chance_key.removeprefix(CHANCE_PREFIX)] + bonus)


@register_effect("set_door")
def set_door(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Locks or unlocks a door's normal lock (lockdowns and picked locks are tracked separately)."""
    del ctx, pending
    return [DoorLocked(door=bound_value(spec.door, proposal), locked=bool(spec.locked))]


@register_effect("append_log")
def append_log(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Writes a terminal log line saying a door was locked or unlocked, or a camera switched.

    The line records only what changed, not who changed it. For a camera it records the state
    the camera is switching to (the opposite of its current state).
    """
    world = ctx.world
    if spec.door is not None:
        subject = bound_value(spec.door, proposal)
        predicate, state = "door_set", "locked" if spec.text_key == "door_locked" else "unlocked"
    else:
        subject = proposal.params.cameras[0]
        predicate, state = "camera_set", "offline" if world.cameras[subject].online else "online"
    prop = Proposition(subject=subject, predicate=predicate, object=state, t_from=world.t, t_to=world.t)
    record = LogRecord(
        id=pending.next("log"),
        t=world.t,
        source="terminal",
        prop=prop,
        text_key=spec.text_key or "",
    )
    return [LogAppended(record=record)]


ANALYSIS_SOURCE = "item_analysis"


@register_effect("grant_knowledge")
def grant_knowledge(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Tells only the actor a `has_property` fact for each property of the item.

    Properties marked `analysis_only` (for example a sample's lab readout) are included only
    when the effect's `source` is `item_analysis`.
    """
    item_id = bound_value(spec.item, proposal)
    return property_knowledge(ctx, proposal.actor, [item_id], spec.source == ANALYSIS_SOURCE, pending)


def property_knowledge(
    ctx: RuleContext,
    actor_id: str,
    item_ids: list[str],
    include_analysis_only: bool,
    pending: Pending,
) -> list[StateChange]:
    """Builds private `has_property` facts about the items that only the given actor learns.

    Args:
        include_analysis_only: Whether to include properties that only lab analysis reveals.
        actor_id: The actor id.
        ctx: The active run or rule context.
        item_ids: The item ids being considered.
        pending: The pending event accumulator.
    """
    property_defs = ctx.content.item_properties
    changes: list[StateChange] = []
    for item_id in item_ids:
        for prop in ctx.world.items[item_id].properties:
            if prop.key in property_defs and property_defs[prop.key].analysis_only and not include_analysis_only:
                continue
            fact = fact_added(current_fact(ctx, "has_property", item_id, prop.value), pending)
            entry = KnowledgeEntry(fact_id=fact.fact.id, channel="sight", t=ctx.world.t)
            changes += [fact, KnowledgeAdded(actor=actor_id, entry=entry)]
    return changes


@register_effect("grant_knowledge_of_kind")
def grant_knowledge_of_kind(
    ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending
) -> list[StateChange]:
    """Tells the actor the full analysis readout of every undestroyed item of `kind`.

    This models reading the research logs, which record every sample's analysis.
    """
    item_ids = sorted(item.id for item in ctx.world.items.values() if item.kind == spec.kind and not item.destroyed)
    return property_knowledge(ctx, proposal.actor, item_ids, True, pending)


@register_effect("repair_camera")
def repair_camera(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Repairs the camera in the actor's room and switches it back on; nothing if the room has none."""
    del spec, pending
    camera = ctx.world.locations[ctx.world.actors[proposal.actor].location].camera
    if camera is None:
        return []
    return [CameraBroken(camera=camera, broken=False), CameraOnline(camera=camera, online=True)]


@register_effect("set_channels")
def set_channels(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Sets which cameras the player's control-room monitors show."""
    del ctx, spec, pending
    return [ChannelsSet(channels=PlayerChannels(cameras=proposal.params.cameras))]


@register_effect("destroy_item")
def destroy_item(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Destroys the item, leaving behind a remnant (such as ashes) if its definition names one.

    The remnant appears where the item was and keeps its properties. With `chance`, the remnant
    may also pick up the destroyer's `handled_by` trace.
    """
    item_id = bound_value(spec.item, proposal)
    changes: list[StateChange] = [ItemDestroyed(item=item_id)]
    item_def = ctx.content.items.get(item_id)
    if item_def is not None and item_def.remnant is not None:
        remnant_location = item_location(ctx.world, item_id) or ctx.world.actors[proposal.actor].location
        item = ctx.world.items[item_id]
        properties = list(item.properties)
        trace = ItemProperty(key="handled_by", value=proposal.actor)
        if spec.chance and trace not in properties and trace_hit(ctx, proposal, spec.chance):
            properties.append(trace)
        remnant = Item(
            id=pending.next("item"),
            kind=REMNANT_KIND,
            name=item_def.remnant,
            holder=remnant_location,
            properties=properties,
        )
        changes.append(ItemCreated(item=remnant))
    return changes


@register_effect("create_item")
def create_item(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Creates a new item from the item definition named by `item`, held by the `to` holder."""
    template = ctx.content.items[bound_value(spec.item, proposal)]
    item = Item(
        id=pending.next("item"),
        kind=template.kind,
        name=template.name,
        holder=bound_value(spec.to, proposal),
        concealment=spec.concealment or 0,
        properties=list(template.properties),
        tags=set(template.tags),
    )
    return [ItemCreated(item=item)]


@register_effect("add_item_property")
def add_item_property(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Adds a property to the item. A property value of `$actor` becomes the actor's id."""
    del ctx, pending
    if spec.property is None:
        return []
    value = resolve_token(spec.property.value, proposal) or spec.property.value
    prop = ItemProperty(key=spec.property.key, value=value)
    return [ItemPropertyAdded(item=bound_value(spec.item, proposal), property=prop)]


@register_effect("set_flag")
def set_flag(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Sets a station-wide flag.

    For a timer flag, the value is a game time (minutes since 00:00 day 1): now plus `minutes`,
    or now plus the tuning duration a `rules.<key>` value names. Otherwise `value` is used as is.
    """
    del proposal, pending
    flag = cast(StationFlagName, spec.flag)
    if spec.minutes is not None:
        return [FlagSet(flag=flag, value=ctx.world.t + spec.minutes)]
    value = spec.value
    if isinstance(value, str) and value.startswith(TUNING_PREFIX):
        return [FlagSet(flag=flag, value=ctx.world.t + tuning_minutes(ctx, value))]
    return [FlagSet(flag=flag, value=value)]


def tuning_minutes(ctx: RuleContext, token: str) -> int:
    """Looks up a duration in `tuning.rules` from a `rules.<key>` token and returns it in minutes."""
    return int(getattr(ctx.tuning.rules, token.removeprefix(TUNING_PREFIX)))


@register_effect("set_camera")
def set_camera(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Switches a camera on or off, or toggles it when `online` is not given.

    The camera is the one named in the effect, else the first camera bound on the proposal. A broken
    camera cannot be switched on, so that case returns nothing.
    """
    del pending
    camera = bound_value(spec.camera, proposal) if spec.camera else proposal.params.cameras[0]
    online = bool(spec.online) if spec.online is not None else not ctx.world.cameras[camera].online
    if online and ctx.world.cameras[camera].broken:
        return []
    return [CameraOnline(camera=camera, online=online)]


@register_effect("break_camera")
def break_camera(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Breaks a camera so it stays offline until repaired.

    The camera is the one named in the effect, else the one in the actor's room. Returns nothing
    if there is no such camera.
    """
    del pending
    camera = resolve_token(spec.camera, proposal)
    if camera is None:
        camera = ctx.world.locations[ctx.world.actors[proposal.actor].location].camera
    if camera is None:
        return []
    return [CameraOnline(camera=camera, online=False), CameraBroken(camera=camera, broken=True)]


@register_effect("pick_door")
def pick_door(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Holds a picked door open long enough for the next round of movement (docs/04 §5.1).

    The door stays open for `rules.pick_open_ticks` ticks plus the current one.
    """
    del pending
    rules = ctx.tuning.rules
    until = ctx.world.t + rules.tick_min * (rules.pick_open_ticks + 1)
    return [DoorPicked(door=bound_value(spec.door, proposal), by=proposal.actor, until_t=until)]


@register_effect("set_access")
def set_access(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Grants (`value: true`) or revokes one access tag, the permission restricted doors check, for the target.

    The tag comes from the proposal's `choice` parameter, else the effect's `kind`.
    """
    del ctx, pending
    tag = proposal.params.choice or spec.kind or ""
    target = bound_value(spec.target, proposal)
    return [ActorAccess(actor=target, tag=tag, granted=bool(spec.value))]


@register_effect("erase_log")
def erase_log(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Flags the log record bound on the proposal as erased; nothing if no record is bound."""
    del ctx, spec, pending
    record = proposal.params.record
    return [LogErased(record_id=record)] if record else []


@register_effect("erase_footage")
def erase_footage(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Wipes a camera's recording for the bound time window (default: start of day until now).

    The wipe itself is logged unless the actor holds a secret tagged `admin` (hidden admin rights).
    """
    del spec
    params = proposal.params
    actor_has_admin = any(
        secret.holder == proposal.actor and ADMIN_TAG in ctx.content.secrets[secret.id].tags
        for secret in ctx.world.secrets.values()
    )
    window = ErasedWindow(
        camera=params.cameras[0],
        t_from=params.t_from or 0,
        t_to=params.t_to if params.t_to is not None else ctx.world.t,
        by=proposal.actor,
        logged=not actor_has_admin,
    )
    changes: list[StateChange] = [FootageErased(window=window)]
    if window.logged:
        changes.append(
            LogAppended(
                record=LogRecord(
                    id=pending.next("log"),
                    t=ctx.world.t,
                    source="terminal",
                    prop=Proposition(
                        subject=window.camera,
                        predicate="camera_set",
                        object="erased",
                        t_from=ctx.world.t,
                        t_to=ctx.world.t,
                    ),
                    text_key="footage_erased",
                )
            )
        )
    return changes


@register_effect("use_ability")
def use_ability(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Spends one use of an extra ability named in the effect.

    The ability in the action definition's own `uses` field is spent by the executor, not here.
    """
    del ctx, pending
    return [AbilityUsed(actor=proposal.actor, ability_id=spec.ability)] if spec.ability else []


@register_effect("start_activity")
def start_activity(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Starts a multi-tick activity for this action, lasting `minutes` (or a `rules.<key>` in `value`).

    When the activity finishes, the same action runs again to apply its result; on that second
    run the actor's activity already belongs to this action, so this effect returns nothing.
    """
    del pending
    actor = ctx.world.actors[proposal.actor]
    if actor.activity is not None and actor.activity.action_id == proposal.id:
        return []
    minutes = spec.minutes or tuning_minutes(ctx, str(spec.value))
    activity = Activity(
        action_id=proposal.id or "",
        action_def_id=proposal.def_id,
        params=proposal.params,
        started_t=ctx.world.t,
        ends_t=ctx.world.t + minutes,
        intent_id=proposal.intent_id,
        source=proposal.source,
    )
    return [ActorActivity(actor=actor.id, activity=activity)]


@register_effect("set_status")
def set_status(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Sets the status (such as `incapacitated`) of the target, or of the actor if no target is bound.

    The status lasts `for_min` minutes or the tuning duration a `rules.<key>` value names; with
    neither it has no end time.
    """
    del pending
    target = resolve_token(spec.target, proposal) or proposal.actor
    minutes = spec.for_min
    if minutes is None and isinstance(spec.value, str):
        minutes = tuning_minutes(ctx, spec.value)
    until = ctx.world.t + minutes if minutes is not None else None
    status = cast(ActorStatus, spec.status)
    return [ActorStatusChanged(actor=target, status=status, until_t=until)]


@register_effect("set_suspicion")
def set_suspicion(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Sets the target's public suspicion level (`clear`, `suspect` or `guilty`)."""
    del ctx, pending
    level = cast(SuspicionLevel, spec.value)
    return [ActorSuspicion(actor=bound_value(spec.target, proposal), level=level)]


@register_effect("set_command")
def set_command(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Makes the target station commander and clears any backed successor and its expiry."""
    del pending
    commander = bound_value(spec.target, proposal)
    command = ctx.world.command.model_copy(
        update={"commander": commander, "backed_successor": None, "backing_expires_t": None}
    )
    return [CommandChanged(command=command)]


@register_effect("set_manifest")
def set_manifest(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Gives the target a seat on the relief aircraft's manifest (`value: true`) or removes it."""
    del ctx, pending
    return [ManifestChanged(actor=bound_value(spec.target, proposal), seated=bool(spec.value))]


@register_effect("expose_secret")
def expose_secret(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Makes the secret bound on the proposal public.

    Also adds a `has_secret` fact that everyone who perceives the event learns.
    """
    del spec
    secret_id = proposal.params.secret or ""
    holder = ctx.world.secrets[secret_id].holder
    fact = fact_added(current_fact(ctx, "has_secret", holder, secret_id), pending)
    return [SecretExposed(secret_id=secret_id), fact]


@register_effect("append_order")
def append_order(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Records an order from the actor to the target, with the proposal's text as its wording."""
    order = Order(
        id=pending.next("order"),
        issuer=proposal.actor,
        target=bound_value(spec.target, proposal),
        text=proposal.params.text or "",
        t=ctx.world.t,
    )
    return [OrderIssued(order=order)]


@register_effect("append_message")
def append_message(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Sends a terminal message to the target.

    A spoofed message (`kind: spoof`) shows the proposal's `successor` parameter as the sender,
    while the true sender is still recorded.
    """
    params = proposal.params
    shown_sender = params.successor if spec.kind == SPOOF_KIND and params.successor else proposal.actor
    message = Message(
        id=pending.next("msg"),
        t=ctx.world.t,
        sender=proposal.actor,
        shown_sender=shown_sender,
        recipient=bound_value(spec.target, proposal),
        text=params.text or "",
    )
    return [MessageSent(message=message)]


@register_effect("open_meeting")
def open_meeting(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Calls a crew meeting at `location` (or the actor's room) and starts the meeting cooldown.

    The meeting opens after `meeting.assembly_min` minutes, giving the crew time to gather.
    """
    world = ctx.world
    location = resolve_token(spec.location, proposal) or world.actors[proposal.actor].location
    meeting = Meeting(
        id=pending.next("meeting"),
        kind="called",
        caller=proposal.actor,
        location=location,
        opens_t=world.t + ctx.tuning.meeting.assembly_min,
        phase="assembling",
    )
    cooldown = world.t + ctx.tuning.rules.meeting_cooldown_min
    return [
        MeetingChanged(meeting=meeting),
        FlagSet(flag="meeting_cooldown_until", value=cooldown),
    ]


@register_effect("meeting")
def card_meeting(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Starts a scheduled meeting from an event-deck card, such as the pre-boarding meeting.

    The meeting of `kind` opens at `location` after `meeting.assembly_min` minutes. This is how the
    Storyteller guarantees a climax before the deadline (rule S8, docs/06). No character called it,
    so it starts no cooldown.
    """
    del proposal
    world = ctx.world
    meeting = Meeting(
        id=pending.next("meeting"),
        kind=cast(Literal["briefing", "called", "boarding"], spec.kind or "called"),
        caller=None,
        location=spec.location or "",
        opens_t=world.t + ctx.tuning.meeting.assembly_min,
        phase="assembling",
    )
    return [MeetingChanged(meeting=meeting)]


@register_effect("radio_incoming")
def radio_incoming(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Delivers the lines of a scripted incoming radio call and records the script as used.

    Returns nothing if the script is unknown or the station radio is down.
    """
    del proposal, pending
    script = next(
        (radio_script for radio_script in ctx.content.radio if radio_script.id == spec.script_id),
        None,
    )
    if script is None or not ctx.world.flags.radio_up:
        return []
    received: list[StateChange] = [
        RadioReceived(entry=RadioEntry(t=ctx.world.t, party=script.party, text=line)) for line in script.lines
    ]
    return [*received, RadioUsed(script_id=script.id)]


@register_effect("deadline_shift")
def deadline_shift(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Moves the end-of-run deadline (the relief aircraft's landing) by `minutes`, possibly.

    The shift happens with the probability `tuning.rolls.<chance>` names, rolled on the `director`
    random stream; with no `chance` it always happens.
    """
    del proposal, pending
    probability = float(getattr(ctx.tuning.rolls, spec.chance)) if spec.chance else 1.0
    if not ctx.rolls.chance("director", probability):
        return []
    return [ClockSet(t=ctx.world.t, deadline_t=ctx.world.deadline_t + (spec.minutes or 0))]


@register_effect("drop_item")
def drop_item(ctx: RuleContext, proposal: Proposal, spec: EffectSpec, pending: Pending) -> list[StateChange]:
    """Makes a character drop an item in plain sight in their current room.

    Used by Storyteller opportunity cards (rule S3, docs/06), which plant a clue for the player.
    The character is the effect's `actor` setting, not necessarily the proposal's actor.
    """
    item_id = bound_value(spec.item, proposal)
    here = ctx.world.actors[bound_value(spec.actor, proposal)].location
    return [
        ItemMoved(item=item_id, holder=here, concealment=0),
        fact_added(current_fact(ctx, "is_in", item_id, here), pending),
    ]
