"""Creates a new `RunContext` from a starting world: empty minds, seeded dice and fresh bookkeeping."""

from hidden_agenda.content_schemas.errors import ContentError
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import PublicIncident
from hidden_agenda.epistemics.models import Minds
from hidden_agenda.runtime.content_check import registry_problems
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.models import RuntimeState, ScriptStep
from hidden_agenda.sim.models import RunState, World
from hidden_agenda.sim.rolls import make_rolls
from hidden_agenda.telemetry.tracer import NullTracer, Tracer


def new_run(
    content: ContentBundle,
    world: World,
    seed: int,
    scripts: list[ScriptStep] | None = None,
    incident: PublicIncident | None = None,
    run_id: str = "",
    tracer: Tracer | None = None,
) -> RunContext:
    """Returns a live run over a starting world. The player is the one actor controlled by a human.

    Args:
        content: The loaded content.
        world: The starting world (from `scenario.static.build_world` or a test builder).
        seed: The run seed; every dice roll derives from it.
        scripts: Pre-written proposals for scripted (non-LLM) test actors.
        incident: What the morning briefing says about the incident, if anything.
        run_id: Stable run identity for tracing and session attribution.
        tracer: Optional tracer used by runtime services.

    Returns:
        The run context, with no events yet.

    Raises:
        ContentError: If content names a check, effect, executor, filter or predicate with no code.
    """
    problems = registry_problems(content)
    if problems:
        raise ContentError("; ".join(problems))
    tuning = content.tuning
    player = next(
        actor.id for actor in sorted(world.actors.values(), key=lambda actor: actor.id) if actor.controller == "human"
    )
    rolls = make_rolls(seed, list(world.actors), tuning.rolls.min_p, tuning.rolls.max_p)
    return RunContext(
        seed=seed,
        content=content,
        tuning=tuning,
        state=RunState(world=world, minds=Minds()),
        rolls=rolls,
        runtime=RuntimeState(rng_states=rolls.states()),
        player_id=player,
        incident=incident,
        scripts=scripts or [],
        run_id=run_id,
        tracer=tracer or NullTracer(),
    )
