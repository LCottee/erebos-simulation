"""Tests the scripted night before the game starts and the incident template's branches (docs/05 §3 step 6, §5).

The generator plays the incident (the crime it plans for the night) through the real action rules, so door
logs, recordings and witnesses' knowledge come from executed events. An incident template can offer
alternative steps, and the step chosen rules out the others.
"""

from hidden_agenda.core.models import ItemProperty
from hidden_agenda.runtime.start import start_run
from hidden_agenda.scenario.draft import Draft
from hidden_agenda.scenario.generator import (
    assign_roles,
    assign_secrets,
    fill_slots,
    generate,
    scenario_rng,
)
from hidden_agenda.scenario.models import GeneratedScenario, GenerationFailed
from hidden_agenda.scenario.night import group_passes, rule_context, shortest_walk, step_ruled_out
from hidden_agenda.scenario.validator import validate
from tests.builders import WorldBuilder, content

PAIR = "incident:pair"


def evidence_artifact(scenario: GeneratedScenario, node_id: str) -> str:
    """Returns the artifact id (log, item, actor or event) behind an evidence node such as `e1`."""
    return next(evidence.artifact for evidence in scenario.truth.evidence if evidence.id == node_id)


def test_the_culprits_cold_store_entry_wrote_a_real_door_log() -> None:
    """The door-log evidence is a real cold-store door log entry made with the culprit's keycard."""
    scenario = generate(content(), 3)
    culprit = scenario.truth.roles["culprit"]
    record = next(log for log in scenario.world.logs if log.id == evidence_artifact(scenario, "e1"))
    card = scenario.world.items[record.prop.subject]

    assert record.source == "door" and record.prop.object == "loc:cold_store"
    assert ItemProperty(key="keycard_of", value=culprit) in card.properties


def test_the_witness_knows_what_it_saw_from_perception() -> None:
    """The partial witness knows where the culprit was from what it perceived, not from scenario-written facts."""
    scenario = generate(content(), 3)
    culprit, witness = scenario.truth.roles["culprit"], scenario.truth.roles["witness_partial"]
    facts = [scenario.minds.facts[entry.fact_id] for entry in scenario.minds.knowledge[witness]]

    seen = [
        fact for fact in facts if fact.prop.subject == culprit and fact.prop.predicate == "was_at"
    ]
    assert seen and all(fact.created_by != "scenario" for fact in seen)
    assert evidence_artifact(scenario, "e4") == witness


def test_the_corridor_recording_is_a_real_tape_entry() -> None:
    """The recording evidence is a real camera 03 tape entry."""
    scenario = generate(content(), 3)

    entry = next(
        recording
        for recording in scenario.world.recordings
        if recording.event_id == evidence_artifact(scenario, "e5")
    )
    assert entry.camera == "cam:03"


def test_sleepers_outside_the_script_perceive_nothing() -> None:
    """NPCs with no role in the incident learn nothing overnight, and everyone starts the day free in the mess."""
    scenario = generate(content(), 3)
    npcs = [actor for actor in scenario.world.actors.values() if actor.controller != "human"]
    idle = [npc.id for npc in npcs if npc.id not in scenario.truth.roles.values()]

    night = [
        entry
        for actor_id in idle
        for entry in scenario.minds.knowledge.get(actor_id, [])
        if scenario.minds.facts[entry.fact_id].prop.predicate != "has_property"
    ]
    assert idle and not night
    assert all(
        actor.location == "loc:mess" and actor.status == "free"
        for actor in scenario.world.actors.values()
    )


def test_a_slot_requirement_is_met_by_every_assigned_accomplice() -> None:
    """Whenever role filling succeeds, the chosen accomplice passes the accomplice role's requirements."""
    bundle = content()
    group = bundle.incidents[PAIR].slot_requires["accomplice"]

    filled = 0
    for seed in range(10):
        draft = Draft(bundle, scenario_rng(seed, 0))
        assign_roles(draft, bundle.incidents[PAIR], "signal")
        assign_secrets(draft, "signal")
        try:
            fill_slots(draft, bundle.incidents[PAIR])
        except GenerationFailed:
            continue
        filled += 1

        assert group_passes(rule_context(draft, draft.world), draft.roles["accomplice"], group)
    assert filled >= 5


def test_a_jury_rigger_breaks_the_camera_in_person_and_leaves_tool_marks() -> None:
    """When the accomplice jury-rigs camera 05, it is broken and tool marks naming them stay in the cold store."""
    scenario = generate(content(), 3)
    accomplice = scenario.truth.roles["accomplice"]
    trace = scenario.world.items[evidence_artifact(scenario, "e2")]

    assert scenario.world.cameras["cam:05"].broken
    assert trace.holder == "loc:cold_store"
    assert ItemProperty(key="tool_marks", value=accomplice) in trace.properties


def test_a_pick_skips_the_branch_it_rules_out() -> None:
    """The action picked for step s2 decides which of the alternative steps s1 and s1b is skipped."""
    steps = {step.id: step for step in content().incidents[PAIR].steps}
    picks = {"s2": "jury_rig_camera"}

    assert step_ruled_out(steps["s1"], picks) and not step_ruled_out(steps["s1b"], picks)
    assert not step_ruled_out(steps["s1"], {"s2": "camera_toggle"}) and step_ruled_out(
        steps["s1b"], {"s2": "camera_toggle"}
    )


def test_a_move_to_a_far_room_walks_hop_by_hop() -> None:
    """A night route lists each room on the way, and is None when no openable doors lead there."""
    world = WorldBuilder.start().at("char:hale", "loc:quarters").build()

    assert shortest_walk(world, "char:hale", "loc:cold_store") == [
        "loc:corridor_a",
        "loc:cold_store",
    ]
    assert shortest_walk(world, "char:hale", "loc:plant") is None


def test_the_run_continues_the_nights_id_counters() -> None:
    """The run's fact id counter starts at or after the highest fact number the night used."""
    ctx = start_run(content(), 3, "Ash")
    night_facts = {
        int(fact_id.split(":")[1])
        for fact_id in ctx.state.minds.facts
        if fact_id.split(":")[1].isdigit()
    }

    assert night_facts and ctx.runtime.counters["fact"] >= max(night_facts)


def test_the_players_erased_tape_overlaps_the_incident_but_spares_evidence() -> None:
    """A player who erased tape erased part of the incident window but no camera used as evidence, and knows it."""
    bundle = content()
    low, high = bundle.tuning.generator.erased_overlap_min
    checked = 0
    for seed in range(40):
        scenario = generate(bundle, seed)
        if scenario.world.secrets.get("secret:erased", None) is None:
            continue
        [window] = scenario.world.erased
        tapes = {recording.event_id: recording.camera for recording in scenario.world.recordings}
        used = {
            tapes[node.artifact] for node in scenario.truth.evidence if node.kind == "recording"
        }
        overlap = min(window.t_to, scenario.incident.window_to) - max(
            window.t_from, scenario.incident.window_from
        )
        known = [
            scenario.minds.facts[entry.fact_id].prop
            for entry in scenario.minds.knowledge[window.by]
        ]
        checked += 1

        assert low <= overlap <= high
        assert window.camera not in used
        assert any(prop.predicate == "erased" and prop.object == window.camera for prop in known)
        assert len(validate(scenario, bundle).paths) >= 2
    assert checked >= 3
