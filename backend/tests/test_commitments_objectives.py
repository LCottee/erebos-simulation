"""Tests commitments, the condition evaluator, and objective resolution.

A commitment is a promise one character owes another (here, Reyes promising Hale to stay silent). Conditions
are structured checks evaluated either against the true world or against one actor's view of it.
"""

from hidden_agenda.core.models import (
    Commitment,
    KnownWorld,
    NotNode,
    ObjectiveState,
    PredicateNode,
    PropositionPattern,
)
from hidden_agenda.epistemics.conditions import EvalContext, KnownSource, evaluate
from hidden_agenda.objectives.resolution import resolve_objectives
from hidden_agenda.sim.truth_source import TruthSource
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import ScriptStep
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import step_tick
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.apply import apply_change
from hidden_agenda.sim.models import (
    ActorStatusChanged,
    CommitmentChanged,
    ObjectiveAdded,
    SecretExposed,
)
from hidden_agenda.core.models import ActionParams, Proposition
from tests.builders import WorldBuilder, content

SILENCE = PredicateNode(
    pred="told", actor="self", prop=PropositionPattern(subject="char:hale", predicate="took")
)


def silence_commitment(deadline: int = 1000) -> Commitment:
    """Builds Reyes's open promise to Hale never to tell anyone that Hale took something."""
    return Commitment(
        id="commit:1",
        debtor="char:reyes",
        creditor="char:hale",
        kind="silence",
        mode="maintain",
        terms=[NotNode(not_=SILENCE)],
        after_t=360,
        deadline_t=deadline,
        status="open",
    )


def accusation_run(listener_room: str, creditor_room: str) -> RunContext:
    """Starts a run where Reyes, bound by the silence promise, tells Quinlan in the mess that Hale took the sample.

    Args:
        listener_room: Where Quinlan is.
        creditor_room: Where Hale, who is owed the silence, is.
    """
    world = (
        WorldBuilder.start()
        .at("char:reyes", "loc:mess")
        .at("char:quinlan", listener_room)
        .at("char:hale", creditor_room)
        .build()
    )
    claim = Proposition(subject="char:hale", predicate="took", object="item:sample_erb7")
    script = ScriptStep(
        at_t=365,
        actor="char:reyes",
        def_id="converse",
        params=ActionParams(target="char:quinlan", choice="in_person", claims=[claim]),
    )
    ctx = new_run(content(), world, 1, scripts=[script])
    apply_change(ctx.state, CommitmentChanged(commitment=silence_commitment()))
    return ctx


def test_silence_breach_unseen_by_creditor_is_unknown_to_them() -> None:
    """A broken silence promise Hale does not witness is broken, but Hale does not know and feels no differently."""
    ctx = accusation_run("loc:mess", "loc:plant")
    step_tick(ctx)

    commitment = ctx.state.world.commitments["commit:1"]
    assert commitment.status == "broken"
    assert commitment.known_broken_by == set()
    assert "char:hale" not in ctx.state.minds.relationships


def test_silence_breach_in_front_of_creditor_costs_trust() -> None:
    """Breaking the silence promise in front of Hale lets Hale know, and lowers Hale's trust in Reyes."""
    ctx = accusation_run("loc:mess", "loc:mess")
    step_tick(ctx)

    commitment = ctx.state.world.commitments["commit:1"]
    assert commitment.known_broken_by == {"char:hale"}
    assert ctx.state.minds.relationships["char:hale"]["char:reyes"].trust < 0.5


def test_commitment_is_void_when_a_party_dies() -> None:
    """A commitment becomes void when one of its parties dies."""
    ctx = new_run(content(), WorldBuilder.start().build(), 1)
    apply_change(ctx.state, CommitmentChanged(commitment=silence_commitment()))
    apply_change(ctx.state, ActorStatusChanged(actor="char:hale", status="dead"))
    step_tick(ctx)

    assert ctx.state.world.commitments["commit:1"].status == "void"


def test_conditions_read_truth_or_one_actors_view() -> None:
    """"Hale is at the plant" is true in the world but not in the view of Quinlan, who has not seen it."""
    world = WorldBuilder.start().at("char:hale", "loc:plant").build()
    ctx = new_run(content(), world, 1)
    at_plant = PredicateNode(pred="at", actor="char:hale", location="loc:plant")
    truth = EvalContext(
        owner="char:quinlan", player_id="char:player", source=TruthSource(state=ctx.state)
    )
    view: KnownWorld = build_known_world(ctx.state, "char:quinlan", None)
    known = EvalContext(
        owner="char:quinlan", player_id="char:player", source=KnownSource(known=view)
    )

    assert evaluate(at_plant, truth)
    assert not evaluate(at_plant, known)


def test_keep_secret_fails_when_exposed_and_succeeds_at_the_end_otherwise() -> None:
    """A keep-secret objective fails as soon as the secret is exposed, and otherwise succeeds at the end of the run."""
    ctx = new_run(content(), WorldBuilder.start().build(), 1)
    for actor in ("char:hale", "char:reyes"):
        secret = "secret:debt" if actor == "char:hale" else "secret:erased"
        apply_change(
            ctx.state,
            ObjectiveAdded(
                actor=actor,
                state=ObjectiveState(
                    objective_id="obj:keep_secret_until_deadline",
                    bindings={"secret": secret},
                    priority=1.0,
                ),
            ),
        )
    apply_change(ctx.state, SecretExposed(secret_id="secret:debt"))
    definitions = content().objectives

    during = resolve_objectives(TruthSource(state=ctx.state), definitions, "char:player", at_end=False)
    end = resolve_objectives(TruthSource(state=ctx.state), definitions, "char:player", at_end=True)

    assert [(resolved.actor, resolved.status) for resolved in during] == [("char:hale", "failed")]
    assert ("char:reyes", "succeeded") in [(resolved.actor, resolved.status) for resolved in end]


def test_escape_with_sample_is_decisive_and_ends_the_run() -> None:
    """Reyes departing with the sample completes a decisive objective, and the tick ends the run."""
    world = WorldBuilder.start().give("item:sample_erb7", "char:reyes").build()
    ctx = new_run(content(), world, 1)
    apply_change(
        ctx.state,
        ObjectiveAdded(
            actor="char:reyes",
            state=ObjectiveState(
                objective_id="obj:escape_with_sample",
                priority=1.0,
            ),
        ),
    )
    apply_change(ctx.state, ActorStatusChanged(actor="char:reyes", status="departed"))

    result = step_tick(ctx)

    assert result.ended
    assert ctx.state.world.objectives["char:reyes"][0].status == "succeeded"
    assert ctx.events[-1].type == "run_ended"
    
