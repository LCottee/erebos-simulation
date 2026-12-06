"""Executors for conversation: `converse`, `say` and `end_conversation` (docs/03 §6, §7).

An NPC-to-NPC exchange arrives already resolved on the proposal (`params.exchange`), planned by the
runtime from what each side knows. The executor only writes its results: the claims each side
asserted, any commitments agreed, and a conversation record. Readable dialogue prose is generated
later, and only if the player could hear it or the debrief needs it.

Terms used here: a claim is something a character says is true, which may be false. An assertion
is one act of telling a claim to listeners. The told ledger records, per speaker, what they told
to whom.
"""

from hidden_agenda.core.models import (
    CommitmentKind,
    ConversationRecord,
    ExchangePlan,
    Proposal,
    Proposition,
    PropositionRef,
    Relationship,
    TurnDecision,
)
from hidden_agenda.epistemics.claims import props_match
from hidden_agenda.epistemics.models import Assertion, AssertionAdded, Claim, ClaimAdded, ToldEntry
from hidden_agenda.epistemics.topics import topic_key
from hidden_agenda.sim.demands import demand_fits
from hidden_agenda.sim.derived import entity_names, human_id
from hidden_agenda.sim.models import (
    AvoidSet,
    CommitmentChanged,
    ConversationChanged,
    ConversationRecorded,
    Event,
    OpenConversation,
    RuleContext,
    SpokenClaimInput,
    StateChange,
    TranscriptLine,
)
from hidden_agenda.sim.rules.common import Pending, make_event
from hidden_agenda.sim.rules.executors.base import register_executor
from hidden_agenda.sim.rules.executors.social import demand_commitment

BELIEVES_AT = 0.5
CLAIM_LINES = {"share", "answer"}


def speaker_believes(ctx: RuleContext, speaker: str, prop: Proposition) -> bool:
    """Returns whether the speaker knows a matching fact or believes a matching claim.

    A claim counts as believed at confidence `BELIEVES_AT` or above. This decides whether telling
    the proposition is sincere or a lie.
    """
    minds = ctx.minds
    knows = any(props_match(minds.facts[entry.fact_id].prop, prop) for entry in minds.knowledge.get(speaker, []))
    believes = any(
        belief.confidence >= BELIEVES_AT and props_match(minds.claims[claim_id].prop, prop)
        for claim_id, belief in minds.beliefs.get(speaker, {}).items()
    )
    return knows or believes


def assertion_changes(
    ctx: RuleContext, proposal: Proposal, listeners: list[str], pending: Pending
) -> list[StateChange]:
    """Returns the claim, assertion and told-ledger changes for every claim the proposal's actor states."""
    return spoken_claim_changes(
        ctx,
        SpokenClaimInput(
            speaker=proposal.actor,
            props=proposal.params.claims,
            listeners=listeners,
            text=proposal.params.text,
        ),
        pending,
    )


def spoken_claim_changes(
    ctx: RuleContext,
    statement: SpokenClaimInput,
    pending: Pending,
) -> list[StateChange]:
    """Returns the claim, assertion and told-ledger changes for a speaker telling the listeners each proposition.

    A proposition nobody has claimed before becomes a new claim. A claim told to several listeners
    at once is one assertion, with a told-ledger entry per listener.

    Args:
        ctx: The active run or rule context.
        pending: The pending event accumulator.
        statement: The speaker, propositions, listeners and spoken text.
    """
    changes: list[StateChange] = []
    for prop in statement.props:
        claim = next((existing for existing in ctx.minds.claims.values() if existing.prop == prop), None)
        claim = claim or next(
            (change.claim for change in changes if isinstance(change, ClaimAdded) and change.claim.prop == prop),
            None,
        )
        if claim is None:
            fact = next(
                (known.id for known in ctx.minds.facts.values() if props_match(known.prop, prop)),
                None,
            )
            claim = Claim(id=pending.next("claim"), prop=prop, origin=statement.speaker, matches_fact=fact)
            changes.append(ClaimAdded(claim=claim))
        sincere = speaker_believes(ctx, statement.speaker, prop)
        assertion = Assertion(
            id=pending.next("assert"),
            speaker=statement.speaker,
            listeners=statement.listeners,
            claim_id=claim.id,
            t=ctx.world.t,
            sincere=sincere,
            utterance=statement.text,
            tell=tell_roll(ctx, statement.speaker, statement.listeners, claim.id, sincere),
        )
        told = [
            ToldEntry(listener=listener, claim_id=claim.id, t=ctx.world.t, sincere=sincere)
            for listener in statement.listeners
        ]
        changes.append(AssertionAdded(assertion=assertion, told_entries=told))
    return changes


def tell_roll(ctx: RuleContext, speaker: str, listeners: list[str], claim_id: str, sincere: bool) -> bool:
    """Rolls whether the player, listening in the same room, notices a tell (a sign of lying) on this line.

    Storyteller rule S5 (docs/06, docs/04 §16): NPC lies can show a tell, a lie repeated to the
    player is harder to spot each time, and a stressed speaker can show a false tell while telling
    the truth. Always False unless the player is a listener in the speaker's room.
    """
    world = ctx.world
    player = human_id(world)
    if player not in listeners or speaker == player or world.actors[player].location != world.actors[speaker].location:
        return False
    rolls = ctx.tuning.rolls
    if sincere:
        return ctx.rolls.chance(
            "director",
            rolls.false_tell_base + rolls.false_tell_per_stress * world.actors[speaker].stress,
        )
    earlier_lies = sum(
        1 for assertion in ctx.minds.assertions
        if assertion.speaker == speaker and assertion.claim_id == claim_id
        and player in assertion.listeners and not assertion.sincere
    )  # fmt: skip
    return ctx.rolls.chance("director", rolls.npc_lie_tell * rolls.repeat_tell_factor**earlier_lies)


def exchange_changes(
    ctx: RuleContext, proposal: Proposal, plan: ExchangePlan, pending: Pending
) -> tuple[list[StateChange], list[TurnDecision]]:
    """Returns the assertions, commitments and recorded decisions of a resolved NPC-to-NPC exchange (docs/03 §7).

    Whether each line is sincere depends on the speaker's own knowledge and beliefs; an insincere
    answer is recorded as a lie. If the initiator's request is accepted, the receiver takes on a
    commitment (a threat if the initiator threatened, a deal if they offered something, otherwise
    a demand). If the initiator's offer is accepted, the initiator takes on the matching deal.
    """
    target = proposal.params.target or ""
    listener_of = {proposal.actor: target, target: proposal.actor}
    changes: list[StateChange] = []
    decisions: list[TurnDecision] = []
    for line in plan.lines:
        if line.prop is None or line.act not in CLAIM_LINES:
            continue
        changes += spoken_claim_changes(
            ctx,
            SpokenClaimInput(
                speaker=line.speaker,
                props=[line.prop],
                listeners=[listener_of[line.speaker]],
                text=None,
            ),
            pending,
        )
        if line.act == "answer" and not speaker_believes(ctx, line.speaker, line.prop):
            decisions.append(TurnDecision(kind="lie", prop=ref_of(line.prop)))
    demands_by_act = {line.act: line.demand for line in plan.lines if line.speaker == proposal.actor and line.demand}
    if not demands_by_act:
        return changes, decisions
    accepted = any(line.act == "accept" for line in plan.lines)
    decisions.append(TurnDecision(kind="accept_request" if accepted else "refuse_request"))
    request, offer = demands_by_act.get("request"), demands_by_act.get("offer")
    kind: CommitmentKind = "threat" if "threaten" in demands_by_act else "deal" if offer else "demand"
    if accepted and request is not None and demand_fits(ctx.world, request, target):
        request_params = proposal.params.model_copy(update={"demand": request})
        changes.append(
            CommitmentChanged(
                commitment=demand_commitment(ctx, proposal.model_copy(update={"params": request_params}), kind, pending)
            )
        )
    if accepted and offer is not None and demand_fits(ctx.world, offer, proposal.actor):
        offer_params = proposal.params.model_copy(update={"demand": offer, "target": proposal.actor})
        offer_proposal = proposal.model_copy(update={"actor": target, "params": offer_params})
        changes.append(CommitmentChanged(commitment=demand_commitment(ctx, offer_proposal, "deal", pending)))
    return changes, decisions


def ref_of(prop: Proposition) -> PropositionRef:
    """Converts a proposition to the form LLM output uses (no times), for storing in a decision record."""
    return PropositionRef(subject=prop.subject, predicate=prop.predicate, object=prop.object, negated=prop.negated)


@register_executor("converse")
def converse(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Starts a conversation with the target.

    With the player involved, this opens a live conversation whose starting patience (how long the
    NPC will keep talking) depends on the NPC's affinity for the player. Between two NPCs, it writes
    the pre-resolved exchange and a conversation record for the debrief.
    """
    world = ctx.world
    target = proposal.params.target or ""
    actor = world.actors[proposal.actor]
    human = next((a.id for a in world.actors.values() if a.controller == "human"), None)
    plan = proposal.params.exchange
    if plan is not None and human not in {actor.id, target}:
        changes, decisions = exchange_changes(ctx, proposal, plan, pending)
    else:
        changes, decisions = assertion_changes(ctx, proposal, [target], pending), []
    if human in {actor.id, target}:
        partner = target if human == actor.id else actor.id
        talker = ctx.tuning.talker
        relationship = ctx.minds.relationships.get(partner, {}).get(human or "", Relationship())
        patience = min(
            1.0,
            max(0.0, talker.patience_base + talker.patience_per_affinity * relationship.affinity),
        )
        conversation = OpenConversation(
            id=pending.next("conv"),
            partner=partner,
            channel="in_person",
            started_t=world.t,
            patience=patience,
        )
        changes.append(ConversationChanged(conversation=conversation))
    else:
        record = ConversationRecord(
            id=pending.next("conv"),
            participants=sorted([actor.id, target]),
            location=actor.location,
            channel="in_person",
            t_start=world.t,
            duration_min=ctx.tuning.rules.conversation_exchange_min,
            goals=plan.goals if plan else {},
            assertion_ids=[change.assertion.id for change in changes if isinstance(change, AssertionAdded)],
            commitment_ids=[change.commitment.id for change in changes if isinstance(change, CommitmentChanged)],
            lines=plan.lines if plan else [],
            decisions=decisions,
        )
        changes.append(ConversationRecorded(record=record))
    return [make_event(ctx, proposal, changes, targets=[target], text=proposal.params.text)]


@register_executor("say")
def say(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Adds one line to the player's open conversation and asserts any claims it carries.

    Each player line lowers the NPC's patience, more so for a topic the player has already pressed
    (docs/03 §6.1). An NPC line that carries a demand means the NPC accepted the player's request,
    so it becomes the NPC's commitment to the player. Returns no events if no conversation is open.
    """
    conversation = ctx.world.conversation
    if conversation is None:
        return []
    human = next(a.id for a in ctx.world.actors.values() if a.controller == "human")
    listener = conversation.partner if proposal.actor == human else human
    changes = assertion_changes(ctx, proposal, [listener], pending)
    demand = proposal.params.demand
    if demand is not None and proposal.actor != human:
        player_request = proposal.model_copy(
            update={
                "actor": human,
                "params": proposal.params.model_copy(update={"target": proposal.actor}),
            }
        )
        changes.append(CommitmentChanged(commitment=demand_commitment(ctx, player_request, "demand", pending)))
    text = proposal.params.text or ""
    line = TranscriptLine(t=ctx.world.t, speaker=proposal.actor, text=text)
    patience, topics = conversation.patience, conversation.topics_asked
    if proposal.actor == human:
        talker = ctx.tuning.talker
        topic = topic_key(entity_names(ctx.world), text)
        times_pressed = topics.get(topic, 0) if topic else 0
        patience = max(0.0, patience - talker.patience_per_exchange - talker.patience_repeat * times_pressed)
        topics = {**topics, topic: times_pressed + 1} if topic else topics
    updated = conversation.model_copy(
        update={
            "transcript": [*conversation.transcript, line],
            "patience": patience,
            "topics_asked": topics,
        }
    )
    changes.append(ConversationChanged(conversation=updated))
    return [make_event(ctx, proposal, changes, targets=[listener], text=proposal.params.text)]


@register_executor("end_conversation")
def end_conversation(ctx: RuleContext, proposal: Proposal, pending: Pending) -> list[Event]:
    """Closes the player's open conversation.

    If the NPC partner is the one walking out, with no patience left, they refuse to talk to the
    player again for `talker.avoid_min` minutes.
    """
    del pending
    conversation = ctx.world.conversation
    partner = conversation.partner if conversation else ""
    changes: list[StateChange] = [ConversationChanged(conversation=None)]
    if conversation is not None and proposal.actor == partner and conversation.patience <= 0:
        changes.append(AvoidSet(actor=partner, until_t=ctx.world.t + ctx.tuning.talker.avoid_min))
    return [make_event(ctx, proposal, changes, targets=[partner])]
