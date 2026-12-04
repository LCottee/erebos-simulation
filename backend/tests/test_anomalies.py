"""Tests the anomaly modules and the signs of each that the player can notice (docs/05 §6, docs/10 §5).

Each run draws one uncanny element: an anomalous sample that affects people carrying it, a possibly
synthetic crew member, or a radio signal from outside. Each module's signs must appear only in runs that
drew it.
"""

from hidden_agenda.api.dto.player import PlayerNotes, SignalFragment
from hidden_agenda.api.project import player_view
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.knowledge import build_knowledge_view
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal, step_tick
from hidden_agenda.scenario.anomalies import ANOMALIES, GLITCH_EVENT, SIGNS_EVENT, Signal
from hidden_agenda.scenario.generator import generate
from tests.builders import content, proposal

ALL = sorted(ANOMALIES)


def module_run(module_id: str, seed: int = 1) -> RunContext:
    """Starts a run whose generated scenario drew the given anomaly module, set up the way `start_run` does."""
    bundle = content()
    scenario = generate(bundle, seed, module_id=module_id)
    ctx = new_run(bundle, scenario.world, seed, incident=scenario.incident)
    ctx.state.minds = scenario.minds
    ctx.runtime.counters = dict(scenario.counters)
    ctx.truth = scenario.truth
    return ctx


def other_run(module_id: str) -> RunContext:
    """Starts a run that drew the first module other than `module_id`."""
    return module_run(next(other for other in ALL if other != module_id))


def signal_log(ctx: RunContext) -> list[SignalFragment]:
    """Returns the radio signal fragments shown in the player's view."""
    return player_view(ctx, "run:test", 0, PlayerNotes(text="", board=[])).signal_log


def ticks_until(ctx: RunContext, t: int) -> None:
    """Runs ticks until game time reaches `t` (minutes since 00:00 day 1)."""
    while ctx.state.world.t < t:
        step_tick(ctx)


def test_each_module_draws_its_truth() -> None:
    """Asking for a module gives a run whose hidden truth names that module."""
    for module_id in ALL:
        assert module_run(module_id).truth.anomaly.id == module_id  # type: ignore[union-attr]


def test_the_sample_exposes_whoever_carries_it_loose() -> None:
    """Carrying the sample out of its case raises the carrier's exposure and volatility and logs visible signs."""
    ctx = module_run("sample")
    world = ctx.state.world
    carrier = next(
        actor_id
        for actor_id in sorted(world.actors)
        if world.actors[actor_id].exposure_level == 0
        and world.actors[actor_id].controller != "human"
    )
    world.items["item:sample_erb7"].holder = carrier
    before = world.actors[carrier].traits

    step_tick(ctx)
    actor = ctx.state.world.actors[carrier]
    signs = [event for event in ctx.events if event.type == SIGNS_EVENT]

    assert actor.exposure_level == 1
    assert actor.traits.volatility > before.volatility or before.volatility == 1.0
    assert [sign.actor for sign in signs] == [carrier]


def test_exposure_in_the_samples_room_reaches_impairment() -> None:
    """Enough time in the loose sample's room raises exposure to the impairment level, impaired until the deadline."""
    ctx = module_run("sample")
    world = ctx.state.world
    exposed = ctx.truth.anomaly.details["exposed"]  # type: ignore[union-attr]
    world.items["item:sample_erb7"].holder = world.actors[exposed].location
    anomaly = ctx.tuning.anomaly
    world.actors[exposed].exposure_level = anomaly.impaired_at_level - 1
    world.actors[exposed].exposure_minutes = anomaly.exposure_room_min - ctx.tuning.rules.tick_min

    step_tick(ctx)
    actor = ctx.state.world.actors[exposed]

    assert actor.exposure_level == anomaly.impaired_at_level
    assert actor.impaired_until_t == ctx.state.world.deadline_t


def test_a_cased_sample_exposes_nobody() -> None:
    """While the sample stays in its case, nobody's exposure changes."""
    ctx = module_run("sample")
    levels = {actor.id: actor.exposure_level for actor in ctx.state.world.actors.values()}

    for _ in range(4):
        step_tick(ctx)

    assert {actor.id: actor.exposure_level for actor in ctx.state.world.actors.values()} == levels


def test_the_sample_tells_nothing_in_another_module() -> None:
    """In a run without the sample module, carrying the sample produces no signs."""
    ctx = other_run("sample")
    world = ctx.state.world
    carrier = next(
        actor_id
        for actor_id in sorted(world.actors)
        if world.actors[actor_id].controller != "human"
    )
    world.items["item:sample_erb7"].holder = carrier

    step_tick(ctx)

    assert not [event for event in ctx.events if event.type == SIGNS_EVENT]


def brownout(ctx: RunContext, synthetic: str) -> None:
    """Puts the synthetic in a room with a recording camera and starts a brownout now."""
    world = ctx.state.world
    camera = next(
        camera
        for camera in sorted(world.cameras.values(), key=lambda camera: camera.id)
        if camera.id not in world.flags.brownout_cameras
    )
    world.actors[synthetic].location = camera.location
    restore = world.t + ctx.tuning.rules.brownout_min
    world.flags = world.flags.model_copy(update={"power": "brownout", "power_restore_t": restore})


def synthetic_run() -> RunContext:
    """Starts the first run, by seed, whose synthetic module has a synthetic crew member."""
    return next(
        ctx for seed in range(1, 40)
        if (ctx := module_run("synthetic", seed)).truth is not None and ctx.truth.anomaly.details.get("exists") == "true"
    )  # fmt: skip


def test_a_brownout_glitches_the_synthetics_camera_once() -> None:
    """During a brownout the camera watching the synthetic glitches exactly once."""
    ctx = synthetic_run()
    synthetic = ctx.truth.anomaly.details["actor"]  # type: ignore[union-attr]
    brownout(ctx, synthetic)

    for _ in range(3):
        step_tick(ctx)
    glitches = [event for event in ctx.events if event.type == GLITCH_EVENT]

    assert [glitch.actor for glitch in glitches] == [synthetic]


def test_a_medical_scan_reads_the_synthetic_as_anomalous() -> None:
    """Brandt's finished medical scan of the synthetic shows an anomalous reading."""
    ctx = synthetic_run()
    synthetic = ctx.truth.anomaly.details["actor"]  # type: ignore[union-attr]
    world = ctx.state.world
    world.actors["char:brandt"].location = world.actors[synthetic].location = "loc:medbay"

    [started] = run_proposal(ctx, proposal("char:brandt", "medical_scan", target=synthetic))
    ticks_until(ctx, started.t + ctx.content.actions["medical_scan"].cost_min)  # type: ignore[operator]
    readings = [
        ctx.state.minds.facts[entry.fact_id].prop.object
        for entry in ctx.state.minds.knowledge["char:brandt"]
        if ctx.state.minds.facts[entry.fact_id].prop.predicate == "scan_shows"
    ]

    assert "anomalous" in readings


def test_no_glitch_without_the_synthetic_module() -> None:
    """In a run without the synthetic module, a brownout glitches no camera."""
    ctx = other_run("synthetic")
    npc = next(
        actor_id
        for actor_id in sorted(ctx.state.world.actors)
        if ctx.state.world.actors[actor_id].controller != "human"
    )
    brownout(ctx, npc)

    for _ in range(3):
        step_tick(ctx)

    assert not [event for event in ctx.events if event.type == GLITCH_EVENT]


def test_the_player_hears_the_signal_on_schedule() -> None:
    """By 10:30 the player's signal log holds the first two transmissions, in the lines for the drawn origin."""
    ctx = module_run("signal")
    schedule = ctx.content.anomalies["signal"].signal
    assert schedule is not None
    origin = ctx.truth.anomaly.details["origin"]  # type: ignore[union-attr]

    ticks_until(ctx, 10 * 60 + 30)
    log = signal_log(ctx)

    assert [fragment.text for fragment in log] == [
        transmission.lines[origin] for transmission in schedule.transmissions[:2]
    ]
    assert all(fragment.frequency_label == schedule.frequency_label for fragment in log)


def test_no_signal_in_another_module() -> None:
    """In a run without the signal module, the player's signal log stays empty."""
    ctx = other_run("signal")

    ticks_until(ctx, 10 * 60 + 30)

    assert signal_log(ctx) == []


def test_every_transmission_has_a_line_for_every_origin() -> None:
    """Each scheduled transmission has a line written for every possible signal origin."""
    schedule = content().anomalies["signal"].signal

    assert schedule is not None
    assert all(
        set(transmission.lines) == set(Signal.origins) for transmission in schedule.transmissions
    )


def test_an_exposed_actor_feels_the_pull_of_the_sample() -> None:
    """An exposed actor's view adds a scoring bonus for options naming the sample and an intrusive thought;
    an unexposed actor gets no intrusion.
    """
    ctx = module_run("sample")
    exposed = ctx.truth.anomaly.details["exposed"]  # type: ignore[union-attr]
    calm = next(
        actor_id
        for actor_id in sorted(ctx.state.world.actors)
        if ctx.state.world.actors[actor_id].exposure_level == 0
    )

    view = build_knowledge_view(ctx, exposed, CognitionState(), 0)
    [pull] = [term for term in view.terms if term.applies_to == "names_entity"]

    assert pull.bonus == ctx.tuning.anomaly.sample_pull
    assert "item:sample_erb7" in pull.entities
    assert view.intrusions == [ctx.content.anomalies["sample"].intrusion]
    assert build_knowledge_view(ctx, calm, CognitionState(), 0).intrusions == []
