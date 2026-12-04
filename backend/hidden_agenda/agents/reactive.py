"""Reactive rules: fixed responses that override an NPC's daily routine when something happens (docs/03 §2).

A reactive rule (defined in content YAML) says "when this event is seen, or this condition
holds, do this action", for example heading to an emergency meeting. Rules need no LLM call.
"""

from hidden_agenda.agents.routine import IDLE, move_toward
from hidden_agenda.content_schemas.models import LocationsFile, ReactiveRule, Tuning
from hidden_agenda.core.models import ActionOption
from hidden_agenda.epistemics.conditions import EvalContext, KnownSource, evaluate
from hidden_agenda.epistemics.models import KnowledgeView

TOWARD = "toward:"
MEETING_GOAL = "meeting"
BOARDING_GOAL = "boarding"


def rule_matches(
    rule: ReactiveRule, view: KnowledgeView, events_now: set[str], tuning: Tuning
) -> bool:
    """Checks whether a reactive rule fires for this NPC on this tick.

    All of these must hold: the rule's trigger event type was perceived this tick; the game time
    is within the rule's `before_deadline` window (a "section.key" reference into tuning, giving
    minutes before the deadline); and the rule's condition holds against what the NPC knows.

    Args:
        rule: The reactive rule from content.
        view: What the NPC knows.
        events_now: Types of the events the NPC perceived this tick.
        tuning: All tuning values, used to resolve `before_deadline`.
    """
    if rule.when_event is not None and rule.when_event not in events_now:
        return False
    if rule.before_deadline is not None:
        section, _, key = rule.before_deadline.partition(".")
        lead = int(getattr(getattr(tuning, section), key))
        if view.known.t < view.known.deadline_t - lead:
            return False
    if rule.when is None:
        return True
    ctx = EvalContext(
        owner=view.actor, player_id=view.player_id, source=KnownSource(known=view.known)
    )
    return evaluate(rule.when, ctx)


def rule_option(
    rule: ReactiveRule, view: KnowledgeView, locations: LocationsFile
) -> ActionOption | None:
    """Finds the NPC's legal option that carries out a rule's proposed action, or None if none fits.

    A move to the special location `toward:meeting` heads one room closer to the open meeting,
    and `toward:boarding` one room closer to the aircraft boarding point; once there, the NPC
    waits. Any other proposal matches the option with the same action and parameter values.
    """
    location = rule.propose.params.get("location", "")
    if rule.propose.def_id == "move" and location.startswith(TOWARD):
        goal = location.removeprefix(TOWARD)
        waits = goal in {MEETING_GOAL, BOARDING_GOAL}
        if goal == MEETING_GOAL:
            goal = view.known.board.meeting_location or ""
        elif goal == BOARDING_GOAL:
            goal = next((loc.id for loc in locations.locations if loc.boarding), "")
        if waits and goal == view.known.me.location:
            return next((option for option in view.options if option.def_id == IDLE), None)
        return move_toward(view, locations, goal) if goal else None
    wanted = dict(rule.propose.params)
    for option in view.options:
        values = option.params.model_dump()
        if option.def_id == rule.propose.def_id and all(
            values.get(key) == value for key, value in wanted.items()
        ):
            return option
    return None


def reactive_option(
    view: KnowledgeView, rules: list[ReactiveRule], locations: LocationsFile, tuning: Tuning
) -> tuple[ActionOption, str] | None:
    """Returns the option of the highest-priority rule that fires and fits, with that rule's id, or None."""
    events_now = {event.type for event in view.perceived if event.t == view.known.t}
    for rule in sorted(rules, key=lambda r: (-r.priority, r.id)):
        if not rule_matches(rule, view, events_now, tuning):
            continue
        option = rule_option(rule, view, locations)
        if option is not None:
            return option, rule.id
    return None
