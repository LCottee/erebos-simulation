"""Tests how characters form beliefs from what they are told, catch lies, and infer new claims by rule.

A claim is something asserted, which may be false; a belief is a character's confidence (0 to 1) in a claim.
Inference applies fixed rules to known facts, for example "Hale's keycard opened the cold store, so Hale was
there".
"""

import pytest

from hidden_agenda.core.models import Proposition
from hidden_agenda.epistemics.beliefs import Hearing, posterior
from hidden_agenda.epistemics.inference import run_inference
from hidden_agenda.epistemics.models import (
    Assertion,
    Belief,
    BeliefSet,
    Claim,
    ClaimAdded,
    Fact,
    FactAdded,
    KnowledgeAdded,
    KnowledgeEntry,
    LogFact,
    MindsInput,
)
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import step_tick
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.apply import apply_change
from hidden_agenda.core.models import ActionParams
from tests.builders import INCIDENT, WorldBuilder, content

TOOK = Proposition(subject="char:hale", predicate="took", object="item:sample_erb7")


def hearing(trust: float = 1.0, repeat: float = 1.0, evidence: float = 0.0) -> Hearing:
    """Builds Quinlan hearing a lie from Reyes, with full credulity and persuasion and the given other factors."""
    assertion = Assertion(
        id="assert:1",
        speaker="char:reyes",
        listeners=["char:quinlan"],
        claim_id="claim:1",
        t=0,
        sincere=False,
    )
    return Hearing(
        assertion=assertion,
        listener="char:quinlan",
        trust=trust,
        credulity=1.0,
        persuasion=1.0,
        repeat=repeat,
        evidence=evidence,
    )


def test_belief_formula_weights() -> None:
    """Confidence scales with trust, rises with plausibility, falls with repetition and is capped for hearsay."""
    tuning = content().tuning.belief
    neutral = posterior(0.0, hearing(trust=0.5), 0, tuning)

    assert neutral == pytest.approx(0.5 * tuning.assertion_weight)
    assert posterior(0.0, hearing(trust=0.5), 1, tuning) > neutral
    assert posterior(0.0, hearing(trust=0.5), -1, tuning) < neutral
    assert posterior(0.0, hearing(trust=0.5, repeat=0.5), 0, tuning) < neutral
    assert posterior(0.0, hearing(trust=1.0, evidence=1.0), 1, tuning) == tuning.max_from_hearsay


def converse_run(claims: list[Proposition], seed: int = 1) -> RunContext:
    """Starts a run where Reyes tells Quinlan the given claims in the mess at 06:05."""
    world = WorldBuilder.start().at("char:reyes", "loc:mess").at("char:quinlan", "loc:mess").build()
    script = ScriptStep(
        at_t=365,
        actor="char:reyes",
        def_id="converse",
        params=ActionParams(target="char:quinlan", choice="in_person", claims=claims),
    )
    return new_run(content(), world, seed, scripts=[script])


def quinlan_confidence(ctx: RunContext, prop: Proposition) -> float:
    """Returns Quinlan's highest confidence in any claim of the proposition, or 0 if none."""
    minds = ctx.state.minds
    return max(
        (
            belief.confidence
            for claim_id, belief in minds.beliefs.get("char:quinlan", {}).items()
            if minds.claims[claim_id].prop == prop
        ),
        default=0.0,
    )


def test_listener_belief_rises_and_records_who_said_it() -> None:
    """Quinlan gains some belief that Hale took the sample, and is certain that Reyes said so."""
    ctx = converse_run([TOOK])
    step_tick(ctx)

    assert quinlan_confidence(ctx, TOOK) > 0.0
    assert (
        quinlan_confidence(
            ctx, Proposition(subject="char:reyes", predicate="asserted", object="claim:1")
        )
        == 1.0
    )


def test_contradicted_claim_is_caught_as_a_lie() -> None:
    """When Quinlan knows a fact contradicting Reyes's claim, Reyes is caught lying and loses Quinlan's trust."""
    alibi = Proposition(
        subject="char:hale", predicate="took", object="item:sample_erb7", negated=True
    )
    ctx = converse_run([TOOK])
    apply_change(ctx.state, FactAdded(fact=Fact(id="fact:900", prop=alibi, created_by="scenario")))
    apply_change(
        ctx.state,
        KnowledgeAdded(
            actor="char:quinlan", entry=KnowledgeEntry(fact_id="fact:900", channel="sight", t=0)
        ),
    )
    step_tick(ctx)

    caught = [event for event in ctx.events if event.type == "caught_lying"]
    assert [(event.actor, event.targets) for event in caught] == [("char:reyes", ["char:quinlan"])]
    relationship = ctx.state.minds.relationships["char:quinlan"]["char:reyes"]
    assert relationship.trust < 0.5


def test_echo_guard_ignores_a_claim_heard_back_from_its_source() -> None:
    """Quinlan gains no belief from hearing back a claim that Quinlan originally started."""
    ctx = converse_run([TOOK])
    apply_change(
        ctx.state, ClaimAdded(claim=Claim(id="claim:900", prop=TOOK, origin="char:quinlan"))
    )
    apply_change(
        ctx.state,
        BeliefSet(
            actor="char:reyes",
            belief=Belief(
                claim_id="claim:900",
                confidence=0.7,
                sources=["char:quinlan"],
                t_updated=0,
            ),
        ),
    )
    step_tick(ctx)

    assert quinlan_confidence(ctx, TOOK) == 0.0


def test_door_log_presence_needs_a_known_keycard_owner() -> None:
    """A door log of Hale's keycard lets Quinlan infer Hale was in the cold store.

    The inference holds only once Quinlan knows whose card it is.
    """
    world = WorldBuilder.start().build()
    ctx = new_run(content(), world, 1, incident=INCIDENT)
    door_log = Proposition(
        subject="item:keycard_hale",
        predicate="door_open",
        object="loc:cold_store",
        t_from=150,
        t_to=150,
    )
    now = ctx.state.world.t

    def infer() -> list[Proposition]:
        minds_input = MindsInput(
            t=now,
            events=[],
            minds=ctx.state.minds,
            known={"char:quinlan": build_known_world(ctx.state, "char:quinlan", INCIDENT)},
            records_read={"char:quinlan": [LogFact(record_id="log:1", prop=door_log)]},
        )
        changes = run_inference(
            minds_input, content().inference_rules, ["owner"], content().tuning.belief, 5
        )
        return [change.claim.prop for change in changes if isinstance(change, ClaimAdded)]

    assert infer() == []

    owner = Proposition(subject="item:keycard_hale", predicate="has_property", object="char:hale")
    apply_change(ctx.state, FactAdded(fact=Fact(id="fact:901", prop=owner, created_by="scenario")))
    apply_change(
        ctx.state,
        KnowledgeAdded(
            actor="char:quinlan", entry=KnowledgeEntry(fact_id="fact:901", channel="sight", t=now - 5)
        ),
    )
    concluded = infer()

    assert (
        Proposition(
            subject="char:hale", predicate="was_at", object="loc:cold_store", t_from=150, t_to=150
        )
        in concluded
    )
    
