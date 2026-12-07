"""Tests the scenario generator and validator (docs/05 §3, §7).

The generator plans each run's hidden truth: who did the incident (the culprit), where the missing item is
hidden, and which evidence points at them. The validator checks the result is solvable: there must be two
evidence paths against the culprit that share no evidence.
"""

import pytest

from hidden_agenda.runtime.start import start_run
from hidden_agenda.scenario.generator import draft_scenario, generate
from hidden_agenda.scenario.models import EvidenceInstance
from hidden_agenda.scenario.validator import find_two_evidence_paths, reachable_rooms, validate
from tests.builders import content


def test_fifty_seeds_validate_with_two_paths() -> None:
    """For 50 seeds the generated scenario has exactly two evidence paths with no evidence in common."""
    bundle = content()

    for seed in range(50):
        scenario = generate(bundle, seed)

        assert len(scenario.truth.paths) == 2, seed
        assert not set(scenario.truth.paths[0]) & set(scenario.truth.paths[1])


def test_player_can_reach_the_cold_store() -> None:
    """The player can walk from their starting room to the cold store with their access."""
    world = generate(content(), 0).world
    player = next(actor for actor in world.actors.values() if actor.controller == "human")

    assert "loc:cold_store" in reachable_rooms(world, player.location, set(player.access))


def test_same_seed_same_truth() -> None:
    """Generating twice with the same seed gives the same truth and world."""
    bundle = content()

    first, second = generate(bundle, 7), generate(bundle, 7)

    assert first.truth == second.truth
    assert first.world == second.world


@pytest.mark.parametrize(
    ("incident_id", "module_id", "objective_id"),
    [
        ("incident:compulsion", "sample", "obj:get_on_aircraft"),
        ("incident:directive", "synthetic", "obj:deliver_sample_to_hq"),
        ("incident:mercy", "sample", "obj:ensure_sample_destroyed"),
        ("incident:sale", "sample", "obj:escape_with_sample"),
        ("incident:self", "synthetic", "obj:ensure_sample_destroyed"),
        ("incident:pair", "sample", "obj:escape_with_sample"),
    ],
)
def test_culprit_objectives_follow_the_incident(
    incident_id: str,
    module_id: str,
    objective_id: str,
) -> None:
    """Every incident gives its culprit the objective matching that motive."""
    scenario = generate(content(), 3, incident_id, module_id)
    culprit = scenario.truth.roles["culprit"]

    assert [state.objective_id for state in scenario.world.objectives[culprit]] == [objective_id]
    assert scenario.world.secrets["secret:stole_sample"].holder == culprit


def test_player_is_never_in_a_slot() -> None:
    """The player is never given a hidden role such as culprit or witness."""
    bundle = content()

    for seed in range(20):
        truth = generate(bundle, seed).truth

        assert "char:player" not in truth.roles.values()


def test_culprit_holds_the_sample_in_the_hiding_place() -> None:
    """The stolen sample is held by the hiding place the truth names."""
    bundle = content()
    scenario = generate(bundle, 3)
    sample = next(item for item in scenario.world.items.values() if item.kind == "sample")

    assert sample.holder == scenario.truth.hiding_place


def test_culprit_knows_what_it_took() -> None:
    """The culprit starts the day knowing it took the item."""
    scenario = generate(content(), 4)
    culprit = scenario.truth.roles["culprit"]
    known = [scenario.minds.facts[entry.fact_id].prop for entry in scenario.minds.knowledge[culprit]]

    assert any(prop.predicate == "took" and prop.subject == culprit for prop in known)


def test_validator_rejects_a_draft_without_its_evidence() -> None:
    """A draft with its evidence removed is reported as lacking two disjoint evidence paths."""
    bundle = content()
    draft = draft_scenario(bundle, 1, 0)
    stripped = draft.model_copy(update={"truth": draft.truth.model_copy(update={"evidence": []})})

    report = validate(stripped, bundle)

    assert "fewer than two disjoint evidence paths against the culprit" in report.problems


def test_two_paths_finds_a_split_a_greedy_search_misses() -> None:
    """The path search finds the split a+b / c+d, which taking the strongest node first would miss."""
    nodes = [
        EvidenceInstance(id=node_id, kind="item_trace", implicates="char:x", strength=strength, artifact=node_id)
        for node_id, strength in [("a", 0.6), ("b", 0.4), ("c", 0.5), ("d", 0.5)]
    ]

    paths = find_two_evidence_paths(nodes, 1.0)

    assert sorted(map(sorted, paths)) == [["a", "b"], ["c", "d"]]


def test_two_paths_needs_one_path_without_a_witness() -> None:
    """Evidence made only of witnesses gives no paths, since one path must need no NPC's cooperation."""
    nodes = [
        EvidenceInstance(
            id="w1",
            kind="witness",
            implicates="char:x",
            strength=1.0,
            holder="char:y",
            artifact="w1",
        ),
        EvidenceInstance(
            id="w2",
            kind="witness",
            implicates="char:x",
            strength=1.0,
            holder="char:z",
            artifact="w2",
        ),
    ]

    assert find_two_evidence_paths(nodes, 1.0) == []


def test_start_run_keeps_truth_server_side() -> None:
    """Starting a run stores the hidden truth on the run, names the player, and sets a public incident."""
    ctx = start_run(content(), 5, "Ash")

    assert ctx.truth is not None
    assert ctx.state.world.actors[ctx.player_id].name == "Ash"
    assert ctx.incident is not None and ctx.incident.item


def test_every_incident_validates_across_twenty_seeds() -> None:
    """Every incident template generates a solvable scenario for 20 seeds."""
    bundle = content()

    for incident_id in sorted(bundle.incidents):
        for seed in range(20):
            scenario = generate(bundle, seed, incident_id)

            assert scenario.truth.incident_id == incident_id and len(scenario.truth.paths) == 2, (
                incident_id,
                seed,
            )


def test_a_culprit_who_does_not_remember_knows_nothing_of_the_theft() -> None:
    """In the compulsion incident the culprit acted without remembering, so it knows nothing about the night."""
    scenario = generate(content(), 2, "incident:compulsion")
    culprit = scenario.truth.roles["culprit"]

    known = [scenario.minds.facts[entry.fact_id].prop for entry in scenario.minds.knowledge.get(culprit, [])]

    assert scenario.world.secrets["secret:exposed"].holder == culprit
    assert not [prop for prop in known if prop.predicate in ("took", "was_at", "is_in")]


def test_an_incident_that_needs_a_secret_gives_the_culprit_that_secret() -> None:
    """In the sale incident the culprit always holds the debt secret that motivates it."""
    bundle = content()

    for seed in range(5):
        scenario = generate(bundle, seed, "incident:sale")

        assert scenario.world.secrets["secret:debt"].holder == scenario.truth.roles["culprit"]
