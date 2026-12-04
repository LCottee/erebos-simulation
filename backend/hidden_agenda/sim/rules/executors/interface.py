"""Executors for public speech and for actions that move evidence and secrets between characters.

Covers the station PA, presenting evidence, confessing, exposing a secret with leverage, flagging
a suspect and the player's `clarify` correction (docs/04 §5.3, §5.4, §6).
"""

from hidden_agenda.core.models import Proposal
from hidden_agenda.epistemics.models import (
    KnowledgeAdded,
    KnowledgeEntry,
    RecordSeen,
    RecordSeenAdded,
    ToldDropped,
)
from hidden_agenda.sim.derived import human_id, meeting_present
from hidden_agenda.sim.models import (
    AbilityGranted,
    AbilityState,
    AbilityStateSet,
    AbilityUnlocked,
    ActorSuspicion,
    Event,
    LeverageChanged,
    MeetingChanged,
    RuleContext,
    SecretExposed,
    StateChange,
)
from hidden_agenda.sim.rules.common import (
    PENDING_EVENT,
    Pending,
    current_fact,
    fact_added,
    make_event,
)
from hidden_agenda.sim.rules.executors.base import register_executor
from hidden_agenda.sim.rules.executors.talk import assertion_changes

GONE_STATUSES = {"dead", "departed"}
CRIME_TAG = "crime"
EXPOSED_PREDICATE = "has_secret"
SHOWN_CHANNEL = "sight"
FOUND_IN = "is_in"


def station_listeners(ctx: RuleContext, speaker: str) -> list[str]:
    """Returns the ids of everyone still on the station who hears the PA, except the speaker, sorted."""
    return sorted(
        actor.id
        for actor in ctx.world.actors.values()
        if actor.id != speaker and actor.status not in GONE_STATUSES
    )


def show_evidence(
    ctx: RuleContext, presenter: str, evidence_id: str, listeners: list[str], pending: Pending
) -> list[StateChange]:
    """Gives the listeners the raw evidence, never the presenter's conclusion about it.

    The evidence can be an item (its properties, plus where the presenter knows it was found), a
    log record, a known fact, or a camera recording entry (the facts the tape shows).

    Args:
        evidence_id: An item id, log record id, fact id, or the event id of a recording entry.
    """
    world, minds = ctx.world, ctx.minds
    now = world.t
    changes: list[StateChange] = []
    fact_ids: list[str] = []
    if evidence_id in world.items:
        for prop in world.items[evidence_id].properties:
            fact = fact_added(current_fact(ctx, "has_property", evidence_id, prop.value), pending)
            changes.append(fact)
            fact_ids.append(fact.fact.id)
        fact_ids += [
            entry.fact_id for entry in minds.knowledge.get(presenter, [])
            if (known := minds.facts.get(entry.fact_id)) is not None
            and known.prop.subject == evidence_id and known.prop.predicate == FOUND_IN
        ]  # fmt: skip
    elif evidence_id in minds.facts:
        fact_ids.append(evidence_id)
    elif any(record.id == evidence_id for record in world.logs):
        changes += [
            RecordSeenAdded(
                actor=listener, seen=RecordSeen(kind="log", record_id=evidence_id, t=now)
            )
            for listener in listeners
        ]
    else:
        tape_entries = [entry for entry in world.recordings if entry.event_id == evidence_id]
        fact_ids += [fact_id for entry in tape_entries for fact_id in entry.facts]
    changes += [
        KnowledgeAdded(
            actor=listener, entry=KnowledgeEntry(fact_id=fact_id, channel=SHOWN_CHANNEL, t=now)
        )
        for listener in listeners
        for fact_id in fact_ids
    ]
    return changes


@register_executor("public_statement")
def public_statement(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Speaks over the station PA, asserting every claim on the proposal to the whole station."""
    listeners = station_listeners(ctx, proposal.actor)
    changes = assertion_changes(ctx, proposal, listeners, pending)
    return [make_event(ctx, proposal, changes, targets=[], text=proposal.params.text)]


@register_executor("present_evidence")
def present_evidence(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Shows an item or record to everyone at the meeting, or else to the player's conversation partner.

    If a nomination is under debate at the meeting, this event is added to that nomination's
    evidence list (a `guilty` verdict needs at least one piece, docs/04 §7.1).
    """
    world = ctx.world
    evidence = proposal.params.record or proposal.params.item or ""
    meeting = world.meeting
    in_meeting = meeting is not None and proposal.actor in meeting_present(world)
    if in_meeting:
        listeners = [attendee for attendee in meeting_present(world) if attendee != proposal.actor]
    else:
        conversation = world.conversation
        player = human_id(world)
        partner = conversation.partner if conversation else ""
        listeners = [partner if proposal.actor == player else player or ""]
    changes = show_evidence(ctx, proposal.actor, evidence, listeners, pending)
    if in_meeting and meeting is not None and meeting.current is not None:
        current = meeting.current.model_copy(
            update={"evidence_event_ids": [*meeting.current.evidence_event_ids, PENDING_EVENT]}
        )
        changes.append(MeetingChanged(meeting=meeting.model_copy(update={"current": current})))
    return [make_event(ctx, proposal, changes, targets=[evidence, *listeners])]


@register_executor("confess")
def confess(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Makes one of the actor's own secrets public and gives the actor the secret's `on_reveal` ability.

    Some secrets grant a special ability once revealed. If the actor already holds that ability,
    it is unlocked and its use limit is removed; otherwise it is granted with its normal uses.
    """
    secret_id = proposal.params.secret or ""
    actor = ctx.world.actors[proposal.actor]
    changes: list[StateChange] = [
        SecretExposed(secret_id=secret_id),
        fact_added(current_fact(ctx, EXPOSED_PREDICATE, actor.id, secret_id), pending),
    ]
    reveal_ability = ctx.content.secrets[secret_id].on_reveal
    held = next((state for state in actor.abilities if state.ability_id == reveal_ability), None)
    if reveal_ability is not None and held is not None:
        changes += [
            AbilityUnlocked(actor=actor.id, ability_id=reveal_ability),
            AbilityStateSet(
                actor=actor.id, ability_id=reveal_ability, uses_left=None, ready_t=held.ready_t
            ),
        ]
    elif reveal_ability is not None:
        uses = (
            ctx.content.abilities[reveal_ability].uses
            if reveal_ability in ctx.content.abilities
            else None
        )
        changes.append(
            AbilityGranted(
                actor=actor.id, ability=AbilityState(ability_id=reveal_ability, uses_left=uses)
            )
        )
    return [make_event(ctx, proposal, changes, targets=[], text=proposal.params.text)]


@register_executor("expose")
def expose(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Uses a piece of leverage (a secret the actor can prove) to expose its owner over the PA.

    The secret becomes public, everyone on the station is shown the proof, and the leverage is
    spent. If the secret is tagged `crime` and its owner was `clear`, they become a `suspect`.
    """
    world = ctx.world
    leverage = world.leverage[proposal.params.leverage or ""]
    listeners = station_listeners(ctx, proposal.actor)
    changes: list[StateChange] = [
        SecretExposed(secret_id=leverage.secret_id),
        fact_added(
            current_fact(ctx, EXPOSED_PREDICATE, leverage.about, leverage.secret_id), pending
        ),
        LeverageChanged(leverage=leverage.model_copy(update={"spent": True})),
    ]
    for proof in leverage.proof_ids:
        changes += show_evidence(ctx, proposal.actor, proof, listeners, pending)
    crime = CRIME_TAG in ctx.content.secrets[leverage.secret_id].tags
    if crime and world.actors[leverage.about].suspicion == "clear":
        changes.append(ActorSuspicion(actor=leverage.about, level="suspect"))
    return [make_event(ctx, proposal, changes, targets=[leverage.about], text=proposal.params.text)]


@register_executor("flag_suspect")
def flag_suspect(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Shows the evidence to everyone in the actor's room and publicly marks the target a suspect."""
    world = ctx.world
    target = proposal.params.target or ""
    evidence = proposal.params.record or proposal.params.item or ""
    here = world.actors[proposal.actor].location
    listeners = sorted(
        actor.id
        for actor in world.actors.values()
        if actor.location == here
        and actor.id != proposal.actor
        and actor.status not in GONE_STATUSES
    )
    changes = show_evidence(ctx, proposal.actor, evidence, listeners, pending)
    changes.append(ActorSuspicion(actor=target, level="suspect"))
    return [make_event(ctx, proposal, changes, targets=[target, evidence])]


@register_executor("clarify")
def clarify(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Lets the player withdraw one interpretation of their most recent line.

    When the game reads a player's free-text line as several claims, each claim is recorded in the
    player's told ledger (the record of what they told whom). The `choice` parameter is the index
    of the claim to drop, in the order they were recorded. Only the player's own record changes:
    what the listener already heard stands. Returns a failed event if the index is out of range.
    """
    del pending
    told = ctx.minds.told.get(proposal.actor, [])
    latest = max((entry.t for entry in told), default=None)
    latest_claim_ids = list(dict.fromkeys(entry.claim_id for entry in told if entry.t == latest))
    index = int(proposal.params.choice or "0")
    if not 0 <= index < len(latest_claim_ids):
        event = make_event(ctx, proposal, [], targets=[], text="nothing to clarify")
        return [event.model_copy(update={"outcome": "failure"})]
    changes: list[StateChange] = [
        ToldDropped(actor=proposal.actor, claim_id=latest_claim_ids[index], t=latest or 0)
    ]
    return [make_event(ctx, proposal, changes, targets=[])]
