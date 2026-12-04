"""Updates how characters feel about each other from the events they perceive (docs/02 §3).

Each relationship is directed (how A feels about B) and has three dimensions: trust, affinity and
fear. The rules in `relationship_rules.yaml` say how much each kind of event moves each dimension.
"""

from hidden_agenda.content_schemas.models import RelationshipRule
from hidden_agenda.core.models import PerceivedEvent
from hidden_agenda.epistemics.models import MindChange, RelationshipDelta

DIMENSIONS = ("trust", "affinity", "fear")


def apply_relationship_rules(
    events: list[PerceivedEvent], rules: list[RelationshipRule]
) -> list[MindChange]:
    """Turns perceived events into changes to how each perceiver feels about the event's actor.

    A perceiver who was one of the event's targets uses the rules for `target`; anyone else who saw
    or heard it uses the rules for `witness`. Actors never react to their own events.

    Args:
        events: This tick's perceived events, one entry per perceiver.
        rules: Rules from `relationship_rules.yaml`.

    Returns:
        One relationship change per non-zero dimension of each rule that applied.
    """
    changes: list[MindChange] = []
    for event in sorted(events, key=lambda e: (e.event_id, e.perceiver)):
        if event.actor is None or event.actor == event.perceiver:
            continue
        role = "target" if event.perceiver in event.targets else "witness"
        for rule in rules:
            if rule.event_type != event.type or rule.perceiver not in {role, "any"}:
                continue
            changes += [
                RelationshipDelta(
                    a=event.perceiver, b=event.actor, dim=dimension, delta=getattr(rule, dimension)
                )
                for dimension in DIMENSIONS
                if getattr(rule, dimension) != 0.0
            ]
    return changes

