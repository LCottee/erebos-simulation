"""Lists the demands one character can make of another, and turns an accepted demand into checkable terms.

A demand is the "what I want from you" part of blackmail, calling in a favour or an accepted
request (docs/04 §6):
hand over an item, keep a secret quiet, vote a certain way, open a door, and so on. The menu is
closed, meaning characters can only pick demands from this fixed list, never invent new ones.
When a demand is accepted it becomes a commitment whose terms are conditions checked against the
true world state every tick.
"""

from hidden_agenda.core.models import (
    ConditionNode,
    Demand,
    KnownWorld,
    NotNode,
    PredicateNode,
    PropositionPattern,
)
from hidden_agenda.sim.derived import meeting_present
from hidden_agenda.sim.models import World

SECURITY_TAG = "security"
EXPOSED_PREDICATE = "has_secret"
MEETING_KINDS = {"vote", "nominate"}
COMMANDER_KINDS = {"assign_seat", "strike_seat", "grant_access"}
MEETING_PHASES = {"open", "nomination", "voting"}


def demand_key(demand: Demand) -> str:
    """Returns the demand as a canonical JSON string.

    This string is how a demand is bound as an action parameter and how two demands are compared.
    """
    return demand.model_dump_json(exclude_none=True)


def demand_menu(world: World, actor_id: str, known: KnownWorld | None) -> list[Demand]:
    """Lists every demand the actor could make of anyone, based on what the actor knows.

    The list is not filtered by target; `demand_fits` then keeps the ones a given person can meet.
    Item demands use the item holders the actor has seen. Seat, access and nomination demands name
    the actor itself or others still on the station. Vote and nomination demands only appear while
    a meeting is taking nominations or votes.

    Args:
        world: The world, used for station structure (doors, secrets, the manifest, the meeting).
        actor_id: The character making the demand, e.g. `char:brandt`.
        known: What the actor knows of the world; None reads item holders from truth instead.
    """
    actor = world.actors[actor_id]
    others = sorted(
        other
        for other in world.actors
        if other != actor_id and world.actors[other].status not in {"dead", "departed"}
    )
    item_holders = (
        known.item_holders if known is not None else {i.id: i.holder for i in world.items.values()}
    )
    menu = [
        Demand(kind="give_item", item=item_id)
        for item_id, holder in sorted(item_holders.items())
        if holder in world.actors and holder != actor_id
    ]
    menu.append(Demand(kind="back_successor", target=actor_id))
    menu += [
        Demand(kind="stay_silent", secret=secret.id)
        for secret in sorted(world.secrets.values(), key=lambda secret: secret.id)
        if secret.holder == actor_id
    ]
    missing_tags = sorted(
        {door.required_access for door in world.doors.values() if door.required_access}
        - actor.access
    )
    menu += [Demand(kind="grant_access", access_tag=tag) for tag in missing_tags]
    menu += [
        Demand(kind="open_door", door=door.id)
        for door in sorted(world.doors.values(), key=lambda door: door.id)
        if door.locked
    ]
    if actor_id not in world.manifest:
        menu.append(Demand(kind="assign_seat", target=actor_id))
    menu += [
        Demand(kind="strike_seat", target=other) for other in others if other in world.manifest
    ]
    meeting = world.meeting
    if meeting is not None and meeting.phase in MEETING_PHASES:
        current = meeting.current
        if current is not None:
            menu += [
                Demand(
                    kind="vote", target=current.nominee, charge=current.charge, vote_yes=vote_yes
                )
                for vote_yes in (True, False)
            ]
        menu += [
            Demand(kind="nominate", target=other, charge="suspect")
            for other in others
            if other not in meeting.nominated
        ]
    return menu


def demand_fits(world: World, demand: Demand, debtor: str) -> bool:
    """Checks whether the debtor (the person asked) is in a position to meet this demand at all.

    For example, only the holder of an item can hand it over, and only the commander can assign a seat.
    """
    debtor_actor = world.actors[debtor]
    match demand.kind:
        case "give_item":
            return demand.item is not None and world.items[demand.item].holder == debtor
        case "back_successor":
            return SECURITY_TAG in debtor_actor.access and demand.target != debtor
        case "open_door":
            door = world.doors[demand.door or ""]
            return door.required_access is None or door.required_access in debtor_actor.access
        case kind if kind in COMMANDER_KINDS:
            return world.command.commander == debtor and demand.target != debtor
        case kind if kind in MEETING_KINDS:
            return debtor in meeting_present(world) and demand.target != debtor
    return True


def demand_terms(demand: Demand, debtor: str, creditor: str) -> list[ConditionNode]:
    """Converts an accepted demand into commitment terms: conditions checked against truth every tick.

    Args:
        demand: The accepted demand.
        debtor: The character who agreed to meet the demand.
        creditor: The character who made the demand and is owed.

    Returns:
        The conditions the debtor must make true (e.g. the creditor holds the item) or keep true
        (e.g. the secret is never told). Empty for a demand kind with no terms.
    """
    match demand.kind:
        case "give_item":
            return [PredicateNode(pred="holds", actor=creditor, item=demand.item)]
        case "back_successor":
            return [PredicateNode(pred="backed_successor_is", actor=demand.target)]
        case "vote":
            return [
                PredicateNode(
                    pred="voted",
                    actor=debtor,
                    target=demand.target,
                    charge=demand.charge,
                    vote_yes=demand.vote_yes,
                )
            ]
        case "nominate":
            return [
                PredicateNode(
                    pred="nominated", actor=debtor, target=demand.target, charge=demand.charge
                )
            ]
        case "stay_silent":
            pattern = PropositionPattern(
                subject=creditor, predicate=EXPOSED_PREDICATE, object=demand.secret
            )
            return [
                NotNode.model_validate(
                    {"not": PredicateNode(pred="told", actor=debtor, prop=pattern)}
                )
            ]
        case "grant_access":
            return [PredicateNode(pred="has_access", actor=creditor, value=demand.access_tag)]
        case "open_door":
            return [
                NotNode.model_validate({"not": PredicateNode(pred="door_locked", door=demand.door)})
            ]
        case "be_at":
            return [PredicateNode(pred="at", actor=debtor, location=demand.location)]
        case "assign_seat":
            return [PredicateNode(pred="on_manifest", actor=demand.target)]
        case "strike_seat":
            return [
                NotNode.model_validate(
                    {"not": PredicateNode(pred="on_manifest", actor=demand.target)}
                )
            ]
    return []
