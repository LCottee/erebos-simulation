"""Runs the Storyteller's steps inside each tick (docs/02 §6 steps 2, 4 and 8; docs/06 §A5).

The Storyteller is the pacing director: it fires scenario event cards, briefly holds dramatic NPC
actions until the player can witness them, and nudges NPCs toward the player. Every decision it
makes is written as an event (`deck_card`, `director.<kind>`), so a replay rebuilds `World.deck`
and `World.director` exactly.
"""

from hidden_agenda.core.models import (
    ActiveTerm,
    DeckState,
    DirectorState,
    HeldAction,
    ObjectiveState,
    Proposal,
)
from hidden_agenda.director.metrics import compute_metrics
from hidden_agenda.director.models import Directive, PendingInfo
from hidden_agenda.director.policy import HOUR_MIN, post_tick, pre_resolution
from hidden_agenda.runtime.committing import commit_perceived, system_event
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import build_director_inputs, card_binding
from hidden_agenda.sim.deck import card_event, staged_events
from hidden_agenda.sim.models import DeckChanged, DirectorChanged, ObjectiveAdded, StateChange

DIRECTOR_PREFIX = "director."
CARD_FAILED = "deck_card_failed"
TENSION_TYPE = "director.tension"
RESERVED = {"self", "player"}
CHOSEN = "strategic"


def fire_queued(ctx: RunContext, tick_id: str) -> None:
    """Tick step 2: fires the event cards the Storyteller queued last tick.

    A card whose `requires` condition no longer binds to anything does not fire and is marked as
    lapsed; if the card was critical, the log says so (docs/06 §A3).
    """
    world = ctx.state.world
    for card_id in list(world.deck.queued):
        deck = world.deck
        card = ctx.content.deck[card_id]
        still_queued = [queued_id for queued_id in deck.queued if queued_id != card_id]
        binding = card_binding(ctx, card)
        if binding is None:
            lapsed = deck.model_copy(
                update={"queued": still_queued, "lapsed": [*deck.lapsed, card_id]}
            )
            reason = f"{card_id}: requires failed" + (" (critical)" if card.critical else "")
            system_event(ctx, CARD_FAILED, [DeckChanged(deck=lapsed)], [tick_id], reason)
            continue
        fired = deck.model_copy(update={"queued": still_queued, "fired": [*deck.fired, card_id]})
        event = card_event(ctx.rules(), card, binding, [tick_id])
        [card_fired] = commit_perceived(
            ctx, [event.model_copy(update={"changes": [*event.changes, DeckChanged(deck=fired)]})]
        )
        commit_perceived(ctx, staged_events(ctx.rules(), card, binding, card_fired.id))


def hold_step(ctx: RunContext, proposals: list[Proposal], tick_id: str) -> list[Proposal]:
    """Tick step 4 (Storyteller power S1, spotlight scheduling): decides which NPC actions wait for the player.

    Actions held on earlier ticks are proposed again, then dramatic actions the player has no camera,
    audio or presence on may be held for up to a couple of ticks so the player can witness them.

    Returns:
        The proposals that resolve this tick.
    """
    world = ctx.state.world
    state = world.director
    holds_used = {held.proposal.actor: held.holds_used for held in state.held}
    candidates = [
        *(p for p in proposals if p.actor not in holds_used),
        *(held.proposal for held in state.held),
    ]
    pending = [
        PendingInfo(
            proposal=p, location=world.actors[p.actor].location,
            dramatic=ctx.content.actions[p.def_id].dramatic and p.source == CHOSEN,
            holds_used=holds_used.get(p.actor, 0),
        )
        for p in candidates
        if p.actor != ctx.player_id
    ]  # fmt: skip
    if not any(p.dramatic for p in pending):
        if state.held:
            system_event(
                ctx,
                DIRECTOR_PREFIX + "release",
                [DirectorChanged(director=state.model_copy(update={"held": []}))],
                [tick_id],
            )
        return candidates
    directives = pre_resolution(
        build_director_inputs(ctx, pending), ctx.tuning.storyteller, ctx.rolls.streams["director"]
    )
    holding = {d.actor for d in directives if d.actor is not None}
    held = [
        HeldAction(proposal=p, holds_used=holds_used.get(p.actor, 0) + 1)
        for p in candidates
        if p.actor in holding
    ]
    started = [world.t] * sum(
        1 for p in candidates if p.actor in holding and p.actor not in holds_used
    )
    starts = [start_t for start_t in state.hold_starts if world.t - start_t < HOUR_MIN] + started
    if held or state.held:
        director = state.model_copy(update={"held": held, "hold_starts": starts})
        text = ", ".join(sorted(holding)) or "released"
        system_event(
            ctx,
            DIRECTOR_PREFIX + "hold_action",
            [DirectorChanged(director=director)],
            [tick_id],
            text,
        )
    return [p for p in candidates if p.actor not in holding]


def directive_change(
    ctx: RunContext, directive: Directive, deck: DeckState, state: DirectorState
) -> StateChange:
    """Returns the one state change a post-tick Storyteller directive writes.

    Card directives update the deck, `utility_terms` and `prioritise` update the director state, and
    a situational-objective directive gives the actor a new objective from its template.
    """
    t = ctx.state.world.t
    card = directive.card_id or ""
    actor = directive.actor or ""
    match directive.kind:
        case "fire_card":
            return DeckChanged(deck=deck.model_copy(update={"queued": [*deck.queued, card]}))
        case "lapse_card":
            return DeckChanged(deck=deck.model_copy(update={"lapsed": [*deck.lapsed, card]}))
        case "deal_opportunity":
            return DeckChanged(
                deck=deck.model_copy(
                    update={"queued": [*deck.queued, card], "dealt": [*deck.dealt, card]}
                )
            )
        case "utility_terms":
            added = [
                ActiveTerm(actor=actor, term=term, until_t=directive.until_t or t)
                for term in directive.terms
            ]
            return DirectorChanged(
                director=state.model_copy(update={"terms": [*state.terms, *added]})
            )
        case "prioritise":
            return DirectorChanged(
                director=state.model_copy(update={"priority": [*state.priority, actor]})
            )
    templates = [*ctx.content.player_templates, *ctx.content.npc_templates]
    template = next(candidate for candidate in templates if candidate.id == directive.template_id)
    bindings = {
        slot: actor if value in RESERVED else value for slot, value in template.bindings.items()
    }
    priority = ctx.tuning.utility.priority["situational"]
    return ObjectiveAdded(
        actor=actor,
        state=ObjectiveState(
            objective_id=template.objective_id, bindings=bindings, priority=priority
        ),
    )


def post_tick_step(ctx: RunContext, tick_id: str) -> None:
    """Tick step 8: computes pacing metrics, then commits each post-tick directive as one `director.<kind>` event.

    Also tracks how long tension has been high and drops prioritised NPCs that have since had a
    strategic decision.
    """
    world = ctx.state.world
    story = ctx.tuning.storyteller
    inputs = build_director_inputs(ctx)
    metrics = compute_metrics(inputs, story)
    ctx.runtime.spotlight_debt = metrics.spotlight_debt
    state = world.director
    high = metrics.tension > story.high_tension
    since = (state.high_tension_since_t or world.t) if high else None
    recent = world.t - ctx.tuning.rules.tick_min
    priority = [
        a
        for a in state.priority
        if (
            ctx.runtime.cognition.get(a) is None
            or (ctx.runtime.cognition[a].last_strategic_t or -1) < recent
        )
    ]
    if since != state.high_tension_since_t or priority != state.priority:
        update = {"high_tension_since_t": since, "priority": priority}
        system_event(
            ctx,
            TENSION_TYPE,
            [DirectorChanged(director=state.model_copy(update=update))],
            [tick_id],
        )
        inputs = inputs.model_copy(update={"state": world.director})
    for directive in post_tick(
        metrics, inputs, ctx.tuning, ctx.content.deck, ctx.rolls.streams["director"]
    ):
        changes = [directive_change(ctx, directive, world.deck, world.director)]
        if directive.kind == "deal_opportunity":
            changes.append(
                DirectorChanged(director=world.director.model_copy(update={"last_deal_t": world.t}))
            )
        text = " ".join(
            part
            for part in [
                directive.card_id,
                directive.actor,
                directive.template_id,
                directive.reason,
            ]
            if part
        )
        system_event(ctx, DIRECTOR_PREFIX + directive.kind, changes, [tick_id], text)
