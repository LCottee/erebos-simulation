"""Tests the scenario validator's checks on a generated scenario (docs/05 §7).

The validator rejects a scenario whose camera evidence is overwritten too soon, that the player cannot
win a conviction in, or that is too dull (too few conflicting objectives, a seat for everyone on the
relief aircraft, or no hidden attachment between characters).
"""

from hidden_agenda.scenario.generator import generate
from hidden_agenda.scenario.models import GeneratedScenario
from hidden_agenda.scenario.validator import (
    path_can_convict,
    review_window,
    tape_survives,
    validate,
)
from hidden_agenda.sim.models import ErasedWindow
from tests.builders import content


def scenario() -> GeneratedScenario:
    """Generates the scenario for seed 3 from the real content."""
    return generate(content(), 3)


def test_a_generated_scenario_passes_every_check() -> None:
    """The seed-3 scenario has no validation problems."""
    bundle = content()

    assert validate(scenario(), bundle).problems == []


def test_footage_on_an_earlier_reel_can_be_reviewed_for_less_time() -> None:
    """Footage is reviewable from 06:00 until its tape reel is overwritten, so an earlier reel leaves less time."""
    rules = content().tuning.rules

    assert review_window(130, rules) == 240 + rules.recording_retention_min - rules.start_t
    assert review_window(10, rules) < review_window(130, rules)


def test_erased_tape_drops_the_recording_node() -> None:
    """A recording counts as evidence until the tape around its moment is erased."""
    bundle, case = content(), scenario()
    node = next(evidence for evidence in case.truth.evidence if evidence.kind == "recording")
    entry = next(
        recording for recording in case.world.recordings if recording.event_id == node.artifact
    )
    wiped = case.world.model_copy(deep=True)
    wiped.erased.append(
        ErasedWindow(
            camera=entry.camera,
            t_from=entry.t - 5,
            t_to=entry.t + 5,
            by="char:player",
            logged=False,
        )
    )

    assert tape_survives(node, case.world, bundle)
    assert not tape_survives(node, wiped, bundle)


def test_the_no_cooperation_path_convicts_but_an_empty_case_does_not() -> None:
    """The evidence path that needs no NPC's help wins a guilty vote; presenting no evidence does not."""
    bundle, case = content(), scenario()

    assert path_can_convict(case, bundle, case.truth.paths[0])
    assert not path_can_convict(case, bundle, [])


def test_too_few_conflicts_is_a_problem() -> None:
    """A scenario with no objectives is reported as having too few objective conflicts."""
    case = scenario()
    calm = case.world.model_copy(update={"objectives": {}})

    problems = validate(case.model_copy(update={"world": calm}), content()).problems

    assert any("objective conflicts" in problem for problem in problems)


def test_a_seat_for_everyone_is_a_problem() -> None:
    """A scenario where every actor is on the aircraft manifest is reported, since nobody must compete for a seat."""
    case = scenario()
    roomy = case.world.model_copy(update={"manifest": sorted(case.world.actors)})

    assert (
        "everyone has a seat"
        in validate(case.model_copy(update={"world": roomy}), content()).problems
    )


def test_no_hidden_attachment_is_a_problem() -> None:
    """A scenario with every relationship label cleared is reported as having no hidden attachment."""
    case = scenario()
    minds = case.minds.model_copy(deep=True)
    for relationships in minds.relationships.values():
        for relationship in relationships.values():
            relationship.labels = set()

    assert (
        "no hidden attachment"
        in validate(case.model_copy(update={"minds": minds}), content()).problems
    )
