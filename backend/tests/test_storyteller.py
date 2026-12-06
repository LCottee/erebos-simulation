"""Tests the Storyteller's powers to steer NPCs toward the player's drama (docs/06 §A2).

The powers are numbered S1 to S11 in the design doc: S1 holds back dramatic NPC actions until the player can
see them, S2 draws NPCs toward the player ("gravity"), S4 caps NPC certainty about the true culprit, S5 gives
NPC lies a visible tell, S7 makes impairment unfair to NPCs, S10 deals a new objective when the player's
fails, and S11 orders NPC model calls when the budget is short.
"""

from hidden_agenda.agents.options import term_applies
from hidden_agenda.api import project
from hidden_agenda.core.models import ActionOption, ActionParams, Proposal, Proposition, UtilityTerm
from hidden_agenda.director.models import DirectorInputs, StoryMetrics
from hidden_agenda.director.policy import gravity, live_goals
from hidden_agenda.epistemics.inference import ClaimLedger
from hidden_agenda.epistemics.models import (
    AssertionAdded,
    Belief,
    Claim,
    CulpritCap,
    KnowledgeAdded,
    Minds,
)
from hidden_agenda.runtime.cognition import strategic_job_order
from hidden_agenda.runtime.committing import system_event
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.storyteller import hold_step, post_tick_step
from hidden_agenda.sim.models import LogRecord, SpokenClaimInput
from hidden_agenda.sim.rules.common import Pending
from hidden_agenda.sim.rules.executors import EXECUTORS
from hidden_agenda.sim.rules.executors.talk import spoken_claim_changes
from tests.builders import WorldBuilder, content, proposal

PLAYER, HALE, REYES, OKAFOR, VAHL = (
    "char:player",
    "char:hale",
    "char:reyes",
    "char:okafor",
    "char:vahl",
)
TICK = "evt:000001"


def started_run(*placements: tuple[str, str]) -> RunContext:
    """Starts a run with the given (actor, location) placements."""
    builder = WorldBuilder.start()
    for actor, place in placements:
        builder = builder.at(actor, place)
    return new_run(content(), builder.build(), 1)


def never_skip(ctx: RunContext) -> None:
    """Sets the chance that the Storyteller skips holding a dramatic action to zero."""
    story = ctx.tuning.storyteller.model_copy(update={"s1_skip_p": 0.0})
    ctx.tuning = ctx.tuning.model_copy(update={"storyteller": story})


def force_rolls(ctx: RunContext, probability: float) -> None:
    """Clamps every chance roll to the given probability, so 1.0 always succeeds."""
    ctx.rolls.min_p = ctx.rolls.max_p = probability


def dramatic(actor: str) -> Proposal:
    """Builds a strategic proposal by the actor to destroy Hale's glove, which counts as a dramatic action."""
    return proposal(actor, "destroy_item", item="item:glove_hale").model_copy(update={"source": "strategic"})


def test_an_unseen_dramatic_proposal_is_held_and_released_after_the_maximum_hold() -> None:
    """S1: a dramatic action the player cannot see is held for two ticks, then released on the third."""
    ctx = started_run((PLAYER, "loc:mess"), (HALE, "loc:lab_b"))
    never_skip(ctx)
    scheme = dramatic(HALE)

    assert hold_step(ctx, [scheme], TICK) == []
    assert hold_step(ctx, [], TICK) == []
    released = hold_step(ctx, [], TICK)

    assert [held.def_id for held in released] == ["destroy_item"]
    assert ctx.state.world.director.held == []


def test_a_dramatic_proposal_the_player_can_see_is_never_held() -> None:
    """S1: a dramatic action in the player's room goes ahead at once."""
    ctx = started_run((PLAYER, "loc:lab_b"), (HALE, "loc:lab_b"))
    never_skip(ctx)

    assert [passed.actor for passed in hold_step(ctx, [dramatic(HALE)], TICK)] == [HALE]


def inputs(**update: object) -> DirectorInputs:
    """Builds Storyteller inputs for an 11:40 mid-run moment, with any fields overridden by keyword."""
    base = DirectorInputs(
        t=700, start_t=360, deadline_t=1080, culprit=HALE, player=PLAYER, player_location="loc:mess",
        player_channels=["loc:mess"], player_in_person=["loc:mess"],
        npc_locations={HALE: "loc:lab_b", REYES: "loc:garage", OKAFOR: "loc:mess", VAHL: "loc:control"},
        player_status="free", player_suspicion="clear", act_ends_t=900, last_contact_t=600,
        last_player_progress_t=600, last_npc_action_t=600, npcs_with_objectives=[HALE, REYES, OKAFOR, VAHL],
    )  # fmt: skip
    return base.model_copy(update=update)


def metrics(debt: dict[str, int]) -> StoryMetrics:
    """Builds act-2 story metrics with the given spotlight debt (minutes since each NPC was on screen)."""
    return StoryMetrics(
        tension=0.2,
        player_contact_gap=100,
        player_stagnation=0,
        stagnation=0,
        spotlight_debt=debt,
        act=2,
    )


def test_gravity_is_high_for_at_most_two_npcs_and_never_for_one_already_in_the_room() -> None:
    """S2: the two most overdue NPCs not already with the player get high gravity; only a warned attacker's is
    aggressive.
    """
    story = content().tuning.storyteller
    debt = {HALE: 50, REYES: 40, OKAFOR: 900, VAHL: 10}

    directives = gravity(metrics(debt), inputs(player_warned_by={REYES}), story)
    bonus = {directive.actor: directive.terms[0].bonus for directive in directives}

    assert {actor for actor, value in bonus.items() if value == story.gravity_high} == {HALE, REYES}
    assert bonus[OKAFOR] == bonus[VAHL] == story.gravity_base
    aggression = {directive.actor: directive.terms[0].aggression for directive in directives}
    assert aggression[REYES] and not aggression[HALE]


def test_gravity_skips_aggression_against_an_unwarned_player() -> None:
    """S2: a gravity bonus without aggression does not apply to an attack on the player; one with it does."""
    ctx = started_run((PLAYER, "loc:mess"), (REYES, "loc:mess"))
    view = build_knowledge_view(ctx, REYES, CognitionState(), ctx.state.world.t)
    attack = ActionOption(
        option_id="o1", def_id="kill", params=ActionParams(target=PLAYER), label="Kill",
        success=1.0, risk=0.0, advances=[], entities=[PLAYER], targets_player=True,
    )  # fmt: skip
    unwarned = UtilityTerm(applies_to="targets_player", bonus=0.4, aggression=False)
    warned = unwarned.model_copy(update={"aggression": True})

    assert not term_applies(unwarned, attack, view, ["aggression"])
    assert term_applies(warned, attack, view, ["aggression"])


def ledger_with(subject: str) -> tuple[ClaimLedger, str]:
    """Builds a claim ledger with one "subject is the culprit" claim and Hale's 0.75 culprit cap; returns it and
    the claim id.
    """
    claim = Claim(
        id="claim:c1",
        prop=Proposition(subject=subject, predicate="is_culprit_of", object="incident:x"),
        origin="inference",
    )
    cap = CulpritCap(culprit=HALE, ceiling=0.75, exempt=PLAYER)
    return ClaimLedger(minds=Minds(claims={claim.id: claim}), cap=cap), claim.id


def test_npc_culprit_beliefs_are_capped_only_about_the_true_culprit() -> None:
    """S4: an NPC's belief that Hale did it is capped at 0.75; the player's, and beliefs about others, are not."""
    ledger, claim_id = ledger_with(HALE)
    sure = Belief(claim_id=claim_id, confidence=0.95, sources=[], t_updated=0)
    capped = ledger.set_belief(REYES, sure)
    uncapped = ledger.set_belief(PLAYER, sure)
    innocent_ledger, innocent = ledger_with(REYES)
    wrong = innocent_ledger.set_belief(OKAFOR, sure.model_copy(update={"claim_id": innocent}))

    assert capped.belief.confidence == 0.75  # type: ignore[union-attr]
    assert uncapped.belief.confidence == wrong.belief.confidence == 0.95  # type: ignore[union-attr]


def told(ctx: RunContext, speaker: str) -> AssertionAdded:
    """Has the speaker tell the player the lie that Vahl is in the garage, and returns the recorded assertion."""
    now = ctx.state.world.t
    lie = Proposition(subject=VAHL, predicate="was_at", object="loc:garage", t_from=now, t_to=now)
    changes = spoken_claim_changes(
        ctx.rules(),
        SpokenClaimInput(
            speaker=speaker,
            props=[lie],
            listeners=[PLAYER],
            text="Vahl was in the garage.",
        ),
        Pending(),
    )
    system_event(ctx, "test_spoken", changes, [])
    return next(change for change in changes if isinstance(change, AssertionAdded))


def test_an_npc_lie_told_in_person_can_show_a_tell_and_the_player_sees_it() -> None:
    """S5: a lie told to the player face to face can show a tell, and it appears in the player's testimony list."""
    ctx = started_run((PLAYER, "loc:mess"), (REYES, "loc:mess"))
    force_rolls(ctx, 1.0)

    assert told(ctx, REYES).assertion.tell
    assert project.testimony(ctx)[0].tell


def test_no_lie_tell_through_a_wall() -> None:
    """S5: a lie told from another room never shows a tell."""
    ctx = started_run((PLAYER, "loc:mess"), (REYES, "loc:garage"))
    force_rolls(ctx, 1.0)

    assert not told(ctx, REYES).assertion.tell


def test_an_impaired_npc_misses_an_item_and_is_not_told() -> None:
    """S7: an impaired NPC's search finds nothing and gives no sign that anything was missed."""
    ctx = new_run(
        content(),
        WorldBuilder.start().at(HALE, "loc:mess").give("item:glove_hale", "loc:mess").build(),
        1,
    )
    ctx.state.world.actors[HALE].impaired_until_t = ctx.state.world.t + 60
    force_rolls(ctx, 1.0)

    [event] = EXECUTORS["search"](ctx.rules(), proposal(HALE, "search"), Pending())

    assert not any(isinstance(change, KnowledgeAdded) for change in event.changes)
    assert not ctx.state.world.searched


def test_an_impaired_player_reads_logs_marked_unreliable() -> None:
    """S7: logs an impaired player reads are flagged unreliable, and some readings have the wrong person."""
    ctx = start_run(content(), 3, "Ash")
    world = ctx.state.world
    world.actors[ctx.player_id].impaired_until_t = world.t + 60
    world.actors[ctx.player_id].location = "loc:control"
    prop = Proposition(subject=HALE, predicate="was_at", object="loc:garage", t_from=300, t_to=300)
    world.logs.append(LogRecord(id="log:900", t=300, source="environment", prop=prop, text_key="frostbite"))
    force_rolls(ctx, 1.0)

    [event] = EXECUTORS["read_logs"](
        ctx.rules(), proposal(ctx.player_id, "read_logs", t_from=0, t_to=world.t), Pending()
    )
    system_event(ctx, "test_read", event.changes, [])

    lines = project.logs_read(ctx)
    assert lines and all(line.unreliable for line in lines)
    assert any(seen.swapped_actor for seen in ctx.state.minds.records_seen[ctx.player_id])


def test_a_suspect_player_is_dealt_clear_name() -> None:
    """S10: a player who becomes a suspect is dealt the clear-name objective."""
    ctx = started_run((PLAYER, "loc:mess"))
    ctx.state.world.actors[PLAYER].suspicion = "suspect"

    post_tick_step(ctx, TICK)

    assert "obj:clear_name" in {objective.objective_id for objective in ctx.state.world.objectives[PLAYER]}
    assert any(e.type == "director.deal_situational_objective" for e in ctx.events)


def test_new_orders_only_when_the_core_objective_fails_early() -> None:
    """S10: a failed core objective gets a replacement objective only if enough time is left before the deadline."""
    story = content().tuning.storyteller
    early = inputs(player_core_failed=True, player_templates=["clear_name_for_player"])
    late = early.model_copy(update={"t": early.deadline_t - story.live_goal_lead_min + 10})

    assert [directive.template_id for directive in live_goals(early, story)] == ["clear_name_for_player"]
    assert live_goals(late, story) == []


def test_cognition_jobs_are_ordered_by_priority_then_urgency() -> None:
    """S11: an urgent NPC gets its model call first, unless the Storyteller has given another NPC priority."""
    ctx = started_run((PLAYER, "loc:mess"))
    views = {actor: build_knowledge_view(ctx, actor, CognitionState(), ctx.state.world.t) for actor in (HALE, REYES)}
    ctx.runtime.cognition = {HALE: CognitionState(), REYES: CognitionState(urgent=True)}

    assert strategic_job_order(ctx, [HALE, REYES], views) == [REYES, HALE]

    ctx.state.world.director = ctx.state.world.director.model_copy(update={"priority": [HALE]})
    assert strategic_job_order(ctx, [HALE, REYES], views) == [HALE, REYES]
