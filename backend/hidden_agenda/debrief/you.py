"""Builds the debrief's "You" section: how the player influenced the simulation (docs/06 §B1 item 6).

It lists the player's lies that an NPC believed, promises the player broke, NPC lies the player
then acted on within `debrief.manipulation_window_min` minutes, and the strings on the player's
evidence board compared with the truth.
"""

from hidden_agenda.api.dto.debrief import DebriefBlock
from hidden_agenda.api.dto.player import BoardEdge
from hidden_agenda.api.project import prop_line
from hidden_agenda.core.models import Proposition
from hidden_agenda.epistemics.models import Assertion
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.scenario.draft import clock_text
from hidden_agenda.sim.models import Event

LINKED_SLOTS = {"culprit", "accomplice"}


def claim_of(ctx: RunContext, assertion: Assertion) -> Proposition | None:
    """Returns the proposition an assertion claimed, or None if its claim is not stored."""
    claim = ctx.state.minds.claims.get(assertion.claim_id)
    return claim.prop if claim is not None else None


def lies_believed(ctx: RunContext, names: dict[str, str]) -> list[str]:
    """Returns one line per lie the player told that at least one listener believed.

    A listener believes a lie when their confidence in it reached `debrief.believed_at`.
    """
    minds, threshold = ctx.state.minds, ctx.tuning.debrief.believed_at
    lines: list[str] = []
    for assertion in minds.assertions:
        prop = claim_of(ctx, assertion)
        if assertion.speaker != ctx.player_id or assertion.sincere or prop is None:
            continue
        believers = [
            names.get(listener, listener) for listener in assertion.listeners
            if (belief := minds.beliefs.get(listener, {}).get(assertion.claim_id)) is not None
            and belief.confidence >= threshold
        ]  # fmt: skip
        if believers:
            heard = ", ".join(believers)
            lines.append(f"{clock_text(assertion.t)} You told {heard} that {prop_line(prop, names)}. They believed it.")
    return lines


def broken_promises(ctx: RunContext, names: dict[str, str]) -> list[str]:
    """Returns one line per commitment the player owed and broke."""
    return [
        f"You broke a {commitment.kind} to {names.get(commitment.creditor, commitment.creditor)} "
        f"(due {clock_text(commitment.deadline_t)})."
        for commitment in sorted(ctx.state.world.commitments.values(), key=lambda commitment: commitment.id)
        if commitment.debtor == ctx.player_id and commitment.status == "broken"
    ]


def acted_on(ctx: RunContext, prop: Proposition, t: int) -> Event | None:
    """Finds the player's first action that mentions the claim's subject or object soon after it was told.

    Args:
        t: The game minute the claim was told; the action must fall within
            `debrief.manipulation_window_min` minutes after it.

        ctx: The active run or rule context.
        prop: The proposition to inspect.

    Returns:
        The action event, or None if the player did not act on the claim.
    """
    window = ctx.tuning.debrief.manipulation_window_min
    named = {prop.subject, prop.object} - {None}
    return next(
        (
            event for event in ctx.events
            if event.actor == ctx.player_id and event.type in ctx.content.actions and t <= event.t <= t + window
            and named & {*event.targets, event.location}
        ),
        None,
    )  # fmt: skip


def manipulations(ctx: RunContext, names: dict[str, str]) -> list[str]:
    """Returns one line per lie an NPC told the player that the player then acted on."""
    lines: list[str] = []
    for assertion in ctx.state.minds.assertions:
        prop = claim_of(ctx, assertion)
        if (
            assertion.sincere
            or assertion.speaker == ctx.player_id
            or ctx.player_id not in assertion.listeners
            or prop is None
        ):
            continue
        event = acted_on(ctx, prop, assertion.t)
        if event is not None:
            speaker = names.get(assertion.speaker, assertion.speaker)
            action = event.type.replace("_", " ")
            lines.append(
                f"{speaker} told you at {clock_text(assertion.t)} that {prop_line(prop, names)}. "
                f"It was a lie, and at {clock_text(event.t)} you acted on it ({action})."
            )
    return lines


def linked_in_truth(ctx: RunContext, a: str, b: str) -> bool:
    """Checks whether the truth links two evidence-board entities.

    They are linked when they are the culprit and the accomplice, or when one holds a secret about
    the other.
    """
    roles = ctx.truth.roles if ctx.truth is not None else {}
    conspirators = {actor for slot, actor in roles.items() if slot in LINKED_SLOTS}
    if {a, b} <= conspirators and a != b:
        return True
    return any({s.holder, s.about} == {a, b} for s in ctx.state.world.secrets.values())


def theory_lines(ctx: RunContext, board: list[BoardEdge], names: dict[str, str]) -> list[str]:
    """Returns one line per string on the player's evidence board, saying whether the truth links its two ends."""
    return [
        f"{names.get(edge.a, edge.a)} — {names.get(edge.b, edge.b)}: "
        f"{'linked in truth' if linked_in_truth(ctx, edge.a, edge.b) else 'no link in truth'}."
        for edge in board
    ]


def you_blocks(ctx: RunContext, notes: str, board: list[BoardEdge], names: dict[str, str]) -> list[DebriefBlock]:
    """Renders the You section: one block per non-empty influence list, then the theory block with the notes."""
    parts = [
        ("Lies you told that were believed", lies_believed(ctx, names)),
        ("Promises you broke", broken_promises(ctx, names)),
        ("How you were played", manipulations(ctx, names)),
    ]
    blocks = [
        DebriefBlock(title=title, prose=" ".join(lines), portrait_ids=[], timeline=[], outcome_marks=[])
        for title, lines in parts
        if lines
    ]
    theory = theory_lines(ctx, board, names)
    noted = f"Your notes: {notes}" if notes else "You left no notes."
    blocks.append(
        DebriefBlock(
            title="Your theory vs the truth",
            prose=" ".join([*theory, noted]),
            portrait_ids=[],
            timeline=[],
            outcome_marks=[],
        )
    )
    return blocks
