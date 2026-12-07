"""Tests the post-game debrief's "You" section and the false-belief votes it highlights (docs/06 §B1, §B2).

The "You" section lists the player's believed lies, broken promises, the NPC lies the player acted on,
and how the player's evidence-board links compare with the truth.
"""

from hidden_agenda.api.dto.player import BoardEdge
from hidden_agenda.core.models import Charge, Commitment, Proposition
from hidden_agenda.debrief.report import build_sections, display_names, outcome_block
from hidden_agenda.debrief.threads import false_belief_votes
from hidden_agenda.debrief.you import broken_promises, lies_believed, manipulations, theory_lines
from hidden_agenda.epistemics.models import Assertion, Belief, Claim
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.start import start_run
from hidden_agenda.sim.models import Event, Meeting, MeetingChanged, Nomination
from tests.builders import content

PLAYER = "char:player"


def started_run() -> RunContext:
    """Starts a fresh seed-3 run."""
    return start_run(content(), 3, "Ash")


def test_outcome_lists_only_actors_who_departed() -> None:
    """The boarding headline excludes crew who remained at the station."""
    ctx = started_run()
    world = ctx.state.world
    departed = next(actor.id for actor in world.actors.values() if actor.id != ctx.player_id)
    stayed = next(actor.id for actor in world.actors.values() if actor.id not in {departed, ctx.player_id})
    world.manifest = [departed, stayed]
    world.actors[departed].status = "departed"

    block = outcome_block(ctx, display_names(ctx))

    assert world.actors[departed].name in block.prose
    assert world.actors[stayed].name not in block.prose


def tell(ctx: RunContext, speaker: str, listener: str, prop: Proposition, sincere: bool) -> str:
    """Records that the speaker told the listener a claim at game time `t`, sincerely or not; returns the claim id."""
    minds = ctx.state.minds
    claim_id = f"claim:t{len(minds.claims)}"
    minds.claims[claim_id] = Claim(id=claim_id, prop=prop, origin=speaker)
    minds.assertions.append(
        Assertion(
            id=f"asr:{claim_id}",
            speaker=speaker,
            listeners=[listener],
            claim_id=claim_id,
            t=400,
            sincere=sincere,
        )
    )
    return claim_id


def believe(ctx: RunContext, actor: str, claim_id: str, confidence: float) -> None:
    """Sets the actor's belief in a claim to the given confidence (0 to 1)."""
    belief = Belief(claim_id=claim_id, confidence=confidence, sources=[], t_updated=400)
    ctx.state.minds.beliefs.setdefault(actor, {})[claim_id] = belief


def test_a_believed_player_lie_is_listed_and_a_doubted_one_is_not() -> None:
    """A player lie Hale believes at 0.8 is listed; one Brandt believes at only 0.2 is not."""
    ctx = started_run()
    believed = tell(
        ctx,
        PLAYER,
        "char:hale",
        Proposition(subject="char:vahl", predicate="was_at", object="loc:lab_b"),
        sincere=False,
    )
    doubted = tell(
        ctx,
        PLAYER,
        "char:brandt",
        Proposition(subject="char:reyes", predicate="was_at", object="loc:garage"),
        sincere=False,
    )
    believe(ctx, "char:hale", believed, 0.8)
    believe(ctx, "char:brandt", doubted, 0.2)

    lines = lies_believed(ctx, display_names(ctx))

    assert len(lines) == 1
    assert "June Hale" in lines[0] and "Ingrid Vahl" in lines[0]


def test_a_broken_promise_of_the_player_is_listed() -> None:
    """Only the player's broken promise is listed, not a kept one or someone else's broken one."""
    ctx = started_run()
    for debtor, status in ((PLAYER, "broken"), (PLAYER, "kept"), ("char:hale", "broken")):
        commitment_id = f"com:{debtor}_{status}"
        ctx.state.world.commitments[commitment_id] = Commitment(
            id=commitment_id, debtor=debtor, creditor="char:vahl", kind="promise", mode="achieve", terms=[],
            after_t=360, deadline_t=600, status=status,
        )  # fmt: skip

    lines = broken_promises(ctx, display_names(ctx))

    assert lines == ["You broke a promise to Ingrid Vahl (due 10:00)."]


def test_an_npc_lie_the_player_acted_on_is_manipulation() -> None:
    """Of two NPC lies about where someone was, only the one the player soon went to check is listed."""
    ctx = started_run()
    tell(
        ctx,
        "char:vahl",
        PLAYER,
        Proposition(subject="char:reyes", predicate="was_at", object="loc:plant"),
        sincere=False,
    )
    tell(
        ctx,
        "char:hale",
        PLAYER,
        Proposition(subject="char:okafor", predicate="was_at", object="loc:garage"),
        sincere=False,
    )
    ctx.events.append(
        Event(
            id="evt:900001",
            t=430,
            type="move",
            actor=PLAYER,
            targets=["loc:plant"],
            location="loc:plant",
        )
    )
    ctx.events.append(
        Event(
            id="evt:900002",
            t=520,
            type="move",
            actor=PLAYER,
            targets=["loc:garage"],
            location="loc:garage",
        )
    )

    lines = manipulations(ctx, display_names(ctx))

    assert len(lines) == 1
    assert lines[0].startswith("Ingrid Vahl told you at 06:40")


def test_board_strings_are_checked_against_the_truth() -> None:
    """A board link between unrelated actors reads "no link in truth".

    A link backed by a secret reads "linked in truth".
    """
    ctx = started_run()
    assert ctx.truth is not None
    world, roles = ctx.state.world, ctx.truth.roles
    for secret in world.secrets.values():
        secret.about = None
    culprit = roles["culprit"]
    stranger = next(actor for actor in sorted(world.actors) if actor not in {culprit, roles.get("accomplice")})
    secret = next(
        candidate for _, candidate in sorted(world.secrets.items()) if candidate.holder not in {culprit, stranger}
    )
    secret.about = stranger

    lines = theory_lines(
        ctx,
        [BoardEdge(a=culprit, b=stranger), BoardEdge(a=secret.holder, b=stranger)],
        display_names(ctx),
    )

    assert lines[0].endswith("no link in truth.")
    assert lines[1].endswith("linked in truth.") and "no link" not in lines[1]


def vote_events(nominee: str, charge: Charge, belief: float, yes: bool) -> list[Event]:
    """Builds a nomination by Hale and one vote by Brandt whose culprit belief contributed `belief` to the vote."""
    nomination = Nomination(nominator="char:hale", nominee=nominee, charge=charge)
    meeting = Meeting(
        id="mtg:1",
        kind="called",
        caller="char:hale",
        location="loc:mess",
        opens_t=500,
        phase="nomination",
        current=nomination,
    )
    nominate = Event(
        id="evt:800001",
        t=500,
        type="nominate",
        actor="char:hale",
        targets=[nominee],
        changes=[MeetingChanged(meeting=meeting)],
    )
    vote = Event(
        id="evt:800002",
        t=505,
        type="vote",
        actor="char:brandt",
        targets=[nominee],
        outcome="success" if yes else "failure",
        utility_breakdown={"belief": belief, "dislike": 0.1, "debt": 0.0, "objective": 0.0},
    )
    return [nominate, vote]


def test_a_yes_vote_driven_by_a_false_culprit_belief_counts() -> None:
    """With Vahl the real culprit, only a yes vote resting mainly on a false belief (Hale guilty, Vahl clear) counts."""
    assert false_belief_votes(vote_events("char:hale", "guilty", 0.6, yes=True), "char:vahl") == {"evt:800002"}
    assert false_belief_votes(vote_events("char:vahl", "guilty", 0.6, yes=True), "char:vahl") == set()
    assert false_belief_votes(vote_events("char:vahl", "clear", 0.6, yes=True), "char:vahl") == {"evt:800002"}
    assert false_belief_votes(vote_events("char:hale", "guilty", 0.05, yes=True), "char:vahl") == set()
    assert false_belief_votes(vote_events("char:hale", "guilty", 0.6, yes=False), "char:vahl") == set()


def test_the_you_section_ends_with_the_theory_block() -> None:
    """The "You" section ends with the theory-versus-truth block, which quotes the player's notes."""
    ctx = started_run()

    blocks = build_sections(ctx, "Hale did it.", [])["you"].blocks

    assert blocks[-1].title == "Your theory vs the truth"
    assert blocks[-1].prose.endswith("Your notes: Hale did it.")
