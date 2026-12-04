"""Turns what characters perceive into beliefs using fixed, rule-based inference (docs/02 §2.3).

Knowledge is a fact an actor perceived directly; a belief is the actor's confidence (0..1) in a claim,
which may be false. Each tick, for every actor, the rules in `inference_rules.yaml` match against
what is new for that actor (facts it perceived, log records it read, beliefs that just changed) and
conclude new beliefs, such as "Reyes was at the scene, so Reyes may be the culprit". Chains across
ticks weaken because each step multiplies confidences. No LLM is involved.
"""

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import BeliefTuning, InferenceRule
from hidden_agenda.core.ids import ClaimId
from hidden_agenda.core.models import Proposition
from hidden_agenda.epistemics.claims import props_contradict, unify
from hidden_agenda.epistemics.filters import FILTERS, FilterContext
from hidden_agenda.epistemics.models import (
    Belief,
    BeliefSet,
    Claim,
    ClaimAdded,
    CulpritCap,
    MindChange,
    Minds,
    MindsInput,
)

PENDING_CLAIM = "claim:pending_{}"
CULPRIT_PREDICATE = "is_culprit_of"


class Premise(BaseModel):
    """One proposition an inference rule may use as a premise.

    `source` is where it came from: `observed` (a perceived fact), `read_log` (a log record the actor
    read) or `believed` (one of the actor's beliefs). `confidence` is 1.0 except for beliefs.
    """

    source: str
    prop: Proposition
    confidence: float


class PremiseMatch(BaseModel):
    """A partial match of a rule's premises: variable bindings and the propositions matched so far.

    `believed_confidence` is the product of the confidences of the matched beliefs, or None if no
    belief premise has matched yet.
    """

    bindings: dict[str, str]
    props: list[Proposition]
    believed_confidence: float | None


class ClaimLookup(BaseModel):
    """A claim id, plus the changes that add the claim if it did not exist yet."""

    claim_id: ClaimId
    created: list[MindChange]


class ClaimLedger(BaseModel):
    """The claims and beliefs written so far in one minds step, so later rules see earlier writes.

    `cap` is the Storyteller's culprit cap (handicap S4, docs/06 §A2): until it lifts, no NPC may be
    more than `cap.ceiling` sure that the true culprit did it, which keeps NPCs from solving the
    mystery before the player.
    """

    minds: Minds
    new_claims: dict[ClaimId, Claim] = {}
    beliefs: dict[str, dict[ClaimId, Belief]] = {}
    cap: CulpritCap | None = None

    def claim_for(self, prop: Proposition, origin: str) -> ClaimLookup:
        """Finds the claim for a proposition, creating one with a placeholder id if none exists.

        Placeholder ids look like `claim:pending_0`; the runtime replaces them with real ids.

        Args:
            prop: The proposition the claim states.
            origin: Who or what first made the claim (`perception`, `inference` or an actor id), used
                only if a new claim is created.

        Returns:
            The claim id and the changes that add it, which are empty if the claim already existed.
        """
        for claim in [*self.minds.claims.values(), *self.new_claims.values()]:
            if claim.prop == prop:
                return ClaimLookup(claim_id=claim.id, created=[])
        claim = Claim(id=PENDING_CLAIM.format(len(self.new_claims)), prop=prop, origin=origin)
        self.new_claims[claim.id] = claim
        return ClaimLookup(claim_id=claim.id, created=[ClaimAdded(claim=claim)])

    def belief(self, actor_id: str, claim_id: ClaimId) -> Belief | None:
        """Returns the actor's current belief in a claim, including writes made earlier in this step."""
        written = self.beliefs.get(actor_id, {}).get(claim_id)
        return written or self.minds.beliefs.get(actor_id, {}).get(claim_id)

    def set_belief(self, actor_id: str, belief: Belief) -> MindChange:
        """Records a belief and returns the change that writes it.

        If the belief says the true culprit is guilty, its confidence is first lowered to the culprit
        cap ceiling, unless the actor is exempt from the cap.
        """
        cap = self.cap
        if cap is not None and actor_id != cap.exempt and belief.confidence > cap.ceiling:
            prop = self.prop_of(belief.claim_id)
            if prop.predicate == CULPRIT_PREDICATE and prop.subject == cap.culprit:
                belief = belief.model_copy(update={"confidence": cap.ceiling})
        self.beliefs.setdefault(actor_id, {})[belief.claim_id] = belief
        return BeliefSet(actor=actor_id, belief=belief)

    def prop_of(self, claim_id: ClaimId) -> Proposition:
        """Returns the proposition a claim states, whether the claim is stored or new this step."""
        claim = self.minds.claims.get(claim_id) or self.new_claims[claim_id]
        return claim.prop


def gather_premises(minds_input: MindsInput, actor_id: str, tick_min: int) -> list[Premise]:
    """Returns the premises that are new for an actor this tick.

    These are facts perceived this tick, log records read this tick, and beliefs updated during the
    previous tick (from `t - tick_min` up to, but not including, `t`).
    """
    minds = minds_input.minds
    observed = [
        Premise(source="observed", prop=minds.facts[entry.fact_id].prop, confidence=1.0)
        for entry in minds.knowledge.get(actor_id, [])
        if entry.t == minds_input.t
    ]
    records = [
        Premise(source="read_log", prop=record.prop, confidence=1.0)
        for record in minds_input.records_read.get(actor_id, [])
    ]
    believed = [
        Premise(
            source="believed", prop=minds.claims[belief.claim_id].prop, confidence=belief.confidence
        )
        for _, belief in sorted(minds.beliefs.get(actor_id, {}).items())
        if minds_input.t - tick_min <= belief.t_updated < minds_input.t
    ]
    return observed + records + believed


def match_rule(rule: InferenceRule, premises: list[Premise]) -> list[PremiseMatch]:
    """Returns every way the rule's `when` patterns can match the premises with consistent bindings.

    Each pattern must match one premise of the same source. Filters are not applied here.
    """
    matches = [PremiseMatch(bindings={}, props=[], believed_confidence=None)]
    for premise_spec in rule.when:
        extended: list[PremiseMatch] = []
        for match in matches:
            extended += [
                PremiseMatch(
                    bindings=bound,
                    props=[*match.props, premise.prop],
                    believed_confidence=(
                        premise.confidence * (match.believed_confidence or 1.0)
                        if premise.source == "believed"
                        else match.believed_confidence
                    ),
                )
                for premise in premises
                if premise.source == premise_spec.source
                and (bound := unify(premise_spec.pattern, premise.prop, match.bindings)) is not None
            ]
        matches = extended
    return matches


def apply_filters(
    rule: InferenceRule, match: PremiseMatch, ctx: FilterContext
) -> list[dict[str, str]]:
    """Runs a rule's filters in order over one match and returns the bindings that survive.

    Filters may reject a match or bind new variables, and one match can yield several bindings.
    """
    results = [match.bindings]
    for spec in rule.filters:
        context = ctx.model_copy(update={"premises": match.props})
        results = [
            extended
            for bindings in results
            for extended in FILTERS[spec.filter](spec, bindings, context)
        ]
    return results


def conclude(
    rule: InferenceRule, bindings: dict[str, str], match: PremiseMatch
) -> Proposition | None:
    """Builds the proposition the rule concludes, or returns None if a variable is still unbound.

    With `time_from_source`, the conclusion takes the time range of the first matched premise.
    """
    conclusion = rule.then
    subject = bindings.get(conclusion.subject, conclusion.subject)
    object_id = bindings.get(conclusion.object, conclusion.object) if conclusion.object else None
    if subject.startswith("?") or (object_id is not None and object_id.startswith("?")):
        return None
    first_premise = match.props[0]
    return Proposition(
        subject=subject,
        predicate=conclusion.predicate,
        object=object_id,
        t_from=first_premise.t_from if conclusion.time_from_source else None,
        t_to=first_premise.t_to if conclusion.time_from_source else None,
    )


def knowledge_beats_belief(
    ledger: ClaimLedger, actor_id: str, premises: list[Premise], belief_tuning: BeliefTuning, t: int
) -> list[MindChange]:
    """Lowers the actor's beliefs that new knowledge contradicts to `contradicted_floor`.

    Only perceived facts and read log records count as knowledge here; beliefs already at or below
    the floor are left alone.

    Args:
        ledger: The claims and beliefs written so far this step.
        actor_id: The actor whose beliefs are checked.
        premises: The actor's new premises this tick.
        belief_tuning: Belief thresholds.
        t: Game time (minutes since 00:00 day 1), stored as the beliefs' update time.
    """
    changes: list[MindChange] = []
    known = [premise.prop for premise in premises if premise.source in {"observed", "read_log"}]
    for claim_id, belief in sorted(ledger.minds.beliefs.get(actor_id, {}).items()):
        prop = ledger.prop_of(claim_id)
        if belief.confidence <= belief_tuning.contradicted_floor:
            continue
        if any(props_contradict(prop, fact) for fact in known):
            lowered = belief.model_copy(
                update={"confidence": belief_tuning.contradicted_floor, "t_updated": t}
            )
            changes.append(ledger.set_belief(actor_id, lowered))
    return changes


def run_inference(
    minds_input: MindsInput,
    rules: list[InferenceRule],
    implicating_keys: list[str],
    belief_tuning: BeliefTuning,
    tick_min: int,
) -> list[MindChange]:
    """Runs every inference rule once for every actor, on what is new for that actor this tick.

    Args:
        minds_input: Everything the minds step may read this tick.
        rules: Inference rules in file order.
        implicating_keys: Item property keys (such as glove fibres) that implicate the actor they name.
        belief_tuning: Belief thresholds.
        tick_min: Minutes per tick, used to find beliefs that changed during the previous tick.

    Returns:
        Claim and belief changes. New claims have placeholder ids that the runtime replaces.
    """
    ledger = ClaimLedger(minds=minds_input.minds, cap=minds_input.culprit_cap)
    changes: list[MindChange] = []
    for actor_id in sorted(minds_input.known):
        premises = gather_premises(minds_input, actor_id, tick_min)
        if not premises:
            continue
        changes += knowledge_beats_belief(ledger, actor_id, premises, belief_tuning, minds_input.t)
        ctx = FilterContext(
            known=minds_input.known[actor_id], implicating_keys=implicating_keys, premises=[]
        )
        for rule in rules:
            changes += fire_rule(rule, premises, ctx, ledger, minds_input.t)
    return changes


def fire_rule(
    rule: InferenceRule, premises: list[Premise], ctx: FilterContext, ledger: ClaimLedger, t: int
) -> list[MindChange]:
    """Applies one rule for one actor and returns the claim and belief changes it produces.

    A rule never concludes anything about the reasoning actor itself, and never lowers an existing
    belief: a conclusion is written only if it is more confident than what the actor already believes.

    Args:
        rule: The inference rule.
        premises: The actor's new premises this tick.
        ctx: The filter context for the reasoning actor.
        ledger: The claims and beliefs written so far this step.
        t: Game time (minutes since 00:00 day 1), stored as the beliefs' update time.
    """
    actor_id = ctx.known.actor
    changes: list[MindChange] = []
    for match in match_rule(rule, premises):
        for bindings in apply_filters(rule, match, ctx):
            prop = conclude(rule, bindings, match)
            if prop is None or prop.subject == actor_id:
                continue
            confidence = rule.then.confidence * (match.believed_confidence or 1.0)
            lookup = ledger.claim_for(prop, "inference")
            existing = ledger.belief(actor_id, lookup.claim_id)
            if existing is not None and existing.confidence >= confidence:
                continue
            sources = sorted({*(existing.sources if existing else []), rule.id})
            belief = Belief(
                claim_id=lookup.claim_id, confidence=confidence, sources=sources, t_updated=t
            )
            changes += [*lookup.created, ledger.set_belief(actor_id, belief)]
    return changes
