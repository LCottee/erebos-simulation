"""Tests how the scenario generator deals secrets to characters and seeds their starting relationships.

See docs/05 §3 steps 4–5, §4.2 and §6. Some secrets belong to one anomaly module (the uncanny element
picked for the run, such as a synthetic crew member) and must only appear in runs that use that module.
"""

from hidden_agenda.scenario.generator import generate
from tests.builders import content

SEEDS = range(30)


def test_module_secrets_only_appear_in_their_module() -> None:
    """Across 30 seeds, every dealt secret is either general or belongs to the run's anomaly module."""
    bundle = content()

    for seed in SEEDS:
        scenario = generate(bundle, seed)
        module = scenario.truth.anomaly.id

        for secret in scenario.world.secrets.values():
            assert bundle.secrets[secret.id].module in (None, module), (seed, secret.id)


def test_the_anomaly_deals_its_secret_to_the_drawn_actor_and_an_unaware_synthetic_does_not_know() -> (
    None
):
    """When a synthetic crew member exists, its secret goes to the chosen actor, who knows it only if self-aware."""
    bundle = content()
    checked = 0

    for seed in SEEDS:
        scenario = generate(bundle, seed)
        anomaly = scenario.truth.anomaly
        if anomaly.id != "synthetic" or anomaly.details.get("exists") != "true":
            continue
        checked += 1
        secret = scenario.world.secrets["secret:synthetic"]

        assert secret.holder == anomaly.details["actor"]
        assert secret.self_aware == (anomaly.details["aware"] == "true")
    assert checked


def test_requirements_and_player_eligibility_limit_holders() -> None:
    """The player only holds player-eligible secrets, and the falsified-data secret goes only to someone with
    science access.
    """
    bundle = content()

    for seed in SEEDS:
        world = generate(bundle, seed).world

        for secret in world.secrets.values():
            holder = world.actors[secret.holder]
            assert holder.controller != "human" or bundle.secrets[secret.id].player_eligible
            if secret.id == "secret:falsified":
                assert "science" in holder.access


def test_a_partner_secret_labels_the_pair_and_lifts_affinity() -> None:
    """An affair or crush secret labels the holder's relationship and raises its affinity to at least the floor;
    only an affair is mutual.
    """
    bundle = content()
    floor = bundle.tuning.generator.affair_affinity
    seen = 0

    for seed in SEEDS:
        scenario = generate(bundle, seed)
        partner_secrets = [
            s for s in scenario.world.secrets.values() if s.id in ("secret:affair", "secret:crush")
        ]
        for secret in partner_secrets:
            assert secret.about is not None and secret.about != secret.holder
            relationship = scenario.minds.relationships[secret.holder][secret.about]
            label = "lover" if secret.id == "secret:affair" else "crush"
            returned = label in scenario.minds.relationships[secret.about][secret.holder].labels
            seen += 1

            assert label in relationship.labels and relationship.affinity >= floor
            assert returned == (label == "lover")
    assert seen


def test_a_relationship_prior_shapes_the_starting_relationship() -> None:
    """The content's rivalry between Okafor and Vahl gives Okafor a negative, rival-labelled starting relationship."""
    scenario = generate(content(), 0)
    relationship = scenario.minds.relationships["char:okafor"]["char:vahl"]

    assert "rival" in relationship.labels
    assert relationship.affinity < 0
