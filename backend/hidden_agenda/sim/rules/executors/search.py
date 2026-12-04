"""Executor for `search`: searching the actor's room for hidden items, with a roll per hidden item (docs/04 §5)."""

from hidden_agenda.core.models import Proposal
from hidden_agenda.epistemics.models import KnowledgeAdded, KnowledgeEntry
from hidden_agenda.sim.models import (
    Event,
    Item,
    RuleContext,
    SearchMemo,
    SearchMemoSet,
    StateChange,
)
from hidden_agenda.sim.rules.common import (
    Pending,
    activity_share,
    current_fact,
    fact_added,
    false_reading,
    is_impaired,
    make_event,
)
from hidden_agenda.sim.rules.executors.base import register_executor


def searchable_items(ctx: RuleContext, location_id: str) -> list[Item]:
    """Returns undestroyed items lying in the room or inside its containers, sorted by id."""
    world = ctx.world
    container_ids = {
        container.id for container in world.containers.values() if container.location == location_id
    }
    return [
        item
        for item in sorted(world.items.values(), key=lambda i: i.id)
        if not item.destroyed and (item.holder == location_id or item.holder in container_ids)
    ]


def find_chance(ctx: RuleContext, actor_id: str, concealment: int) -> float:
    """Returns the probability that the actor finds an item hidden at this concealment level.

    Perceptiveness raises it, concealment lowers it, and NPCs take `rolls.npc_search_penalty`.
    """
    rolls = ctx.tuning.rolls
    actor = ctx.world.actors[actor_id]
    penalty = rolls.npc_search_penalty if actor.controller != "human" else 0.0
    return (
        rolls.search_base
        + rolls.search_per_perceptiveness * actor.traits.perceptiveness
        - rolls.search_per_concealment * concealment
        - penalty
    )


@register_executor("search")
def search(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Finds items in plain sight outright and rolls once for each hidden item.

    Each roll is remembered (a search memo) per searcher and item and reused until the item moves or
    its concealment changes, so searching the same room twice does not give a second chance. An
    impaired searcher saves no memo and may fail to notice one item it found (Storyteller rule S7,
    docs/06). An interrupted search only rolls for the share of hidden items its elapsed time paid
    for, in id order, and its event outcome is `partial`.
    """
    actor_id = proposal.actor
    location = ctx.world.actors[actor_id].location
    share = activity_share(ctx, actor_id)
    items = searchable_items(ctx, location)
    hidden = [item for item in items if item.concealment > 0]
    reached = {item.id for item in hidden[: int(len(hidden) * share)]}
    impaired = is_impaired(ctx.world, actor_id)
    changes: list[StateChange] = []
    found_items: list[Item] = []
    for item in [item for item in items if item.concealment == 0 or item.id in reached]:
        memo = next(
            (
                saved
                for saved in ctx.world.searched
                if saved.searcher == actor_id and saved.item == item.id
            ),
            None,
        )
        stale = memo is None or memo.holder != item.holder or memo.concealment != item.concealment
        if item.concealment == 0:
            found = True
        elif memo is not None and not stale:
            found = memo.found
        else:
            found = ctx.rolls.chance("perception", find_chance(ctx, actor_id, item.concealment))
            memo = SearchMemo(
                searcher=actor_id,
                item=item.id,
                concealment=item.concealment,
                holder=item.holder,
                found=found,
            )
            changes += [] if impaired else [SearchMemoSet(memo=memo)]
        found_items += [item] if found else []
    missed_index = false_reading(ctx, actor_id, len(found_items))
    for index, item in enumerate(found_items):
        if index == missed_index:
            continue
        fact = fact_added(current_fact(ctx, "is_in", item.id, item.holder), pending)
        entry = KnowledgeEntry(
            fact_id=fact.fact.id, channel="sight", t=ctx.world.t, unreliable=impaired
        )
        changes += [fact, KnowledgeAdded(actor=actor_id, entry=entry)]
    event = make_event(ctx, proposal, changes, targets=[location])
    return [event.model_copy(update={"outcome": "partial"}) if share < 1 else event]
