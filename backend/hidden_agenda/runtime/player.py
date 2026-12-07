"""Lists the actions the player can take right now and the player's current mode (docs/08 §2, §6).

Options are built from what the player knows, never from the truth. Each option gets a stable
affordance id the client sends back to choose it. When an action definition has too many possible
parameter values to list, or is instant with parameters, it is offered as one "open" option whose
parameters the player fills in when submitting.
"""

import hashlib
import json
from collections import Counter, defaultdict

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import ActionDef
from hidden_agenda.core.models import ActionOption, ActionParams, KnownWorld, Proposal
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.derived import meeting_present
from hidden_agenda.sim.rules.checks import run_check
from hidden_agenda.sim.rules.common import action_cost
from hidden_agenda.sim.rules.legal import (
    UNBOUND_KINDS,
    bind,
    binds_params,
    bound_value,
    legal_actions,
    param_values,
    who_allowed,
)

CONVERSATION_DEFS = {"say", "clarify", "end_conversation", "present_evidence", "give", "blackmail"}
MEETING_DEFS = {
    "address_room", "address_person", "pass_turn", "move", "nominate", "no_confidence", "vote",
    "present_evidence", "expose", "confess", "veto", "adjourn",
}  # fmt: skip
AFFORDANCE_HEX = 16
REACT = "react"
REACT_CHOICES = ["flee", "resist", "call_for_help", "plead"]
OPEN_BLANK = "…"


class OpenParam(BaseModel):
    """A parameter the player picks when submitting an open option, with the values their knowledge allows."""

    name: str
    kind: str
    values: list[str]


class PlayerOption(BaseModel):
    """One action the player can take now, with its time cost in game minutes and its stable affordance id.

    An open option leaves `open_params` for the player to fill in. It stands for an action
    definition with more legal parameter combinations than the option cap, or for an instant action
    that takes parameters.
    """

    affordance_id: str
    option: ActionOption
    cost_min: int
    band: str
    text_max: int | None
    open_params: list[OpenParam] = []


def affordance_id(option: ActionOption) -> str:
    """Returns the stable id for one action option.

    Returns a stable id for an option: "aff:" plus the first 16 hex characters of the SHA-256 of its
    action definition id and canonical parameters.
    """
    params = option.params.model_dump(mode="json", exclude_defaults=True)
    canonical = json.dumps({"def": option.def_id, "params": params}, sort_keys=True, separators=(",", ":"))
    return "aff:" + hashlib.sha256(canonical.encode()).hexdigest()[:AFFORDANCE_HEX]


def instant_options(ctx: RunContext) -> list[ActionOption]:
    """Returns the instant actions without parameters whose preconditions pass for the player.

    These are listed here because `legal_actions` skips the instant band.
    """
    rules = ctx.rules()
    player = ctx.player_id
    options: list[ActionOption] = []
    for def_id in sorted(ctx.content.actions):
        definition = ctx.content.actions[def_id]
        if definition.band != "instant" or definition.params or not who_allowed(rules, definition, player):
            continue
        proposal = Proposal(
            actor=player,
            def_id=def_id,
            params=ActionParams(),
            intent_id=None,
            rationale=None,
            causes=[],
            source="player",
        )
        if all(run_check(rules, proposal, precondition, None) for precondition in definition.preconditions):
            options.append(
                ActionOption(
                    option_id=f"{def_id}:1",
                    def_id=def_id,
                    params=ActionParams(),
                    label=definition.label,
                    success=1.0,
                    risk=0.0,
                    advances=[],
                    entities=[],
                    targets_player=False,
                )
            )
    return options


def player_mode(ctx: RunContext) -> str:
    """Returns the player's current mode (docs/08 §2).

    One of `ended`, `reacting` (answering an attack), `in_meeting`, `in_conversation`, `resolving`
    (incapacitated or critical, so the player cannot act) or `free`.
    """
    world = ctx.state.world
    status = world.actors[ctx.player_id].status
    if ctx.runtime.ended or status in {"dead", "departed"}:
        return "ended"
    if world.paused_tick is not None:
        return "reacting" if world.pending_reactions else "in_meeting"
    meeting = world.meeting
    seated = meeting is not None and meeting.phase not in {"assembling", "ended"}
    if seated and ctx.player_id in meeting_present(world):
        return "in_meeting"
    if world.conversation is not None:
        return "in_conversation"
    return "resolving" if status in {"incapacitated", "critical"} else "free"


def player_options(ctx: RunContext) -> list[PlayerOption]:
    """Returns every option the player has now.

    In a conversation or a meeting only the actions allowed there are offered; while reacting to an
    attack only the reaction choices are; when the run has ended or the player cannot act, none are.
    """
    mode = player_mode(ctx)
    if mode in {"ended", "resolving"}:
        return []
    if mode == "reacting":
        return reaction_options(ctx)
    known = build_known_world(ctx.state, ctx.player_id, ctx.incident)
    bound = legal_actions(ctx.rules(), ctx.player_id, known)
    bindings_per_def = Counter(option.def_id for option in bound)
    too_many = {
        def_id for def_id, count in bindings_per_def.items() if count >= ctx.tuning.options.max_bindings_per_def
    }
    options = [option for option in bound if option.def_id not in too_many] + instant_options(ctx)
    instant = {
        definition.id
        for definition in ctx.content.actions.values()
        if definition.band == "instant" and bindable(definition)
    }
    open_options = [
        opened for def_id in sorted(too_many | instant) if (opened := open_option(ctx, def_id, known)) is not None
    ]
    allowed = {"in_conversation": CONVERSATION_DEFS, "in_meeting": MEETING_DEFS}.get(mode)
    if allowed is not None:
        options = [option for option in options if option.def_id in allowed]
        open_options = [option for option in open_options if option.option.def_id in allowed]
    result: list[PlayerOption] = []
    for option in options:
        definition = ctx.content.actions[option.def_id]
        proposal = Proposal(
            actor=ctx.player_id, def_id=option.def_id, params=option.params,
            intent_id=None, rationale=None, causes=[], source="player",
        )  # fmt: skip
        result.append(
            PlayerOption(
                affordance_id=affordance_id(option),
                option=option,
                cost_min=action_cost(definition, proposal, ctx.state.world, ctx.tuning),
                band=definition.band,
                text_max=definition.text_param.max_length if definition.text_param else None,
            )
        )
    return result + open_options


def reaction_options(ctx: RunContext) -> list[PlayerOption]:
    """Returns one `react` option per choice the player has against the pending attack (docs/08 §6).

    `flee` leaves the destination room open; `plead` takes the plea as free text. A restrained
    player can only call for help or plead, and `flee` needs at least one reachable room.
    """
    reaction = ctx.state.world.pending_reactions[0]
    definition = ctx.content.actions[REACT]
    restrained = ctx.state.world.actors[ctx.player_id].status == "restrained"
    choices = [choice for choice in REACT_CHOICES if not (restrained and choice in {"flee", "resist"})]
    if not reaction.flee_destinations:
        choices = [choice for choice in choices if choice != "flee"]
    result: list[PlayerOption] = []
    for choice in choices:
        option = ActionOption(
            option_id=f"{REACT}:{choice}", def_id=REACT, params=ActionParams(choice=choice),
            label=definition.label.format(choice=choice), success=1.0, risk=0.0,
            advances=[], entities=[reaction.attacker], targets_player=False,
        )  # fmt: skip
        flee = [OpenParam(name="location", kind="location", values=reaction.flee_destinations)]
        result.append(
            PlayerOption(
                affordance_id=affordance_id(option),
                option=option,
                cost_min=0,
                band=definition.band,
                text_max=definition.text_param.max_length if definition.text_param and choice == "plead" else None,
                open_params=flee if choice == "flee" else [],
            )
        )
    return result


def bindable(definition: ActionDef) -> bool:
    """Returns whether the action definition has a parameter the player must pick from a list (not free text)."""
    return any(param.kind not in UNBOUND_KINDS for param in definition.params)


def open_option(ctx: RunContext, def_id: str, known: KnownWorld) -> PlayerOption | None:
    """Builds the open option for an action definition.

    Returns None if the player may not use the action or one of its parameters has no value to
    pick. The action's preconditions are only checked once the player submits their picks.
    """
    rules = ctx.rules()
    definition = ctx.content.actions[def_id]
    if not who_allowed(rules, definition, ctx.player_id):
        return None
    params = [
        OpenParam(
            name=param.name,
            kind=param.kind,
            values=param_values(rules, ctx.player_id, param, known),
        )
        for param in definition.params
        if param.kind not in UNBOUND_KINDS
    ]
    if any(not param.values for param in params):
        return None
    option = ActionOption(
        option_id=f"{def_id}:open",
        def_id=def_id,
        params=ActionParams(),
        label=definition.label.format_map(defaultdict(lambda: OPEN_BLANK)),
        success=1.0,
        risk=definition.utility.risk,
        advances=definition.utility.advances,
        entities=[],
        targets_player=False,
    )
    proposal = Proposal(
        actor=ctx.player_id, def_id=def_id, params=ActionParams(),
        intent_id=None, rationale=None, causes=[], source="player",
    )  # fmt: skip
    unbound_checks = [check for check in definition.preconditions if not binds_params(check)]
    if not all(run_check(rules, proposal, check, known) for check in unbound_checks):
        return None
    return PlayerOption(
        affordance_id=affordance_id(option),
        option=option,
        cost_min=action_cost(definition, proposal, ctx.state.world, ctx.tuning),
        band=definition.band,
        text_max=definition.text_param.max_length if definition.text_param else None,
        open_params=params,
    )


def bind_open(ctx: RunContext, option: PlayerOption, picks: ActionParams) -> ActionParams | None:
    """Fills an open option's parameters with the player's picks.

    Returns None if any pick is not one of the offered values. A time window parameter is picked by
    its `t_from`; the matching named time slot supplies the rest of the window.
    """
    rules = ctx.rules()
    definition = ctx.content.actions[option.option.def_id]
    params = option.option.params
    by_name = {param.name: param for param in definition.params}
    for open_param in option.open_params:
        param = by_name[open_param.name]
        if param.kind == "window":
            slot = next(
                (candidate for candidate in ctx.content.time_slots if candidate.t_from == picks.t_from),
                None,
            )
            if slot is None or slot.name not in open_param.values:
                return None
            params = bind(params, param, slot.name, rules)
            continue
        value = bound_value(picks, param, rules)
        if value is None or value not in open_param.values:
            return None
        params = bind(params, param, value, rules)
    return params
