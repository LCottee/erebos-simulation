"""Executors for character-card abilities whose results need more than a list of effects (docs/04 §4).

Each character's role card grants special abilities, such as searching a person or a medical scan.
"""

from hidden_agenda.core.models import Proposal, Proposition
from hidden_agenda.epistemics.models import KnowledgeAdded, KnowledgeEntry
from hidden_agenda.sim.derived import inventory, item_location
from hidden_agenda.sim.models import (
    AbilityStateSet,
    CommandChanged,
    Event,
    ItemMoved,
    PrivateFactInput,
    RuleContext,
    StateChange,
)
from hidden_agenda.sim.rules.checks import ability_state
from hidden_agenda.sim.rules.common import (
    Pending,
    current_fact,
    fact_added,
    false_reading,
    is_impaired,
    make_event,
)
from hidden_agenda.sim.rules.executors.base import register_executor

SENSE_ABILITY = "sense_sample"
ANOMALOUS = "anomalous"
SYNTHETIC_TAG = "synthetic"


def private_fact(
    ctx: RuleContext,
    fact: PrivateFactInput,
    pending: Pending,
) -> list[StateChange]:
    """Creates a new fact and gives knowledge of it to the one actor only.

    Args:
        ctx: The active run or rule context.
        fact: The actor, proposition and reliability of the private reading.
        pending: The pending event accumulator.
    """
    change = fact_added(current_fact(ctx, fact.prop.predicate, fact.prop.subject, fact.prop.object or ""), pending)
    entry = KnowledgeEntry(
        fact_id=change.fact.id,
        channel="sight",
        t=ctx.world.t,
        unreliable=fact.unreliable,
    )
    return [change, KnowledgeAdded(actor=fact.actor_id, entry=entry)]


@register_executor("search_person")
def search_person(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Frisks the target: the actor learns every item they carry and takes the bound item, if any."""
    world = ctx.world
    target = proposal.params.target or ""
    changes: list[StateChange] = []
    for item_id in inventory(world, target):
        changes += private_fact(
            ctx,
            PrivateFactInput(
                actor_id=proposal.actor,
                prop=Proposition(predicate="has", subject=target, object=item_id),
            ),
            pending,
        )
    taken = proposal.params.item
    if taken is not None:
        changes.append(ItemMoved(item=taken, holder=proposal.actor, concealment=0))
    return [make_event(ctx, proposal, changes, targets=[target, *([taken] if taken else [])])]


@register_executor("medical_scan")
def medical_scan(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Scans the target and tells the actor what the scan shows, as `scan_shows` facts.

    Possible readings: `impaired`, `exposed_<level>`, `anomalous` (the target holds a secret tagged
    `synthetic`, i.e. may not be human), or `normal` if none apply. An impaired scanner may get one
    of the impaired and exposed readings reversed (Storyteller rule S7, docs/06).
    """
    world = ctx.world
    target = world.actors[proposal.params.target or ""]
    impaired_and_exposed = [is_impaired(world, target.id), target.exposure_level > 0]
    flipped = false_reading(ctx, proposal.actor, len(impaired_and_exposed))
    if flipped is not None:
        impaired_and_exposed[flipped] = not impaired_and_exposed[flipped]
    readings = (["impaired"] if impaired_and_exposed[0] else []) + (
        [f"exposed_{max(1, target.exposure_level)}"] if impaired_and_exposed[1] else []
    )
    readings += [
        ANOMALOUS for secret in sorted(world.secrets.values(), key=lambda s: s.id)
        if secret.holder == target.id and SYNTHETIC_TAG in ctx.content.secrets[secret.id].tags
    ][:1]  # fmt: skip
    unreliable = is_impaired(world, proposal.actor)
    changes: list[StateChange] = []
    for reading in readings or ["normal"]:
        changes += private_fact(
            ctx,
            PrivateFactInput(
                actor_id=proposal.actor,
                prop=Proposition(predicate="scan_shows", subject=target.id, object=reading),
                unreliable=unreliable,
            ),
            pending,
        )
    return [make_event(ctx, proposal, changes, targets=[target.id])]


@register_executor("sense_sample")
def sense_sample(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Tells the actor which room the sensed item is in, then puts the ability on cooldown.

    The cooldown lasts `anomaly.sense_sample_cooldown_min` minutes. The actor learns nothing if the
    item no longer has a location.
    """
    world = ctx.world
    item_id = proposal.params.item or ""
    item_room = item_location(world, item_id) if item_id in world.items else None
    changes: list[StateChange] = (
        private_fact(
            ctx,
            PrivateFactInput(
                actor_id=proposal.actor,
                prop=Proposition(predicate="is_in", subject=item_id, object=item_room),
            ),
            pending,
        )
        if item_room
        else []
    )
    state = ability_state(ctx, proposal.actor, SENSE_ABILITY)
    ready = world.t + ctx.tuning.anomaly.sense_sample_cooldown_min
    changes.append(
        AbilityStateSet(
            actor=proposal.actor,
            ability_id=SENSE_ABILITY,
            uses_left=state.uses_left if state else None,
            ready_t=ready,
        )
    )
    return [make_event(ctx, proposal, changes, targets=[])]


@register_executor("invoke_hq")
def invoke_hq(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Radios headquarters for an order backing the actor as next commander.

    The actor becomes the backed successor until `rules.backing_expires_min` minutes from now.
    """
    del pending
    expires = ctx.world.t + ctx.tuning.rules.backing_expires_min
    command = ctx.world.command.model_copy(update={"backed_successor": proposal.actor, "backing_expires_t": expires})
    return [make_event(ctx, proposal, [CommandChanged(command=command)], targets=[])]
