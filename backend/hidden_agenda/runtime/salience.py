"""Works out what a perceived event means to one NPC and how much it matters to it (docs/03 §3).

Salience is a score that builds up as an NPC perceives events. When it crosses a threshold, the NPC
gets a strategic LLM decision. Each event is classified into a cause (accused, attacked, routine,
...) whose base score comes from tuning, scaled by relevance to the NPC's objectives.
"""

from hidden_agenda.content_schemas.models import SalienceTuning
from hidden_agenda.core.models import PerceivedEvent
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import Trigger

ACCUSING_PREDICATES = {"is_culprit_of", "took", "planted", "lied_about"}
ATTACK_BAND = "aggression"
ROUTINE = "routine"


def classify(event: PerceivedEvent, actor_id: str, ctx: RunContext) -> Trigger | None:
    """Turns one event the NPC perceived into a trigger with a salience cause.

    Returns None for the NPC's own actions unless they failed. Anything not matching a specific
    cause becomes a `routine` trigger.
    """
    names = {actor.id: actor.name for actor in ctx.state.world.actors.values()}
    who = names.get(event.actor or "", "someone")
    text = f"{who}: {event.type} ({event.outcome})"
    entities = [entity for entity in [event.actor, *event.targets] if entity]
    if event.actor == actor_id and event.outcome == "failure":
        trigger = Trigger(
            cause="own_action_failed",
            text=f"Your {event.type} failed",
            entities=entities,
            about_self=True,
        )
    elif event.actor == actor_id:
        return None
    else:
        claims = [ctx.state.minds.claims[c].prop for c in event.claim_ids if c in ctx.state.minds.claims]
        definition = ctx.content.actions.get(event.type)
        accused = any(prop.subject == actor_id and prop.predicate in ACCUSING_PREDICATES for prop in claims)
        targeted = definition is not None and definition.target_trigger is not None and actor_id in event.targets
        if accused:
            trigger = Trigger(cause="accused_self", text=f"{who} accused you", entities=entities, about_self=True)
        elif targeted and definition is not None and definition.target_trigger is not None:
            text = f"{who} aimed {event.type} at you"
            trigger = Trigger(
                cause=definition.target_trigger,
                text=text,
                entities=entities,
                about_self=True,
            )
        elif definition is not None and definition.band == ATTACK_BAND:
            trigger = Trigger(
                cause="witnessed_attack",
                text=f"{who} attacked",
                entities=entities,
                about_self=actor_id in event.targets,
            )
        elif event.type == "caught_lying":
            trigger = Trigger(
                cause="ally_contradiction",
                text=f"{who} was caught lying",
                entities=entities,
                about_self=False,
            )
        elif event.type == "move" and event.actor == ctx.player_id:
            trigger = Trigger(
                cause="player_arrived",
                text=f"{who} arrived",
                entities=entities,
                about_self=False,
            )
        else:
            trigger = Trigger(cause="routine", text=text, entities=entities, about_self=False)
    return trigger


def objective_entities_of(ctx: RunContext, actor_id: str) -> set[str]:
    """Returns the ids (people, items, rooms) the actor's objectives are bound to."""
    return {value for o in ctx.state.world.objectives.get(actor_id, []) for value in o.bindings.values()}


def trigger_salience(trigger: Trigger, objective_entities: set[str], tuning: SalienceTuning) -> float:
    """Returns the trigger's salience score (docs/03 §3).

    The score is the cause's base value, times the relevant or irrelevant weight depending on
    whether the event touches the actor's objectives, times the about-self factor when it was aimed
    at the actor.
    """
    base = tuning.base.get(trigger.cause, tuning.base.get(ROUTINE, 0.0))
    weight = tuning.relevant if set(trigger.entities) & objective_entities else tuning.irrelevant
    return base * weight * (tuning.about_self if trigger.about_self else 1.0)
