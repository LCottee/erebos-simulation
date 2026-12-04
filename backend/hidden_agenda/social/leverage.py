"""Finds leverage: proof one character holds of another character's secret (docs/04 §6).

Leverage is what makes blackmail possible. It comes only from knowledge or physical items, never from
rumours.
"""

from hidden_agenda.content_schemas.models import SecretDef
from hidden_agenda.epistemics.models import Minds
from hidden_agenda.sim.models import Leverage, World

EXPOSED_PREDICATE = "has_secret"
GONE_STATUSES = {"dead", "departed"}


def new_leverage(world: World, minds: Minds, secrets: dict[str, SecretDef]) -> list[Leverage]:
    """Returns the leverage cards actors have just come to hold, with empty ids for the runtime to fill.

    An actor holds leverage on a secret that is not yet public when it knows a `has_secret` fact
    naming the secret's holder, or holds an item of a kind the secret lists in `proof_item_kinds`.
    Hearing a rumour is a belief, not knowledge, so it gives none. Each actor gets at most one card
    per secret, and never one on its own secret.

    Args:
        world: The true world state.
        minds: What every actor knows and believes.
        secrets: Secret definitions from content, by secret id.
    """
    existing_cards = {(card.holder, card.secret_id) for card in world.leverage.values()}
    cards: list[Leverage] = []
    for actor_id in sorted(
        actor.id for actor in world.actors.values() if actor.status not in GONE_STATUSES
    ):
        known_facts = [minds.facts[entry.fact_id] for entry in minds.knowledge.get(actor_id, [])]
        held_items = sorted(
            item.id
            for item in world.items.values()
            if item.holder == actor_id and not item.destroyed
        )
        for secret in sorted(world.secrets.values(), key=lambda s: s.id):
            if (
                secret.holder == actor_id
                or secret.id in world.exposed_secrets
                or (actor_id, secret.id) in existing_cards
            ):
                continue
            proof_kinds = set(secrets[secret.id].proof_item_kinds)
            proofs = [
                fact.id
                for fact in known_facts
                if fact.prop.predicate == EXPOSED_PREDICATE
                and (fact.prop.subject, fact.prop.object) == (secret.holder, secret.id)
            ]
            proofs += [
                item_id for item_id in held_items if world.items[item_id].kind in proof_kinds
            ]
            if proofs:
                cards.append(
                    Leverage(
                        id="",
                        holder=actor_id,
                        about=secret.holder,
                        secret_id=secret.id,
                        proof_ids=proofs,
                    )
                )
    return cards
