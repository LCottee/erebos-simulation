"""Tests the Storyteller's pacing inputs and metrics: player stagnation, evidence counts, tension and the act.

Stagnation is how many minutes the player has gone without learning anything new about the incident.
"""

import asyncio

from hidden_agenda.core.models import Proposition
from hidden_agenda.director.metrics import compute_metrics
from hidden_agenda.epistemics.models import Fact, FactAdded, KnowledgeAdded, KnowledgeEntry
from hidden_agenda.runtime.committing import system_event
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import build_director_inputs, culprit_cap
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.turn import advance
from tests.builders import content

SEED = 3


def player_learns(ctx: RunContext, prop: Proposition) -> None:
    """Adds a new fact and records that the player saw it, as a system event."""
    fact = Fact(id="fact:pending_1", prop=prop, created_by="scenario")
    entry = KnowledgeEntry(fact_id=fact.id, channel="sight", t=ctx.state.world.t)
    system_event(
        ctx,
        "test_knowledge",
        [FactAdded(fact=fact), KnowledgeAdded(actor=ctx.player_id, entry=entry)],
        [],
    )


def stagnation(ctx: RunContext) -> int:
    """Returns the player's current stagnation in minutes."""
    return compute_metrics(build_director_inputs(ctx), ctx.tuning.storyteller).player_stagnation


def test_player_stagnation_grows_while_waiting_and_resets_on_progress() -> None:
    """Waiting 30 minutes adds 30 to stagnation, and learning where the missing item is resets it to 0."""
    ctx = start_run(content(), SEED, "Ash")
    asyncio.run(advance(ctx, 30))
    before = stagnation(ctx)
    asyncio.run(advance(ctx, 30))
    assert stagnation(ctx) == before + 30

    incident = ctx.incident
    assert incident is not None
    now = ctx.state.world.t
    player_learns(
        ctx,
        Proposition(
            subject=incident.item, predicate="is_in", object=incident.scene, t_from=now, t_to=now
        ),
    )

    assert stagnation(ctx) == 0


def test_evidence_the_player_finds_is_counted_for_the_implicated_actor_and_lifts_the_cap() -> None:
    """Learning where a piece of evidence against the culprit is counts it for the culprit and lifts the culprit's
    competence cap, which the Storyteller holds only until the player has such evidence.
    """
    ctx = start_run(content(), SEED, "Ash")
    assert ctx.truth is not None
    culprit = ctx.truth.roles["culprit"]
    trace = next(
        node
        for node in ctx.truth.evidence
        if node.implicates == culprit and node.artifact in ctx.state.world.items
    )
    assert build_director_inputs(ctx).player_evidence_for.get(culprit, 0) == 0
    assert culprit_cap(ctx) is not None

    holder = ctx.state.world.items[trace.artifact].holder
    now = ctx.state.world.t
    player_learns(
        ctx,
        Proposition(subject=trace.artifact, predicate="is_in", object=holder, t_from=now, t_to=now),
    )

    assert build_director_inputs(ctx).player_evidence_for[culprit] >= 1
    assert culprit_cap(ctx) is None


def test_tension_rises_toward_the_deadline_and_the_act_follows_the_clock() -> None:
    """Tension is higher in the evening than the morning, and the act moves from 1 to 3 with the clock."""
    ctx = start_run(content(), SEED, "Ash")
    story = ctx.tuning.storyteller
    morning = build_director_inputs(ctx)
    evening = morning.model_copy(update={"t": story.act3_t + 30})

    early, late = compute_metrics(morning, story), compute_metrics(evening, story)

    assert late.tension > early.tension
    assert (early.act, late.act) == (1, 3)
