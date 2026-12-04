"""Tests meeting votes: the vote formula, quorum, the passing threshold, ties and the commander's veto (docs/04 §7.2).

An NPC's vote normally comes from a fixed formula over its beliefs and relationships, not a model call.
"""

from hidden_agenda.runtime.context import RunContext
from hidden_agenda.sim.meeting import verdict, vote_of
from hidden_agenda.sim.models import Meeting, Nomination
from hidden_agenda.sim.rules.validate import validate
from tests.builders import proposal
from tests.test_meeting import (
    CREW,
    HALE,
    PLAYER,
    QUINLAN,
    REYES,
    all_in_mess,
    believe_culprit,
    open_floor,
    step,
)

VAHL, OKAFOR, BRANDT = "char:vahl", "char:okafor", "char:brandt"


def floor_meeting(ctx: RunContext, passed: list[Nomination] | None = None) -> Meeting:
    """Puts a player-called meeting in the voting phase, with the given nominations already decided."""
    meeting = Meeting(
        id="meeting:1", kind="called", caller=PLAYER, location="loc:mess", opens_t=600,
        phase="voting", passed=passed or [],
    )  # fmt: skip
    ctx.state.world.meeting = meeting
    return meeting


def nomination(yes: list[str], charge: str = "guilty", nominee: str = HALE) -> Nomination:
    """Builds a player nomination with the given yes voters."""
    return Nomination.model_validate(
        {"nominator": PLAYER, "nominee": nominee, "charge": charge, "votes_yes": yes}
    )


def test_absent_crew_count_against_a_nomination() -> None:
    """Three yes votes with three crew absent do not pass, because absent crew count against it."""
    ctx = all_in_mess()
    for actor in (VAHL, OKAFOR, BRANDT):
        ctx.state.world.actors[actor].location = "loc:lab_b"
    meeting = floor_meeting(ctx)

    [heard] = verdict(ctx.rules(), meeting, nomination([PLAYER, QUINLAN, REYES]), present_count=4)

    assert not heard.passed


def test_no_nomination_passes_without_quorum() -> None:
    """With four crew detained, too few are present and a unanimous nomination still fails."""
    ctx = all_in_mess()
    for actor in (VAHL, OKAFOR, BRANDT, HALE):
        ctx.state.world.actors[actor].status = "detained"
    meeting = floor_meeting(ctx)

    [heard] = verdict(
        ctx.rules(), meeting, nomination([PLAYER, QUINLAN, REYES], nominee=REYES), present_count=3
    )

    assert not heard.passed


def test_a_later_smaller_majority_does_not_replace_the_leader() -> None:
    """A later nomination with fewer yes votes than the one already passed does not pass."""
    ctx = all_in_mess()
    first = nomination([PLAYER, QUINLAN, REYES, OKAFOR, BRANDT]).model_copy(update={"passed": True})
    meeting = floor_meeting(ctx, [first])

    heard = verdict(
        ctx.rules(),
        meeting,
        nomination([PLAYER, QUINLAN, OKAFOR, BRANDT], nominee=REYES),
        present_count=7,
    )

    assert [decided.passed for decided in heard] == [True, False]


def test_a_tie_with_the_leader_cancels_both() -> None:
    """A later nomination with as many yes votes as the passed one cancels both."""
    ctx = all_in_mess()
    first = nomination([PLAYER, QUINLAN, REYES, OKAFOR]).model_copy(update={"passed": True})
    meeting = floor_meeting(ctx, [first])

    heard = verdict(
        ctx.rules(),
        meeting,
        nomination([PLAYER, QUINLAN, OKAFOR, BRANDT], nominee=REYES),
        present_count=7,
    )

    assert [decided.passed for decided in heard] == [False, False]


def test_a_voter_with_no_belief_does_not_vote_to_clear() -> None:
    """A voter with no belief and no relationships votes no on clearing someone."""
    ctx = all_in_mess()
    ctx.state.minds.relationships = {}

    result = vote_of(ctx.rules(), VAHL, nomination([], charge="clear"))

    assert not result.yes
    assert result.terms["belief"] == 0.0


def test_a_believer_votes_guilty_and_says_why() -> None:
    """A voter who believes Hale is the culprit votes guilty, with belief as the reason."""
    ctx = all_in_mess()
    ctx.state.minds.relationships = {}
    believe_culprit(ctx, OKAFOR, HALE, 0.9)

    result = vote_of(ctx.rules(), OKAFOR, nomination([]))

    assert result.yes
    assert result.reason == "belief"


def test_the_nominee_votes_against_itself_only_on_accusations() -> None:
    """The nominee votes no when accused and yes when the nomination would clear them."""
    ctx = all_in_mess()

    accused = vote_of(ctx.rules(), HALE, nomination([]))
    cleared = vote_of(ctx.rules(), HALE, nomination([], charge="clear"))

    assert (accused.yes, cleared.yes) == (False, True)


def guilty_meeting() -> RunContext:
    """Builds a meeting in which the commanding player nominates Hale as guilty, four voters believe it, and the
    glove has been shown.
    """
    ctx = all_in_mess()
    ctx.state.minds.relationships = {}
    ctx.state.world.items["item:glove_hale"].holder = PLAYER
    for voter in (QUINLAN, REYES, OKAFOR, BRANDT):
        believe_culprit(ctx, voter, HALE, 0.7)
    ctx.state.world.command = ctx.state.world.command.model_copy(update={"commander": PLAYER})
    open_floor(ctx)
    step(ctx, "nominate", target=HALE, charge="guilty")
    step(ctx, "present_evidence", record="item:glove_hale")
    return ctx


def pass_until_ended(ctx: RunContext) -> None:
    """Has the player pass their turn until the meeting ends, at most ten times."""
    for _ in range(10):
        meeting = ctx.state.world.meeting
        if meeting is None or meeting.phase == "ended":
            return
        step(ctx, "pass_turn")


def test_a_scripted_guilty_verdict_strikes_the_seat() -> None:
    """A guilty verdict marks Hale guilty and removes Hale from the aircraft manifest, with every NPC vote explained."""
    ctx = guilty_meeting()

    step(ctx, "vote", vote_yes=True)
    pass_until_ended(ctx)

    world = ctx.state.world
    assert world.meeting is not None and world.meeting.phase == "ended"
    assert world.actors[HALE].suspicion == "guilty"
    assert HALE not in world.manifest
    votes = [event for event in ctx.events if event.type == "vote" and event.actor in CREW]
    assert {vote.actor for vote in votes if vote.outcome == "success"} >= {
        QUINLAN,
        REYES,
        OKAFOR,
        BRANDT,
    }
    assert all(vote.utility_breakdown for vote in votes if vote.actor != HALE)


def test_the_veto_cancels_a_passed_nomination_once_per_run() -> None:
    """The commander's veto cancels the passed guilty nomination, and cannot be used a second time."""
    ctx = guilty_meeting()
    meeting = ctx.state.world.meeting
    assert meeting is not None
    ctx.state.world.meeting = meeting.model_copy(update={"closes_by_t": 10_000})
    step(ctx, "vote", vote_yes=True)
    meeting = ctx.state.world.meeting
    assert meeting is not None and meeting.passed[0].passed and meeting.phase != "ended"

    step(ctx, "veto")
    pass_until_ended(ctx)

    world = ctx.state.world
    assert world.command.veto_used
    assert world.actors[HALE].suspicion == "clear"
    assert not validate(ctx.rules(), proposal(PLAYER, "veto")).ok
