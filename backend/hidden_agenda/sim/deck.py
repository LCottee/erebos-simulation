"""Builds the events for an event-deck card when the Storyteller fires it (docs/06 §A3).

The event deck is a set of pre-drawn world events (a storm, a power brownout, a dropped keycard)
that the Storyteller, the game's pacing director, fires at a chosen moment. A card produces one
event of its own with no actor: it carries most of the card's effects, plus one environment log
line per key in the card's `observable` list. An effect whose action definition is marked
`who: storyteller` (for example `drop_item`) is "staged" instead: it becomes a separate event done
by the card's bound actor and caused by the card, so perception treats it like any other action
someone performs in a room.
"""

from hidden_agenda.content_schemas.models import DeckCard
from hidden_agenda.core.models import ActionParams, Proposal, Proposition
from hidden_agenda.sim.derived import human_id
from hidden_agenda.sim.models import Event, LogAppended, LogRecord, RuleContext, StateChange, World
from hidden_agenda.sim.rules.common import PENDING_EVENT, Pending
from hidden_agenda.sim.rules.effects import EFFECTS

CARD_EVENT = "deck_card"
BULLETIN = "bulletin"
ACTOR_PARAM = "actor"
STAGED_WHO = "storyteller"


def is_staged_effect(ctx: RuleContext, effect: str) -> bool:
    """Checks whether a card effect is staged as its own actor event.

    It is staged when an action definition with the same id exists and is marked
    `who: storyteller` (usable only by the Storyteller).
    """
    definition = ctx.content.actions.get(effect)
    return definition is not None and definition.who == STAGED_WHO


def card_proposal(world: World, card: DeckCard, binding: dict[str, str]) -> Proposal:
    """Builds a placeholder proposal that a card's effects read their `$name` tokens from.

    Effects are written for action proposals, so the card's bindings are packed into one.
    A card with no bound actor uses the player as the actor; such cards' effects never read it.

    Args:
        world: The current world.
        card: The deck card being fired.
        binding: The card's bind slots mapped to ids, e.g. slot `actor` to `char:hale`, slot `item` to an item id.
    """
    param_values = {
        slot: value
        for slot, value in binding.items()
        if slot in ActionParams.model_fields and slot != ACTOR_PARAM
    }
    return Proposal(
        actor=binding.get(ACTOR_PARAM) or human_id(world), def_id=card.id,
        params=ActionParams.model_validate(param_values),
        intent_id=None, rationale=None, causes=[], source="storyteller",
    )  # fmt: skip


def card_event(
    ctx: RuleContext, card: DeckCard, binding: dict[str, str], causes: list[str]
) -> Event:
    """Builds the card's own event: every effect that is not staged, plus its observable log lines."""
    pending = Pending()
    proposal = card_proposal(ctx.world, card, binding)
    changes: list[StateChange] = []
    for spec in card.effects:
        if not is_staged_effect(ctx, spec.effect):
            changes += EFFECTS[spec.effect](ctx, proposal, spec, pending)
    now = ctx.world.t
    for text_key in card.observable:
        proposition = Proposition(subject=card.id, predicate=BULLETIN, t_from=now, t_to=now)
        changes.append(
            LogAppended(
                record=LogRecord(
                    id=pending.next("log"),
                    t=now,
                    source="environment",
                    prop=proposition,
                    text_key=text_key,
                )
            )
        )
    return Event(
        id=PENDING_EVENT, t=now, type=CARD_EVENT, text=card.id, causes=causes, changes=changes
    )


def staged_events(
    ctx: RuleContext, card: DeckCard, binding: dict[str, str], cause: str
) -> list[Event]:
    """Builds one event per staged effect, performed by the card's bound actor in their current room.

    Args:
        ctx: The rule context.
        card: The deck card being fired.
        binding: The card's bind slots mapped to ids; the non-actor ids become the event targets.
        cause: The id of the card's own event, recorded as each staged event's cause.
    """
    proposal = card_proposal(ctx.world, card, binding)
    events: list[Event] = []
    for spec in card.effects:
        if not is_staged_effect(ctx, spec.effect):
            continue
        actor = ctx.world.actors[proposal.actor]
        events.append(
            Event(
                id=PENDING_EVENT, t=ctx.world.t, type=spec.effect, actor=actor.id, location=actor.location,
                targets=[value for slot, value in sorted(binding.items()) if slot != ACTOR_PARAM], causes=[cause],
                changes=EFFECTS[spec.effect](ctx, proposal, spec, Pending()),
            )
        )  # fmt: skip
    return events
