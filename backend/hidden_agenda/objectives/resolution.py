"""Decides when characters' objectives succeed or fail (docs/04 §15).

Every character, including the player, is dealt objectives at the start of a run. Each objective has
a success condition and an optional failure condition (`fail_if`), both condition trees evaluated
against the true state of the run.
"""

from hidden_agenda.content_schemas.models import ObjectiveDef
from hidden_agenda.core.ids import ObjectiveId
from hidden_agenda.epistemics.conditions import EvalContext, evaluate
from hidden_agenda.objectives.models import ObjectiveOutcome
from hidden_agenda.sim.truth_source import TruthSource


def resolve_objectives(
    source: TruthSource, defs: dict[ObjectiveId, ObjectiveDef], player_id: str, at_end: bool
) -> list[ObjectiveOutcome]:
    """Checks every open objective against the true state of the run.

    `fail_if` is checked every tick and fails the objective as soon as it holds. A decisive objective
    succeeds the first tick its condition holds and ends the run. Every other objective is judged
    only at run end, when it either succeeds or fails.

    Args:
        source: The true state of the run to evaluate conditions against.
        defs: Objective definitions from content, by objective id.
        player_id: The player's actor id, for the `player` token in conditions.
        at_end: True on the final evaluation when the run ends.

    Returns:
        The objectives that resolved.
    """
    outcomes: list[ObjectiveOutcome] = []
    world = source.state.world
    for actor_id in sorted(world.objectives):
        for objective_state in world.objectives[actor_id]:
            if objective_state.status != "open":
                continue
            definition = defs[objective_state.objective_id]
            ctx = EvalContext(
                owner=actor_id,
                bindings=objective_state.bindings,
                player_id=player_id,
                source=source,
            )
            if definition.fail_if is not None and evaluate(definition.fail_if, ctx):
                status, ends_run = "failed", False
            elif (definition.decisive or at_end) and evaluate(definition.condition, ctx):
                status, ends_run = "succeeded", definition.decisive
            elif at_end:
                status, ends_run = "failed", False
            else:
                continue
            outcomes.append(
                ObjectiveOutcome(
                    actor=actor_id,
                    objective_id=objective_state.objective_id,
                    status=status,
                    ends_run=ends_run,
                )
            )
    return outcomes
