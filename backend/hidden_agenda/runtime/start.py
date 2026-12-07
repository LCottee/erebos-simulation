"""Starts a played run: generates the scenario from the seed, names the player and builds the `RunContext`."""

from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.scenario.generator import generate
from hidden_agenda.telemetry.tracer import Tracer


def start_run(
    content: ContentBundle,
    seed: int,
    player_name: str,
    run_id: str = "",
    tracer: Tracer | None = None,
) -> RunContext:
    """Generates the scenario for a seed and returns the live run, before its first tick.

    The generated minds, id counters and hidden truth replace the empty ones `new_run` creates.

    Args:
        content: The loaded content.
        seed: The run seed.
        player_name: The name the player typed in (decision D-16).
        run_id: Stable run identity for tracing and session attribution.
        tracer: Optional tracer used by runtime and gateway calls.
    """
    scenario = generate(content, seed)
    world = scenario.world
    player = next(actor for actor in world.actors.values() if actor.controller == "human")
    player.name = player_name
    ctx = new_run(content, world, seed, incident=scenario.incident, run_id=run_id, tracer=tracer)
    ctx.state.minds = scenario.minds
    ctx.runtime.counters = dict(scenario.counters)
    ctx.truth = scenario.truth
    return ctx
