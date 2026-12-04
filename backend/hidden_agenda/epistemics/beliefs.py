"""Updates what listeners believe after hearing someone assert a claim (docs/02 §2.4).

An assertion is one character telling others a claim (a statement that may be false). Each
listener's belief in it is a confidence between 0 and 1, moved by a fixed formula that weighs trust
in the speaker, the listener's credulity, the speaker's persuasion skill, repetition, presented
evidence and whether the claim fits facts the listener already knows. A claim that contradicts a
known fact also catches the speaker in a lie.
"""

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import BeliefTuning
from hidden_agenda.core.ids import ActorId
from hidden_agenda.core.models import Proposition, Relationship
from hidden_agenda.epistemics.claims import props_contradict, props_match
from hidden_agenda.epistemics.inference import ClaimLedger
from hidden_agenda.epistemics.models import Assertion, Belief, MindChange, MindsInput


class LieCaught(BaseModel):
    """A listener who caught a speaker in a lie. The runtime emits one `caught_lying` event for each."""

    listener: ActorId
    speaker: ActorId
    assertion_id: str


class AssertionResult(BaseModel):
    """The belief changes caused by this tick's assertions, and the lies listeners caught."""

    changes: list[MindChange]
    caught: list[LieCaught]


class Hearing(BaseModel):
    """The inputs to the belief formula for one listener hearing one assertion.

    `trust` and `credulity` are 0..1; `persuasion` and `repeat` are multipliers; `evidence` is a
    flat bonus added when the speaker presented an item, log or recording.
    """

    assertion: Assertion
    listener: ActorId
    trust: float
    credulity: float
    persuasion: float
    repeat: float
    evidence: float


def plausibility(prop: Proposition, known: list[Proposition]) -> int:
    """Scores a claim against the listener's known facts.

    Returns:
        -1 if any known fact contradicts the claim, +1 if one matches it, otherwise 0.
    """
    if any(props_contradict(prop, fact) for fact in known):
        return -1
    return 1 if any(props_match(prop, fact) for fact in known) else 0


def posterior(prior: float, hearing: Hearing, plausible: int, tuning: BeliefTuning) -> float:
    """Computes the listener's new confidence in a claim after hearing it asserted.

    Args:
        prior: The listener's confidence in the claim before hearing it (0 if they had no belief).
        hearing: Trust, credulity, persuasion, repetition and evidence for this assertion.
        plausible: The plausibility score: +1, 0 or -1 from the listener's known facts.
        tuning: Belief formula weights from `tuning.yaml`.

    Returns:
        The new confidence, never below 0 and never above `max_from_hearsay`.
    """
    delta = (
        hearing.credulity
        * hearing.trust
        * hearing.persuasion
        * (1 - prior)
        * tuning.assertion_weight
        * hearing.repeat
        + hearing.evidence
    )
    if plausible < 0:
        delta *= tuning.contradiction_factor
    if plausible > 0:
        delta *= tuning.corroboration_factor
    return min(tuning.max_from_hearsay, max(0.0, prior + delta))


def build_hearing(
    minds_input: MindsInput, assertion: Assertion, listener: ActorId, tuning: BeliefTuning
) -> Hearing:
    """Collects the belief formula inputs for one listener hearing one assertion.

    Repetition is counted from earlier assertions of the same claim by the same speaker to this listener.
    """
    relationship = minds_input.minds.relationships.get(listener, {}).get(
        assertion.speaker, Relationship()
    )
    earlier_repeats = sum(
        1
        for other in minds_input.minds.assertions
        if other.t < assertion.t
        and other.speaker == assertion.speaker
        and other.claim_id == assertion.claim_id
        and listener in other.listeners
    )
    return Hearing(
        assertion=assertion,
        listener=listener,
        trust=relationship.trust,
        credulity=minds_input.known[listener].me.traits.credulity,
        persuasion=1 + tuning.persuasion_factor * minds_input.persuasion.get(assertion.speaker, 0),
        repeat=tuning.repeat_factor**earlier_repeats,
        evidence=tuning.evidence_bonus if assertion.evidence else 0.0,
    )


def update_listener_beliefs(
    minds_input: MindsInput, hearing: Hearing, ledger: ClaimLedger, tuning: BeliefTuning
) -> AssertionResult:
    """Updates one listener's beliefs after hearing one assertion.

    Raises the listener's belief in the claim, lowers beliefs the claim contradicts, and records that
    the speaker said it. If the claim contradicts a fact the listener knows, the listener also comes
    to believe the speaker lied. Does nothing if the listener is already a source of the speaker's
    own belief, so nobody is persuaded by their own rumour coming back to them.
    """
    assertion, listener = hearing.assertion, hearing.listener
    speaker_belief = ledger.belief(assertion.speaker, assertion.claim_id)
    if speaker_belief is not None and listener in speaker_belief.sources:
        return AssertionResult(changes=[], caught=[])
    prop = ledger.prop_of(assertion.claim_id)
    known = [
        minds_input.minds.facts[entry.fact_id].prop
        for entry in minds_input.minds.knowledge.get(listener, [])
    ]
    plausible = plausibility(prop, known)
    prior_belief = ledger.belief(listener, assertion.claim_id)
    prior = prior_belief.confidence if prior_belief else 0.0
    sources = sorted({*(prior_belief.sources if prior_belief else []), assertion.speaker})
    changes = [
        ledger.set_belief(
            listener,
            Belief(
                claim_id=assertion.claim_id,
                confidence=posterior(prior, hearing, plausible, tuning),
                sources=sources,
                t_updated=minds_input.t,
            ),
        )
    ]
    changes += lower_contradicted_beliefs(ledger, hearing, prop, tuning, minds_input.t)
    speaker_asserted = ledger.claim_for(
        Proposition(subject=assertion.speaker, predicate="asserted", object=assertion.claim_id),
        "perception",
    )
    changes += [
        *speaker_asserted.created,
        ledger.set_belief(
            listener,
            Belief(
                claim_id=speaker_asserted.claim_id,
                confidence=1.0,
                sources=[assertion.speaker],
                t_updated=minds_input.t,
            ),
        ),
    ]
    if plausible >= 0:
        return AssertionResult(changes=changes, caught=[])
    speaker_lied = ledger.claim_for(
        Proposition(subject=assertion.speaker, predicate="lied_about", object=assertion.claim_id),
        "perception",
    )
    changes += [
        *speaker_lied.created,
        ledger.set_belief(
            listener,
            Belief(
                claim_id=speaker_lied.claim_id,
                confidence=tuning.caught_lie_confidence,
                sources=[assertion.id],
                t_updated=minds_input.t,
            ),
        ),
    ]
    caught = LieCaught(listener=listener, speaker=assertion.speaker, assertion_id=assertion.id)
    return AssertionResult(changes=changes, caught=[caught])


def lower_contradicted_beliefs(
    ledger: ClaimLedger, hearing: Hearing, prop: Proposition, tuning: BeliefTuning, t: int
) -> list[MindChange]:
    """Lowers every listener belief that the asserted claim contradicts.

    This is how an alibi works: "I was in the medbay at 02:00" weakens the listener's belief that the
    speaker was at the scene.

    Args:
        ledger: The claims and beliefs written so far this step.
        hearing: The belief formula inputs for this listener.
        prop: The asserted proposition.
        tuning: Belief formula weights.
        t: Game time (minutes since 00:00 day 1), stored as the beliefs' update time.
    """
    changes: list[MindChange] = []
    for claim_id, belief in sorted(ledger.minds.beliefs.get(hearing.listener, {}).items()):
        if not props_contradict(prop, ledger.prop_of(claim_id)):
            continue
        reduction = (
            hearing.credulity
            * hearing.trust
            * hearing.persuasion
            * belief.confidence
            * tuning.assertion_weight
            * hearing.repeat
            + hearing.evidence
        )
        lowered = belief.model_copy(
            update={"confidence": max(0.0, belief.confidence - reduction), "t_updated": t}
        )
        changes.append(ledger.set_belief(hearing.listener, lowered))
    return changes


def apply_assertions(minds_input: MindsInput, tuning: BeliefTuning) -> AssertionResult:
    """Applies the belief formula to every assertion made this tick, once per listener.

    The speaker is never a listener of their own assertion, and listeners with no `KnownWorld` in this
    tick's input are skipped.

    Args:
        minds_input: Everything the minds step may read this tick.
        tuning: Belief formula weights.

    Returns:
        The belief changes and the lies listeners caught.
    """
    ledger = ClaimLedger(minds=minds_input.minds, cap=minds_input.culprit_cap)
    changes: list[MindChange] = []
    caught: list[LieCaught] = []
    for assertion in sorted(
        (a for a in minds_input.minds.assertions if a.t == minds_input.t), key=lambda a: a.id
    ):
        for listener in sorted(set(assertion.listeners) - {assertion.speaker}):
            if listener not in minds_input.known:
                continue
            result = update_listener_beliefs(
                minds_input, build_hearing(minds_input, assertion, listener, tuning), ledger, tuning
            )
            changes += result.changes
            caught += result.caught
    return AssertionResult(changes=changes, caught=caught)
