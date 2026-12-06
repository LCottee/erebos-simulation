"""Runs the scripted night before the game starts, using the real action rules (docs/05 §3 step 6).

The incident is the crime the scenario generator plans for the night (for example, stealing the
research sample). Its template is a list of scripted steps, and this module plays them as a
throwaway run starting at 00:00. Everyone sleeps in the map's `night_location` and perceives
nothing until their first step wakes them. Each step is validated and executed exactly like an
action during play, except that it is not filtered against what the actor knows (the script is
authored, not chosen by the character); a step that fails validation fails the whole generation
attempt. A `move` walks room by room, one tick per room; a `hide_item` walks to its container
first. A step with `window_overlaps` runs one tick before the step it overlaps, so its actor is
already in the room to see it. At 06:00 everyone wakes in the `start_location` for the briefing.
"""

from collections import deque

from hidden_agenda.content_schemas.models import CheckGroup, IncidentStep, IncidentTemplate
from hidden_agenda.core.models import ActionParams, Proposal
from hidden_agenda.epistemics.models import FactAdded
from hidden_agenda.runtime.committing import commit_perceived, system_event
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.ids import next_id
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.scenario.draft import Draft, clock_minutes, clock_text
from hidden_agenda.scenario.models import GenerationFailed, NightResult, NightStepRun
from hidden_agenda.sim.models import (
    ActorMoved,
    ActorStatusChanged,
    ClockSet,
    RuleContext,
    StateChange,
    World,
)
from hidden_agenda.sim.rolls import make_rolls
from hidden_agenda.sim.rules.checks import run_check
from hidden_agenda.sim.rules.validate import execute, validate

ASLEEP = "incapacitated"
AWAKE = "free"
NIGHT_EVENT_TYPE = "night"
CLOCK_EVENT_TYPE = "clock"
MOVE_ACTION = "move"
HIDE_ACTION = "hide_item"
NIGHT_SEED_RANGE = 2**31


def rule_context(draft: Draft, world: World) -> RuleContext:
    """Builds a rule context for checking actions against a scenario draft.

    Checks and validation never roll dice, so the random streams are placeholders.
    """
    tuning = draft.content.tuning
    rolls = make_rolls(0, sorted(world.actors), tuning.rolls.min_p, tuning.rolls.max_p)
    return RuleContext(world=world, minds=draft.minds, content=draft.content, tuning=tuning, rolls=rolls)


def group_passes(ctx: RuleContext, actor: str, group: CheckGroup) -> bool:
    """Checks whether an actor passes a role slot's check group.

    The group passes when at least one of its `any` checks passes (or it has none) and all of its
    `all` checks pass.
    """
    check_proposal = Proposal(
        actor=actor,
        def_id="slot",
        params=ActionParams(),
        intent_id=None,
        rationale=None,
        causes=[],
        source="script",
    )
    any_ok = not group.any or any(run_check(ctx, check_proposal, spec, None) for spec in group.any)
    return any_ok and all(run_check(ctx, check_proposal, spec, None) for spec in group.all)


def shortest_walk(world: World, actor: str, goal: str) -> list[str] | None:
    """Finds the shortest walk from the actor's room to `goal`, through doors the actor can open.

    Returns:
        The rooms to enter in order, ending with `goal`; an empty list when the actor is already
        there, or None when no walk reaches it.
    """
    access = set(world.actors[actor].access)
    start = world.actors[actor].location
    doors = {frozenset((door.a, door.b)): door for door in world.doors.values()}
    previous_room: dict[str, str] = {start: start}
    queue = deque([start])
    while queue and goal not in previous_room:
        here = queue.popleft()
        for neighbour in sorted(world.locations[here].adjacent):
            door = doors.get(frozenset((here, neighbour)))
            blocked = door is not None and door.locked and door.required_access not in access
            if neighbour not in previous_room and not blocked:
                previous_room[neighbour] = here
                queue.append(neighbour)
    if goal not in previous_room:
        return None
    path = [goal]
    while previous_room[path[-1]] != start:
        path.append(previous_room[path[-1]])
    return [] if goal == start else path[::-1]


def step_params(draft: Draft, step: IncidentStep, def_id: str, container: str | None) -> ActionParams:
    """Builds the action parameters for a script step, keeping only those the action definition declares.

    Slot names in the step (such as `culprit`) are replaced with the assigned actor.
    """
    declared = {param.name for param in draft.content.actions[def_id].params}
    values = {
        "location": draft.resolve(step.to),
        "item": draft.resolve(step.item),
        "container": container,
        "cameras": [step.camera] if step.camera else [],
    }
    return ActionParams.model_validate({name: value for name, value in values.items() if name in declared})


def script_proposal(actor: str, def_id: str, params: ActionParams) -> Proposal:
    """Builds a scripted night proposal; the caller gives it an id just before it runs."""
    return Proposal(
        actor=actor,
        def_id=def_id,
        params=params,
        intent_id=None,
        rationale=None,
        causes=[],
        source="script",
    )


def pick_step_actions(draft: Draft, incident: IncidentTemplate, world: World) -> dict[str, str]:
    """Chooses an action for every step that offers alternatives (`do_one_of`).

    Each step gets the first listed action definition its actor could legally perform from at least
    one room, judged against the world at the start of the night.

    Returns:
        The chosen action definition id for each such step, keyed by step id.

    Raises:
        GenerationFailed: If the actor can perform none of the alternatives.
    """
    picks: dict[str, str] = {}
    for step in (s for s in incident.steps if s.do_one_of):
        actor = draft.resolve(step.actor) or ""
        for def_id in step.do_one_of:
            proposal = script_proposal(actor, def_id, step_params(draft, step, def_id, None))
            rooms = sorted(world.locations)
            if any(validate(rule_context(draft, with_actor_in(world, actor, room)), proposal).ok for room in rooms):
                picks[step.id] = def_id
                break
        if step.id not in picks:
            raise GenerationFailed(f"{actor} can do none of {step.do_one_of} for {step.id}")
    return picks


def with_actor_in(world: World, actor: str, room: str) -> World:
    """Returns a deep copy of the world with one actor moved to `room`."""
    copy = world.model_copy(deep=True)
    copy.actors[actor].location = room
    return copy


def step_ruled_out(step: IncidentStep, picks: dict[str, str]) -> bool:
    """Checks whether the action chosen for another step rules this step out.

    A step is skipped when its `unless_do` step chose that action, or its `only_if_do` step chose a
    different one.
    """
    unless, only = step.unless_do, step.only_if_do
    return (unless is not None and picks.get(unless.step) == unless.def_id) or (
        only is not None and picks.get(only.step) != only.def_id
    )


def step_time(draft: Draft, step: IncidentStep, finish_times: dict[str, int], tick: int) -> int:
    """Draws the game minute a step starts.

    The minute is drawn on the tick grid inside the step's time window, and is never earlier than one
    tick after its prerequisite steps finished. Skipped prerequisites are treated as already done.

    Args:
        finish_times: Game minute each step already run finished, keyed by step id.
        tick: Length of one simulation tick in minutes.
        draft: The scenario draft being built.
        step: The night script step.
    """
    after = [step.after] if isinstance(step.after, str) else list(step.after or [])
    earliest = max([finish_times[s] + tick for s in after if s in finish_times], default=tick)
    if step.window is None:
        return earliest
    low, high = clock_minutes(step.window[0]), clock_minutes(step.window[1])
    drawn = low + tick * int(draft.rng.integers(max(1, (high - low) // tick + 1)))
    return max(drawn, earliest)


def set_clock(ctx: RunContext, minute: int) -> None:
    """Moves the night clock forward to `minute` (minutes since 00:00 day 1); never moves it back."""
    world = ctx.state.world
    if minute > world.t:
        system_event(ctx, CLOCK_EVENT_TYPE, [ClockSet(t=minute, deadline_t=world.deadline_t)], [])


def act(ctx: RunContext, proposal: Proposal) -> None:
    """Validates and executes one scripted proposal, advancing the clock until a multi-tick action ends.

    Raises:
        GenerationFailed: If the proposal fails validation.
    """
    rules = ctx.rules()
    result = validate(rules, proposal)
    if not result.ok:
        raise GenerationFailed(f"night {proposal.def_id} by {proposal.actor}: {result.reason}")
    commit_perceived(ctx, execute(rules, proposal))
    activity = ctx.state.world.actors[proposal.actor].activity
    if activity is not None:
        set_clock(ctx, activity.ends_t)
        act(ctx, proposal)


def hiding_spot(draft: Draft, world: World, actor: str, step: IncidentStep) -> str | None:
    """Draws the container a `hide_item` step hides its item in.

    The draw is weighted by the step's `to_one_of` options, limited to containers the actor can walk
    to. Returns None when the actor can reach none of them.
    """
    options = [(draft.resolve(option.container) or option.container, option.weight) for option in step.to_one_of]
    options = [
        (container, weight)
        for container, weight in options
        if container in world.containers
        and shortest_walk(world, actor, world.containers[container].location) is not None
    ]
    if not options:
        return None
    return options[draft.pick([weight for _, weight in options])][0]


def run_step(ctx: RunContext, draft: Draft, step: IncidentStep, run: NightStepRun) -> int:
    """Runs one script step starting at game minute `start`: wakes the actor, walks them there, then acts.

    Records the step's start time, final room, events and any hiding place in `result`.

    Args:
        ctx: The active run or rule context.
        draft: The scenario draft being built.
        step: The night script step.
        run: The action, start time and result accumulator for this step.

    Returns:
        The game minute the step finished.

    Raises:
        GenerationFailed: If the step has no assigned actor, no walk reaches the goal, or a proposal
            fails validation.
    """
    actor = draft.resolve(step.actor)
    world = ctx.state.world
    if actor is None or actor not in world.actors:
        raise GenerationFailed(f"step {step.id} has no actor")
    def_id, start, result = run.def_id, run.start, run.result
    first_event_index = len(ctx.events)
    set_clock(ctx, start)
    if world.actors[actor].status == ASLEEP:
        system_event(ctx, NIGHT_EVENT_TYPE, [ActorStatusChanged(actor=actor, status=AWAKE)], [])
    container = hiding_spot(draft, world, actor, step) if def_id == HIDE_ACTION else None
    goal = world.actors[actor].location
    if def_id == MOVE_ACTION:
        goal = draft.resolve(step.to) or goal
    elif container is not None:
        goal = world.containers[container].location
    rooms_to_walk = shortest_walk(world, actor, goal)
    if rooms_to_walk is None:
        raise GenerationFailed(f"{actor} cannot walk to {goal}")
    proposals = [script_proposal(actor, MOVE_ACTION, ActionParams(location=room)) for room in rooms_to_walk]
    if def_id != MOVE_ACTION:
        proposals.append(script_proposal(actor, def_id, step_params(draft, step, def_id, container)))
    for tick_index, proposal in enumerate(proposals):
        set_clock(ctx, start + tick_index * ctx.tuning.rules.tick_min)
        act(ctx, proposal.model_copy(update={"id": next_id(ctx.runtime.counters, "action")}))
    result.times[step.id] = start
    result.rooms[step.id] = world.actors[actor].location
    result.step_events[step.id] = ctx.events[first_event_index:]
    result.hiding = container or result.hiding
    return ctx.state.world.t


def forget(result: NightResult, actor: str, step: str) -> None:
    """Forgets information learned during a forgotten night step.

    Removes the facts an actor learned during a step marked `remembered: false`, so they wake up
    not knowing what they did.
    """
    facts = {
        change.fact.id
        for event in result.step_events[step]
        for change in event.changes
        if isinstance(change, FactAdded)
    }
    entries = result.minds.knowledge.get(actor, [])
    result.minds.knowledge[actor] = [entry for entry in entries if entry.fact_id not in facts]


def night_lines(ctx: RunContext, result: NightResult) -> list[str]:
    """Returns one readable line per action the night executed, in time order, for the debrief.

    Each line reads "HH:MM actor action room", e.g. "02:10 char:okafor move loc:lab_b".
    """
    actions, locations = ctx.content.actions, ctx.state.world.locations
    night_events = (event for events in result.step_events.values() for event in events)
    return [
        f"{clock_text(event.t)} {event.actor} {event.type} "
        f"{next((target for target in event.targets if target in locations), event.location or '')}".rstrip()
        for event in sorted(night_events, key=lambda event: (event.t, event.id))
        if event.actor is not None and event.type in actions
    ]


def run_night(draft: Draft, incident: IncidentTemplate) -> NightResult:
    """Plays the incident's night script and returns the 06:00 state.

    The result also records, for each step, when it ran, where its actor ended up and the events it
    produced, which the generator uses to place evidence.

    Raises:
        GenerationFailed: If a step cannot run.
    """
    content = draft.content
    tick = content.tuning.rules.tick_min
    world = draft.world.model_copy(deep=True)
    bed = content.locations.night_location or content.locations.start_location
    for actor in world.actors.values():
        actor.location = bed
    world.t = 0
    picks = pick_step_actions(draft, incident, world)
    ctx = new_run(content, world, int(draft.rng.integers(NIGHT_SEED_RANGE)))
    ctx.state.minds = draft.minds
    actors = sorted(world.actors)
    system_event(ctx, NIGHT_EVENT_TYPE, [ActorStatusChanged(actor=a, status=ASLEEP) for a in actors], [])
    result = NightResult(
        world=ctx.state.world, minds=ctx.state.minds, counters=ctx.runtime.counters, picks=picks,
        times={}, rooms={}, step_events={}, hiding=None, night=[],
    )  # fmt: skip
    steps = [s for s in incident.steps if not step_ruled_out(s, picks)]
    overlapping = {s.window_overlaps: s for s in steps if s.window_overlaps is not None}
    finish_times: dict[str, int] = {}
    for step in (s for s in steps if s.window_overlaps is None):
        start = max(step_time(draft, step, finish_times, tick), ctx.state.world.t + tick)
        partner = overlapping.get(step.id)
        if partner is not None:
            finish_times[partner.id] = run_step(
                ctx,
                draft,
                partner,
                NightStepRun(def_id=partner.do or MOVE_ACTION, start=start - tick, result=result),
            )
            start = max(start, finish_times[partner.id] + tick)
        finish_times[step.id] = run_step(
            ctx,
            draft,
            step,
            NightStepRun(def_id=picks.get(step.id) or step.do or MOVE_ACTION, start=start, result=result),
        )
    for step in (s for s in steps if not s.remembered):
        forget(result, draft.resolve(step.actor) or "", step.id)
    set_clock(ctx, content.tuning.rules.start_t)
    briefing_room = content.locations.start_location
    wake_changes: list[StateChange] = [
        change
        for actor_id in actors
        for change in (
            ActorStatusChanged(actor=actor_id, status=AWAKE),
            ActorMoved(actor=actor_id, location=briefing_room),
        )
    ]
    system_event(ctx, NIGHT_EVENT_TYPE, wake_changes, [])
    return result.model_copy(update={
        "world": ctx.state.world, "minds": ctx.state.minds, "counters": dict(ctx.runtime.counters),
        "night": night_lines(ctx, result),
    })  # fmt: skip
