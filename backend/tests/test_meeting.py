"""Tests the station meeting: calling it, crew assembling, turns on the floor, and nominations (docs/04 §7.2).

A meeting moves through phases: assembling (crew walk to the mess), the floor (each attendee in turn may
nominate someone as guilty, suspect or clear), then voting on the nomination.
"""

import asyncio

from hidden_agenda.runtime.player import player_mode, player_options

from hidden_agenda.core.models import Proposition
from hidden_agenda.epistemics.models import Belief, Claim
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import advance, run_proposal
from hidden_agenda.sim.rules.validate import validate
from tests.builders import INCIDENT, WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"
QUINLAN = "char:quinlan"
CREW = ["char:vahl", "char:okafor", QUINLAN, "char:brandt", REYES, HALE]


def run_with(places: dict[str, str]) -> RunContext:
    """Starts a run at 10:00 with the crew model-driven and actors placed by id."""
    builder = WorldBuilder.start()
    for actor, place in places.items():
        builder = builder.at(actor, place)
    world = builder.build()
    for actor_id in CREW:
        world.actors[actor_id].controller = "llm"
    ctx = new_run(content(), world, 1, incident=INCIDENT)
    ctx.state.world.t = 600
    return ctx


def all_in_mess() -> RunContext:
    """Starts a run at 10:00 with the player and the whole crew in the mess."""
    return run_with({actor: "loc:mess" for actor in [PLAYER, *CREW]})


def believe_culprit(ctx: RunContext, voter: str, nominee: str, confidence: float) -> None:
    """Gives the voter a belief, at the given confidence, that the nominee is the incident's culprit."""
    claim_id = f"claim:culprit_{nominee.split(':')[1]}"
    prop = Proposition(subject=nominee, predicate="is_culprit_of", object=INCIDENT.id)
    ctx.state.minds.claims[claim_id] = Claim(id=claim_id, prop=prop, origin="inference")
    belief = Belief(
        claim_id=claim_id, confidence=confidence, sources=[], t_updated=ctx.state.world.t
    )
    ctx.state.minds.beliefs.setdefault(voter, {})[claim_id] = belief


def step(ctx: RunContext, def_id: str = "", **params: object) -> None:
    """Advances five minutes, with the player taking the given action first (no action if `def_id` is empty)."""
    command = (
        proposal(PLAYER, def_id, **params).model_copy(update={"source": "player"})
        if def_id
        else None
    )
    asyncio.run(advance(ctx, 5, command))


def open_floor(ctx: RunContext) -> None:
    """Has the player call a meeting and wait until it has finished assembling."""
    step(ctx, "call_meeting")
    for _ in range(10):
        meeting = ctx.state.world.meeting
        if meeting is not None and meeting.phase != "assembling":
            return
        step(ctx, "wait", minutes=5)


def test_call_meeting_opens_an_assembling_meeting_in_the_mess() -> None:
    """Calling a meeting starts one assembling in the mess, opening after the assembly time."""
    ctx = run_with({PLAYER: "loc:control"})

    run_proposal(ctx, proposal(PLAYER, "call_meeting"))

    meeting = ctx.state.world.meeting
    assert meeting is not None
    assert (meeting.phase, meeting.location) == ("assembling", "loc:mess")
    assert meeting.opens_t == 600 + content().tuning.meeting.assembly_min


def test_a_meeting_cannot_be_called_during_the_cooldown() -> None:
    """Calling another meeting right after one is rejected."""
    ctx = run_with({PLAYER: "loc:control"})
    run_proposal(ctx, proposal(PLAYER, "call_meeting"))
    ctx.state.world.meeting = None

    result = validate(ctx.rules(), proposal(PLAYER, "call_meeting"))

    assert not result.ok


def test_npcs_walk_to_the_meeting_while_it_assembles() -> None:
    """Crew in other rooms walk to the mess before the meeting opens."""
    ctx = run_with({PLAYER: "loc:mess", HALE: "loc:quarters", REYES: "loc:lab_b"})

    open_floor(ctx)

    world = ctx.state.world
    assert world.actors[HALE].location == "loc:mess"
    assert world.actors[REYES].location == "loc:mess"


def test_a_locked_out_crew_member_joins_by_intercom() -> None:
    """Hale, locked in the quarters, attends the meeting over the intercom."""
    ctx = run_with({PLAYER: "loc:mess", HALE: "loc:quarters"})
    door = ctx.state.world.doors["door:quarters"]
    door.locked, door.required_access = True, "director"

    open_floor(ctx)

    meeting = ctx.state.world.meeting
    assert meeting is not None
    assert HALE in meeting.intercom


def test_the_floor_waits_for_the_players_nomination_turn() -> None:
    """On the player's floor turn the game pauses for a nomination and offers only meeting actions."""
    ctx = all_in_mess()

    open_floor(ctx)

    paused = ctx.state.world.paused_tick
    assert paused is not None and paused.awaiting == "nominate"
    assert player_mode(ctx) == "in_meeting"
    offered = {choice.option.def_id for choice in player_options(ctx)}
    assert "pass_turn" in offered and "inspect" not in offered


def test_floor_turns_follow_initiative_and_an_npc_nominates_from_belief() -> None:
    """After the player passes, Reyes, who strongly believes Hale did it, is the one who nominates Hale."""
    ctx = all_in_mess()
    believe_culprit(ctx, REYES, HALE, 0.95)
    open_floor(ctx)

    step(ctx, "pass_turn")

    nominations = [event for event in ctx.events if event.type == "nominate"]
    assert [(nomination.actor, nomination.targets) for nomination in nominations] == [
        (REYES, [HALE])
    ]


def test_a_player_nomination_moves_the_meeting_to_the_vote() -> None:
    """Nominating Hale moves the meeting to voting, waits for the player's vote, and lets Hale address the room."""
    ctx = all_in_mess()
    open_floor(ctx)

    step(ctx, "nominate", target=HALE, charge="suspect")

    meeting = ctx.state.world.meeting
    paused = ctx.state.world.paused_tick
    assert meeting is not None and meeting.phase == "voting"
    assert meeting.current is not None and meeting.current.nominee == HALE
    assert paused is not None and paused.awaiting == "vote"
    assert any(e.type == "address_room" and e.actor == HALE for e in ctx.events)


def test_presenting_evidence_does_not_use_up_the_vote_turn() -> None:
    """Showing evidence during the vote attaches it to the nomination and the game still waits for the vote."""
    ctx = all_in_mess()
    ctx.state.world.items["item:glove_hale"].holder = PLAYER
    open_floor(ctx)
    step(ctx, "nominate", target=HALE, charge="guilty")

    step(ctx, "present_evidence", record="item:glove_hale")

    meeting = ctx.state.world.meeting
    paused = ctx.state.world.paused_tick
    assert meeting is not None and meeting.current is not None
    assert meeting.current.evidence_event_ids
    assert paused is not None and paused.awaiting == "vote"


def test_nobody_may_nominate_themselves_except_for_clear() -> None:
    """The player nominating themselves as a suspect is rejected."""
    ctx = all_in_mess()
    open_floor(ctx)

    self_accuse = validate(
        ctx.rules(), proposal(PLAYER, "nominate", target=PLAYER, charge="suspect")
    )

    assert not self_accuse.ok
