"""Tests how an NPC's legal action options are scored before the model picks one (docs/03 §4.1).

An option that would complete an objective, or keep a promise the NPC made, is pinned (always shown to
the model) and scores above options that only move an objective forward.
"""

from hidden_agenda.agents.models import ScoredOption
from hidden_agenda.agents.options import score_options
from hidden_agenda.core.models import (
    ActionOption,
    ActionParams,
    Commitment,
    ObjectiveState,
    PredicateNode,
)
from hidden_agenda.epistemics.models import KnowledgeView, ObjectiveView
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.setup import new_run
from tests.builders import WorldBuilder, content

OKAFOR = "char:okafor"
BRANDT = "char:brandt"
KEYS = "item:snowcat_keys"


def station() -> RunContext:
    """Starts a run with Okafor, holding the snowcat keys, and Brandt together in the mess."""
    builder = WorldBuilder.start().at(OKAFOR, "loc:mess").at(BRANDT, "loc:mess").give(KEYS, OKAFOR)
    return new_run(content(), builder.build(), 1)


def view_of(ctx: RunContext) -> KnowledgeView:
    """Builds Okafor's knowledge view at the current game time."""
    return build_knowledge_view(ctx, OKAFOR, CognitionState(), ctx.state.world.t)


def scored(ctx: RunContext, view: KnowledgeView) -> list[ScoredOption]:
    """Scores the options in the view, best first."""
    tags: dict[str, list[str]] = {
        definition.id: list(definition.utility.tags) for definition in ctx.content.actions.values()
    }
    return score_options(view, tags, ctx.tuning.utility, ctx.tuning.rolls.notice_base)


def option(label: str, advances: list[str]) -> ActionOption:
    """Builds a certain, riskless wait option about the keys that advances the given objective predicates."""
    return ActionOption(
        option_id=f"opt:{label}", def_id="wait", params=ActionParams(), label=label,
        success=1.0, risk=0.0, advances=advances, entities=[KEYS], targets_player=False,
    )  # fmt: skip


def test_an_option_that_completes_an_objective_outranks_one_that_only_advances_it() -> None:
    """The option that satisfies the objective's last unmet predicate ranks first and is pinned."""
    ctx = station()
    objective = ObjectiveView(
        id="obj:x", text="Get the keys to the garage", kind="core", priority=1.0, entities=[OKAFOR, KEYS],
        predicates=["at", "holds"], believed_met=False, unmet_predicates=["holds"],
    )  # fmt: skip
    finishing, helping = option("finish", ["holds"]), option("help", ["at"])
    view = view_of(ctx).model_copy(update={"objectives": [objective], "options": [helping, finishing]})

    ranked = scored(ctx, view)

    assert [scored_option.option.label for scored_option in ranked] == ["finish", "help"]
    assert ranked[0].pinned
    assert not ranked[1].pinned


def test_a_met_objective_gives_full_relevance_not_completes() -> None:
    """An option serving an objective already believed met gets the full-relevance score but is not pinned."""
    ctx = station()
    met = ObjectiveView(
        id="obj:x", text="Keep the keys", kind="core", priority=1.0, entities=[OKAFOR, KEYS],
        predicates=["holds"], believed_met=True, unmet_predicates=[],
    )  # fmt: skip
    view = view_of(ctx).model_copy(update={"objectives": [met], "options": [option("keep", ["holds"])]})

    ranked = scored(ctx, view)

    assert not ranked[0].pinned
    assert round(ranked[0].utility, 6) == round(ctx.tuning.utility.full, 6)


def test_an_actor_does_not_make_every_self_action_complete_an_objective() -> None:
    """Including the actor itself is not enough to advance that actor's objective."""
    ctx = station()
    objective = ObjectiveView(
        id="obj:x",
        text="Escape",
        kind="core",
        priority=1.0,
        entities=[OKAFOR],
        predicates=["departed"],
        believed_met=False,
        unmet_predicates=["departed"],
    )
    wait = option("self", ["departed"]).model_copy(update={"entities": [OKAFOR]})
    view = view_of(ctx).model_copy(update={"objectives": [objective], "options": [wait]})

    ranked = scored(ctx, view)

    assert not ranked[0].pinned


def give_to_brandt(ranked: list[ScoredOption]) -> ScoredOption:
    """Returns the scored option to give something to Brandt."""
    return next(
        scored_option
        for scored_option in ranked
        if scored_option.option.def_id == "give" and scored_option.option.params.target == BRANDT
    )


def test_a_promise_to_hand_over_an_item_makes_give_outrank_waiting() -> None:
    """After Okafor promises Brandt the keys, giving them to Brandt is pinned and outscores waiting."""
    ctx = station()
    okafor = ctx.state.world.actors[OKAFOR]
    okafor.traits = okafor.traits.model_copy(update={"vindictiveness": 0.0})
    unbound = give_to_brandt(scored(ctx, view_of(ctx)))
    terms = [PredicateNode(pred="holds", actor=BRANDT, item=KEYS)]
    ctx.state.world.commitments["commit:1"] = Commitment(
        id="commit:1", debtor=OKAFOR, creditor=BRANDT, kind="promise", mode="achieve", terms=terms,
        after_t=ctx.state.world.t, deadline_t=ctx.state.world.t + 60, status="open",
    )  # fmt: skip

    ranked = scored(ctx, view_of(ctx))
    give = give_to_brandt(ranked)
    wait = next(scored_option for scored_option in ranked if scored_option.option.def_id == "wait")

    assert give.utility > wait.utility
    assert give.utility > unbound.utility
    assert give.pinned
    assert not unbound.pinned


def test_an_objective_view_knows_whether_it_is_met_and_what_is_missing() -> None:
    """Okafor's take-command objective shows `commander_is` unmet until Okafor becomes commander."""
    ctx = station()
    ctx.state.world.objectives[OKAFOR] = [ObjectiveState(objective_id="obj:take_command", priority=1.0)]

    missing = view_of(ctx).objectives[0]
    ctx.state.world.command.commander = OKAFOR
    held = view_of(ctx).objectives[0]

    assert (missing.believed_met, missing.unmet_predicates) == (False, ["commander_is"])
    assert (held.believed_met, held.unmet_predicates) == (True, [])
