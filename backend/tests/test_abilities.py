"""Tests ability cards: limited uses, passive bonuses, and powers unlocked by revealing a secret (docs/04 §4).

An ability card gives a character an extra action or a passive bonus, such as better lock picking.
"""

from hidden_agenda.core.models import ItemProperty, Proposition
from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal, step_tick
from hidden_agenda.runtime.views import build_known_world, known_by
from hidden_agenda.scenario.generator import generate
from hidden_agenda.sim.models import AbilityState, Activity, Event, SecretState
from hidden_agenda.sim.perception import notice_chance, perceive
from hidden_agenda.sim.rules.executors.objects import pick_chance
from hidden_agenda.sim.rules.legal import legal_actions
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

REYES = "char:reyes"
HALE = "char:hale"
BRANDT = "char:brandt"
VAHL = "char:vahl"
OKAFOR = "char:okafor"
QUINLAN = "char:quinlan"


def started_run(builder: WorldBuilder, t: int = 600) -> RunContext:
    """Starts a run from the built world at game time `t` (minutes since 00:00 day 1)."""
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = t
    return ctx


def offered(ctx: RunContext, actor: str) -> set[str]:
    """Returns the action definition ids the actor is currently offered."""
    known = build_known_world(ctx.state, actor, None)
    return {option.def_id for option in legal_actions(ctx.rules(), actor, known)}


def known_props(ctx: RunContext, actor: str) -> list[Proposition]:
    """Returns the propositions of every fact the actor knows."""
    minds = ctx.state.minds
    return [
        minds.facts[fact_id].prop for fact_id in known_by(minds, actor) if fact_id in minds.facts
    ]


def ability(ctx: RunContext, actor: str, ability_id: str) -> AbilityState | None:
    """Returns the actor's state for an ability, or None if the actor does not have it."""
    return next(
        (
            state
            for state in ctx.state.world.actors[actor].abilities
            if state.ability_id == ability_id
        ),
        None,
    )


def test_a_limited_ability_is_spent_and_then_no_longer_offered() -> None:
    """Jury-rigging a camera breaks it and spends a use; with uses left it is still offered, with none it is not."""
    ctx = started_run(WorldBuilder.start().at(REYES, "loc:plant"))
    assert "jury_rig_camera" in offered(ctx, REYES)

    run_proposal(ctx, proposal(REYES, "jury_rig_camera"))
    step_tick(ctx, None, TickPlan(proposals=[]))
    spent = ability(ctx, REYES, "jury_rig_camera")
    ctx.state.world.actors[REYES].location = "loc:garage"
    still = "jury_rig_camera" in offered(ctx, REYES)
    ctx.state.world.actors[REYES].abilities = [
        state.model_copy(update={"uses_left": 0})
        if state.ability_id == "jury_rig_camera"
        else state
        for state in ctx.state.world.actors[REYES].abilities
    ]

    assert ctx.state.world.cameras["cam:07"].broken
    assert spent is not None and spent.uses_left == 1
    assert still
    assert "jury_rig_camera" not in offered(ctx, REYES)


def test_a_multi_tick_ability_completes_on_its_last_use_and_spends_it() -> None:
    """Eavesdropping on the mess runs over several ticks, finishes cleanly and uses up the last use."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:corridor_a"))
    ctx.state.world.actors[HALE].abilities = [AbilityState(ability_id="eavesdrop", uses_left=1)]

    run_proposal(ctx, proposal(HALE, "eavesdrop", location="loc:mess"))
    listening = ctx.state.world.actors[HALE].activity
    for _ in range(3):
        step_tick(ctx, None, TickPlan(proposals=[]))

    assert listening is not None and listening.params.location == "loc:mess"
    assert ctx.state.world.actors[HALE].activity is None
    assert ability(ctx, HALE, "eavesdrop") == AbilityState(ability_id="eavesdrop", uses_left=0)
    assert not any(event.outcome == "failure" and event.actor == HALE for event in ctx.events)


def test_the_locksmith_card_raises_the_pick_chance() -> None:
    """The lock-pick bonus ability raises Reyes's pick chance by exactly the tuned bonus."""
    ctx = started_run(WorldBuilder.start().at(REYES, "loc:corridor_a"))
    with_card = pick_chance(ctx.rules(), REYES, "door:office")
    ctx.state.world.actors[REYES].abilities = [
        state
        for state in ctx.state.world.actors[REYES].abilities
        if state.ability_id != "pick_lock_bonus"
    ]
    without = pick_chance(ctx.rules(), REYES, "door:office")

    rolls = ctx.tuning.rolls
    assert round(with_card - without, 6) == round(
        rolls.pick_per_technical * rolls.pick_card_bonus, 6
    )


def test_overlooked_makes_hale_harder_to_notice() -> None:
    """Hale's overlooked passive lowers the chance Vahl notices Hale by the tuned bonus."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:mess").at(VAHL, "loc:mess"))
    world = ctx.state.world
    hale = world.actors[HALE]
    as_hale = notice_chance(ctx.rules(), world.actors[VAHL], hale)
    plain = notice_chance(ctx.rules(), world.actors[VAHL], hale.model_copy(update={"id": REYES}))

    assert round(plain - as_hale, 6) == ctx.tuning.rolls.overlooked_bonus


def test_an_eavesdropper_next_door_hears_a_conversation() -> None:
    """Hale, eavesdropping from corridor A, hears what Brandt says in the mess."""
    ctx = started_run(
        WorldBuilder.start().at(HALE, "loc:corridor_a").at(BRANDT, "loc:mess").at(VAHL, "loc:mess")
    )
    params = proposal(HALE, "eavesdrop", location="loc:mess").params
    ctx.state.world.actors[HALE].activity = Activity(
        action_id="action:9", action_def_id="eavesdrop", params=params, started_t=600, ends_t=610
    )
    said = Event(
        id="evt:009999",
        t=600,
        type="say",
        actor=BRANDT,
        location="loc:mess",
        text="Keep this quiet.",
    )

    heard = perceive(ctx.rules(), said).perceptions

    assert any(perception.actor == HALE and perception.channel == "audio" for perception in heard)


def test_a_secret_that_grants_an_ability_gives_it_to_its_holder_at_generation() -> None:
    """When every secret grants an ability, every secret holder has that ability in the generated world."""
    bundle = content()
    secrets = {
        secret_id: secret.model_copy(update={"abilities": ["read_research_logs"]})
        for secret_id, secret in bundle.secrets.items()
    }
    scenario = generate(bundle.model_copy(update={"secrets": secrets}), 3)

    holders = {secret.holder for secret in scenario.world.secrets.values()}
    assert holders
    for holder in holders:
        assert any(
            state.ability_id == "read_research_logs"
            for state in scenario.world.actors[holder].abilities
        )


def test_the_sample_anomaly_lets_the_exposed_actor_sense_the_sample() -> None:
    """In a sample-anomaly run, the exposed actor can sense the sample and the sample carries an anomaly flag."""
    for seed in range(40):
        scenario = generate(content(), seed)
        if scenario.truth.anomaly.id == "sample":
            break
    exposed = scenario.truth.anomaly.details["exposed"]
    erb7 = scenario.world.items["item:sample_erb7"]

    assert any(
        state.ability_id == "sense_sample" for state in scenario.world.actors[exposed].abilities
    )
    assert any(prop.key == "anomaly_flag" for prop in erb7.properties)


def test_confess_unlocks_the_reveal_power_and_it_becomes_legal() -> None:
    """Confessing the informant secret unlocks the invoke-HQ power, which then makes Hale the backed successor."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:control"))
    ctx.state.world.secrets["secret:informant"] = SecretState(id="secret:informant", holder=HALE)
    assert "invoke_hq" not in offered(ctx, HALE)

    run_proposal(ctx, proposal(HALE, "confess", secret="secret:informant", text="I report to HQ."))
    legal = "invoke_hq" in offered(ctx, HALE)
    run_proposal(ctx, proposal(HALE, "invoke_hq"))

    assert legal
    assert ctx.state.world.command.backed_successor == HALE
    assert ability(ctx, HALE, "invoke_hq") == AbilityState(ability_id="invoke_hq", uses_left=0)


def test_revealing_a_power_already_held_lifts_its_use_limit() -> None:
    """Revealing a secret whose power Hale already holds, locked with one use, unlocks it with unlimited uses."""
    bundle = content()
    informant = bundle.secrets["secret:informant"].model_copy(update={"on_reveal": "door_override"})
    ctx = new_run(
        bundle.model_copy(update={"secrets": {**bundle.secrets, "secret:informant": informant}}),
        WorldBuilder.start().build(),
        1,
    )
    ctx.state.world.actors[HALE].abilities.append(
        AbilityState(ability_id="door_override", uses_left=1, unlocked=False)
    )
    ctx.state.world.secrets["secret:informant"] = SecretState(id="secret:informant", holder=HALE)

    run_proposal(
        ctx, proposal(HALE, "confess", secret="secret:informant", text="I am not what you think.")
    )

    assert ability(ctx, HALE, "door_override") == AbilityState(
        ability_id="door_override", uses_left=None
    )


def test_medical_scan_reads_exposure_privately() -> None:
    """Brandt's scan of Hale shows Hale's exposure level to Brandt only, not to Vahl in the same room."""
    ctx = started_run(
        WorldBuilder.start().at(BRANDT, "loc:medbay").at(HALE, "loc:medbay").at(VAHL, "loc:medbay")
    )
    ctx.state.world.actors[HALE].exposure_level = 2

    run_proposal(ctx, proposal(BRANDT, "medical_scan", target=HALE))
    for _ in range(3):
        step_tick(ctx, None, TickPlan(proposals=[]))

    reading = [
        (prop.subject, prop.object)
        for prop in known_props(ctx, BRANDT)
        if prop.predicate == "scan_shows"
    ]
    assert reading == [(HALE, "exposed_2")]
    assert not any(prop.predicate == "scan_shows" for prop in known_props(ctx, VAHL))


def test_sedate_puts_a_restrained_patient_under_and_uses_the_dose() -> None:
    """Sedating restrained Vahl incapacitates and then impairs Vahl, and uses up the sedative."""
    ctx = started_run(
        WorldBuilder.start()
        .at(BRANDT, "loc:medbay")
        .at(VAHL, "loc:medbay")
        .give("item:sedative_1", BRANDT)
    )
    ctx.state.world.actors[VAHL].status = "restrained"

    run_proposal(ctx, proposal(BRANDT, "sedate", target=VAHL, item="item:sedative_1"))

    vahl = ctx.state.world.actors[VAHL]
    rules = ctx.tuning.rules
    assert vahl.status == "incapacitated"
    assert vahl.impaired_until_t == vahl.status_until_t + rules.sedative_impaired_min  # type: ignore[operator]
    assert ctx.state.world.items["item:sedative_1"].destroyed


def test_sedate_needs_a_held_patient() -> None:
    """Sedating someone who is not restrained is rejected."""
    ctx = started_run(
        WorldBuilder.start()
        .at(BRANDT, "loc:medbay")
        .at(VAHL, "loc:medbay")
        .give("item:sedative_1", BRANDT)
    )

    assert not validate(
        ctx.rules(), proposal(BRANDT, "sedate", target=VAHL, item="item:sedative_1")
    ).ok


def test_search_reveals_and_takes_what_a_suspect_carries() -> None:
    """Searching suspect Reyes shows Quinlan the snowcat keys Reyes carries and hands them to Quinlan."""
    ctx = started_run(WorldBuilder.start().at(QUINLAN, "loc:mess").at(REYES, "loc:mess"))
    ctx.state.world.actors[REYES].suspicion = "suspect"

    run_proposal(ctx, proposal(QUINLAN, "search_person", target=REYES, item="item:snowcat_keys"))

    found = {
        prop.object
        for prop in known_props(ctx, QUINLAN)
        if prop.predicate == "has" and prop.subject == REYES
    }
    assert "item:snowcat_keys" in found
    assert ctx.state.world.items["item:snowcat_keys"].holder == QUINLAN


def test_search_needs_a_suspect_or_held_target() -> None:
    """Searching a person who is neither a suspect nor restrained is rejected."""
    ctx = started_run(WorldBuilder.start().at(QUINLAN, "loc:mess").at(REYES, "loc:mess"))

    assert not validate(ctx.rules(), proposal(QUINLAN, "search_person", target=REYES)).ok


def test_frostbite_impairs_after_the_safe_time_and_cold_immunity_is_spared() -> None:
    """Staying outside past the safe time impairs and logs Hale with frostbite, but not Reyes with cold immunity."""
    ctx = started_run(WorldBuilder.start().at(HALE, "loc:airstrip").at(REYES, "loc:airstrip"))
    rules = ctx.tuning.rules
    for actor in (HALE, REYES):
        ctx.state.world.actors[actor].outside_since_t = 600 - rules.outdoor_safe_min
    ctx.state.world.actors[REYES].abilities.append(
        AbilityState(ability_id="cold_immunity", unlocked=False)
    )

    step_tick(ctx, None, TickPlan(proposals=[]))
    step_tick(ctx, None, TickPlan(proposals=[]))

    world = ctx.state.world
    lines = [record for record in world.logs if record.text_key == "frostbite"]
    assert world.actors[HALE].impaired_until_t == world.t + rules.frostbite_impaired_min
    assert world.actors[REYES].impaired_until_t is None
    assert [record.prop.subject for record in lines] == [HALE]


def test_sense_sample_finds_the_sample_then_cools_down() -> None:
    """Sensing the sample tells Okafor it is in the cold store, then the ability is unavailable during its cooldown."""
    ctx = started_run(WorldBuilder.start().at(OKAFOR, "loc:mess"))
    ctx.state.world.actors[OKAFOR].abilities.append(AbilityState(ability_id="sense_sample"))

    run_proposal(ctx, proposal(OKAFOR, "sense_sample", item="item:sample_erb7"))

    where = [
        prop.object
        for prop in known_props(ctx, OKAFOR)
        if prop.predicate == "is_in" and prop.subject == "item:sample_erb7"
    ]
    state = ability(ctx, OKAFOR, "sense_sample")
    assert where == ["loc:cold_store"]
    assert state is not None and state.ready_t == 600 + ctx.tuning.anomaly.sense_sample_cooldown_min
    assert "sense_sample" not in offered(ctx, OKAFOR)


def test_analysis_shows_the_anomaly_flag_that_a_plain_look_does_not() -> None:
    """A finished sample analysis reveals the sample's anomaly flag to the analyst."""
    ctx = started_run(WorldBuilder.start().at(OKAFOR, "loc:lab_b").give("item:sample_erb7", OKAFOR))
    item = ctx.state.world.items["item:sample_erb7"]
    item.properties = [*item.properties, ItemProperty(key="anomaly_flag", value="active_growth")]

    run_proposal(ctx, proposal(OKAFOR, "analyse_sample", item="item:sample_erb7"))
    for _ in range(4):
        step_tick(ctx, None, TickPlan(proposals=[]))

    seen = {prop.object for prop in known_props(ctx, OKAFOR) if prop.predicate == "has_property"}
    assert "active_growth" in seen
