"""Evaluates the structured conditions used by objectives, commitments and action preconditions.

A condition is a tree written in YAML: `all`, `any`, `not` and `count` nodes combine predicate tests
such as `at`, `holds` or `believes` (docs/04 §15). This module is the only evaluator. It reads from a
condition source, which is either the true state of the run (`sim.truth_source.TruthSource`) or one
actor's own picture of the world (`KnownSource` below), so the same objective can be checked as it
really is or as a character believes it is (docs/09 §2).
"""

import operator
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from hidden_agenda.core.models import (
    ActorStatus,
    AllNode,
    AnyNode,
    BeliefSummary,
    ConditionNode,
    ConditionSource,
    CountNode,
    FlagValue,
    KnownWorld,
    MeetingAct,
    NotNode,
    PredicateNode,
    Proposition,
    PropositionPattern,
    StationFlagName,
    SuspicionLevel,
    ToldSummary,
)
from hidden_agenda.epistemics.claims import pattern_matches

DEFAULT_MIN_CONFIDENCE = 0.5


class EvalContext(BaseModel):
    """Everything a condition is evaluated against.

    `owner` is the actor whose objective or commitment this is (the `self` token). `bindings` gives
    values for `$name` tokens. `after_t`, when set, makes `told`, `voted` and `nominated` count only
    acts at or after that game minute.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    owner: str
    bindings: dict[str, str] = {}
    player_id: str
    source: ConditionSource
    after_t: int | None = None


PredicateFn = Callable[[PredicateNode, EvalContext], bool]
PREDICATES: dict[str, PredicateFn] = {}


RESERVED_TOKENS: dict[str, Callable[[EvalContext], str | None]] = {
    "self": lambda ctx: ctx.owner,
    "player": lambda ctx: ctx.player_id,
    "commander": lambda ctx: ctx.source.commander(),
    "player_location": lambda ctx: ctx.source.location_of(ctx.player_id),
}
COMPARISONS: dict[str, Callable[[float, float], bool]] = {
    "==": operator.eq,
    "!=": operator.ne,
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
}


def register_predicate(name: str) -> Callable[[PredicateFn], PredicateFn]:
    """Returns a decorator that registers a predicate function under the name content files use."""

    def decorate(predicate_fn: PredicateFn) -> PredicateFn:
        PREDICATES[name] = predicate_fn
        return predicate_fn

    return decorate


def evaluate(node: ConditionNode, ctx: EvalContext) -> bool:
    """Returns whether a condition tree holds.

    Args:
        node: The root of the condition tree.
        ctx: The evaluation context: owner, token bindings and the condition source to read.
    """
    match node:
        case AllNode():
            return all(evaluate(child, ctx) for child in node.all)
        case AnyNode():
            return any(evaluate(child, ctx) for child in node.any)
        case NotNode():
            return not evaluate(node.not_, ctx)
        case CountNode():
            return sum(evaluate(child, ctx) for child in node.count) >= node.at_least
        case PredicateNode():
            return PREDICATES[node.pred](node, ctx)


def condition_leaves(
    node: ConditionNode, negated: bool = False
) -> list[tuple[PredicateNode, bool]]:
    """Lists every predicate test in a tree, each with whether it sits under an odd number of `not`s."""
    match node:
        case PredicateNode():
            return [(node, negated)]
        case NotNode():
            return condition_leaves(node.not_, not negated)
        case AllNode():
            children = node.all
        case AnyNode():
            children = node.any
        case CountNode():
            children = node.count
    return [leaf for child in children for leaf in condition_leaves(child, negated)]


def unmet_predicates(node: ConditionNode, ctx: EvalContext) -> list[str]:
    """Returns the sorted names of predicates in the tree that currently work against it.

    A predicate counts when it is false, or when it is true but sits under a `not`.
    """
    return sorted(
        {leaf.pred for leaf, negated in condition_leaves(node) if evaluate(leaf, ctx) == negated}
    )


def resolve(token: str | None, ctx: EvalContext) -> str | None:
    """Turns a token from a condition into an entity id.

    The reserved tokens `self`, `player`, `commander` and `player_location` are looked up, `$name`
    is read from the bindings, and anything else (a literal id such as `char:okafor`) is returned
    as is. Returns None for a missing token or an unbound `$name`.
    """
    if token is None:
        return None
    if token in RESERVED_TOKENS:
        return RESERVED_TOKENS[token](ctx)
    return ctx.bindings.get(token[1:]) if token.startswith("$") else token


def resolve_pattern(pattern: PropositionPattern, ctx: EvalContext) -> PropositionPattern:
    """Returns a copy of the pattern with its subject and object tokens resolved to ids."""
    return pattern.model_copy(
        update={"subject": resolve(pattern.subject, ctx), "object": resolve(pattern.object, ctx)}
    )


@register_predicate("at")
def predicate_at(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor is at the location."""
    actor = resolve(node.actor, ctx)
    return actor is not None and ctx.source.location_of(actor) == resolve(node.location, ctx)


@register_predicate("holds")
def predicate_holds(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor holds the item."""
    item = resolve(node.item, ctx)
    return item is not None and ctx.source.holder_of(item) == resolve(node.actor, ctx)


@register_predicate("status")
def predicate_status(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor's status (free, detained, dead...) is one of those listed in `in`."""
    actor = resolve(node.actor, ctx)
    status = ctx.source.status_of(actor) if actor else None
    return status is not None and status in (node.in_ or [])


@register_predicate("alive")
def predicate_alive(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor is known and not dead."""
    actor = resolve(node.actor, ctx)
    return actor is not None and ctx.source.status_of(actor) not in {"dead", None}


@register_predicate("departed_with")
def predicate_departed_with(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor left on the aircraft holding the item (with `negated`, without it)."""
    actor, item = resolve(node.actor, ctx), resolve(node.item, ctx)
    if actor is None or item is None or ctx.source.status_of(actor) != "departed":
        return False
    return (ctx.source.holder_of(item) == actor) != node.negated


@register_predicate("commander_is")
def predicate_commander_is(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor is the station commander."""
    return ctx.source.commander() == resolve(node.actor, ctx)


@register_predicate("on_manifest")
def predicate_on_manifest(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor has a seat on the relief aircraft's manifest."""
    actor = resolve(node.actor, ctx)
    return actor is not None and ctx.source.on_manifest(actor)


@register_predicate("suspicion")
def predicate_suspicion(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor's public suspicion level (clear, suspect, guilty) is one listed in `in`."""
    actor = resolve(node.actor, ctx)
    level = ctx.source.suspicion_of(actor) if actor else None
    return level is not None and level in (node.in_ or [])


@register_predicate("flag")
def predicate_flag(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether a station flag (lockdown, power, radio...) equals `value`."""
    return node.flag is not None and ctx.source.flag_value(node.flag) == node.value


@register_predicate("door_locked")
def predicate_door_locked(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the door is locked. An unknown lock state counts as unlocked."""
    door = resolve(node.door, ctx)
    return door is not None and ctx.source.door_is_locked(door) is True


@register_predicate("destroyed")
def predicate_destroyed(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the item is destroyed. An unknown item state counts as not destroyed."""
    item = resolve(node.item, ctx)
    return item is not None and ctx.source.is_destroyed(item) is True


@register_predicate("secret_exposed")
def predicate_secret_exposed(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the secret has been made public."""
    secret = resolve(node.secret, ctx)
    return secret is not None and ctx.source.secret_is_exposed(secret)


@register_predicate("believes")
def predicate_believes(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor believes something matching `prop`.

    The belief's confidence must be at least the pattern's `min_confidence`, or 0.5 if it sets none.
    """
    actor = resolve(node.actor, ctx)
    if actor is None or node.prop is None:
        return False
    pattern = resolve_pattern(node.prop, ctx)
    threshold = (
        pattern.min_confidence if pattern.min_confidence is not None else DEFAULT_MIN_CONFIDENCE
    )
    return any(
        belief.confidence >= threshold and pattern_matches(pattern, belief.prop)
        for belief in ctx.source.beliefs_of(actor)
    )


@register_predicate("knows")
def predicate_knows(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor knows, as fact rather than belief, something matching `prop`."""
    actor = resolve(node.actor, ctx)
    if actor is None or node.prop is None:
        return False
    pattern = resolve_pattern(node.prop, ctx)
    return any(pattern_matches(pattern, prop) for prop in ctx.source.known_props(actor))


@register_predicate("told")
def predicate_told(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor told `target` (or anyone, if omitted) something matching `prop`."""
    actor = resolve(node.actor, ctx)
    if actor is None or node.prop is None:
        return False
    pattern = resolve_pattern(node.prop, ctx)
    listener = resolve(node.target, ctx)
    return any(
        (listener is None or entry.listener == listener)
        and (ctx.after_t is None or entry.t >= ctx.after_t)
        and pattern_matches(pattern, entry.prop)
        for entry in ctx.source.told_by(actor)
    )


@register_predicate("time")
def predicate_time(node: PredicateNode, ctx: EvalContext) -> bool:
    """Compares the current game minute with `value` using `op`.

    The value `deadline` stands for the current deadline (the relief aircraft's landing time).
    """
    target = ctx.source.deadline() if node.value == "deadline" else node.value
    if not isinstance(target, int | float) or node.op is None:
        return False
    return COMPARISONS[node.op](ctx.source.now(), target)


@register_predicate("commitment_status")
def predicate_commitment_status(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether a commitment's status (open, kept, broken, void) is one listed in `in`."""
    commitment = resolve(node.commitment, ctx)
    status = ctx.source.commitment_status(commitment) if commitment else None
    return status is not None and status in (node.in_ or [])


@register_predicate("event_count")
def predicate_event_count(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether at least `at_least` (default 1) events of `type` have happened."""
    if node.type is None:
        return False
    return ctx.source.count_events(node.type) >= (node.at_least or 1)


@register_predicate("backed_successor_is")
def predicate_backed_successor_is(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor is the crew's backed choice to take over command."""
    actor = resolve(node.actor, ctx)
    return actor is not None and ctx.source.backed_successor() == actor


@register_predicate("has_access")
def predicate_has_access(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor holds the access tag named in `value`."""
    actor = resolve(node.actor, ctx)
    access = ctx.source.access_of(actor) if actor else None
    return access is not None and str(node.value) in access


@register_predicate("voted")
def predicate_voted(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor voted `vote_yes` on a nomination of `target` on `charge` (since `after_t`)."""
    return meeting_act_matches(node, ctx, "voted")


@register_predicate("nominated")
def predicate_nominated(node: PredicateNode, ctx: EvalContext) -> bool:
    """Checks whether the actor nominated `target` on `charge` at a meeting (since `after_t`)."""
    return meeting_act_matches(node, ctx, "nominated")


def meeting_act_matches(node: PredicateNode, ctx: EvalContext, act_kind: str) -> bool:
    """Checks whether the actor made a meeting nomination or vote matching the node.

    Fields left unset on the node (target, charge, vote) match anything.

    Args:
        node: The `voted` or `nominated` predicate.
        ctx: The evaluation context.
        act_kind: `voted` or `nominated`.
    """
    actor, nominee = resolve(node.actor, ctx), resolve(node.target, ctx)
    return any(
        meeting_act.act == act_kind
        and meeting_act.actor == actor
        and (nominee is None or meeting_act.nominee == nominee)
        and (node.charge is None or meeting_act.charge == node.charge)
        and (node.vote_yes is None or meeting_act.vote_yes == node.vote_yes)
        and (ctx.after_t is None or meeting_act.t >= ctx.after_t)
        for meeting_act in ctx.source.meeting_acts()
    )


class KnownSource(BaseModel):
    """A condition source that answers from one actor's `KnownWorld` instead of the truth.

    `KnownWorld` is the actor's last perception of the world, which can be out of date or wrong.
    Evaluating an objective through it tells the actor whether it thinks the objective is met.
    Other actors' beliefs, knowledge and told history are invisible, and so are commitment status,
    event counts and meeting acts.
    """

    known: KnownWorld

    def now(self) -> int:
        """Returns the current game minute."""
        return self.known.t

    def deadline(self) -> int:
        """Returns the deadline as the actor knows it."""
        return self.known.deadline_t

    def location_of(self, actor_id: str) -> str | None:
        """Returns the actor's own location, or where it last saw someone else."""
        if actor_id == self.known.actor:
            return self.known.me.location
        return self.known.actor_locations.get(actor_id)

    def holder_of(self, item_id: str) -> str | None:
        """Returns who or what the actor last saw holding the item."""
        return self.known.item_holders.get(item_id)

    def status_of(self, actor_id: str) -> ActorStatus | None:
        """Returns the actor's own status, or the last status it saw for someone else."""
        if actor_id == self.known.actor:
            return self.known.me.status
        return self.known.actor_statuses.get(actor_id)

    def is_destroyed(self, item_id: str) -> bool | None:
        """Returns True if the actor saw the item destroyed, otherwise None (unknown)."""
        return item_id in self.known.destroyed_items or None

    def commander(self) -> str | None:
        """Returns the commander according to the public board."""
        return self.known.board.command.commander

    def flag_value(self, flag: StationFlagName) -> FlagValue:
        """Returns a station flag's value as the actor knows it."""
        return self.known.flags.get(flag)

    def door_is_locked(self, door_id: str) -> bool | None:
        """Returns the door's lock state as the actor last saw it, or None if never seen."""
        return self.known.door_locked.get(door_id)

    def secret_is_exposed(self, secret_id: str) -> bool:
        """Returns whether the secret is listed as exposed on the public board."""
        return secret_id in self.known.board.exposed_secrets

    def suspicion_of(self, actor_id: str) -> SuspicionLevel | None:
        """Returns the actor's suspicion level on the public board."""
        return self.known.board.suspicion.get(actor_id)

    def on_manifest(self, actor_id: str) -> bool:
        """Returns whether the public aircraft manifest lists the actor."""
        return actor_id in self.known.board.manifest

    def beliefs_of(self, actor_id: str) -> list[BeliefSummary]:
        """Returns the viewing actor's own beliefs, or an empty list for anyone else."""
        return self.known.beliefs if actor_id == self.known.actor else []

    def known_props(self, actor_id: str) -> list[Proposition]:
        """Returns the facts the viewing actor knows, or an empty list for anyone else."""
        return self.known.known_props if actor_id == self.known.actor else []

    def told_by(self, actor_id: str) -> list[ToldSummary]:
        """Returns what the viewing actor has told others, or an empty list for anyone else."""
        return self.known.told if actor_id == self.known.actor else []

    def commitment_status(self, commitment_id: str) -> str | None:
        """Returns None: commitment status is not part of `KnownWorld`."""
        del commitment_id
        return None

    def count_events(self, event_type: str) -> int:
        """Returns 0: event counts are not part of `KnownWorld`."""
        del event_type
        return 0

    def backed_successor(self) -> str | None:
        """Returns the backed successor to command according to the public board."""
        return self.known.board.command.backed_successor

    def access_of(self, actor_id: str) -> set[str] | None:
        """Returns the viewing actor's own access tags, or None for anyone else."""
        return set(self.known.me.access) if actor_id == self.known.actor else None

    def meeting_acts(self) -> list[MeetingAct]:
        """Returns an empty list: meeting nominations and votes are not part of `KnownWorld`."""
        return []
