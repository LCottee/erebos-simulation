"""Tests speech and evidence actions (docs/04 §5.3, §5.4, §6) and open player options.

An open option is an action offered to the player with some parameters left for the player to fill in,
used when there are too many possible combinations to list.
"""

from hidden_agenda.runtime.player import bind_open, player_options

from hidden_agenda.core.models import ActionParams, Proposition
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_instant, run_proposal
from hidden_agenda.sim.models import AbilityState, Leverage, SecretState
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
REYES = "char:reyes"


def together(*actors: str, place: str = "loc:lab_b") -> RunContext:
    """Starts a run at 10:00 with the given actors in one location."""
    builder = WorldBuilder.start()
    for actor in actors:
        builder = builder.at(actor, place)
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 600
    return ctx


def known_facts(ctx: RunContext, actor: str) -> set[tuple[str, str | None, str | None]]:
    """Returns (predicate, subject, object) for each fact the actor knows."""
    facts = ctx.state.minds.facts
    return {
        (
            facts[entry.fact_id].prop.predicate,
            facts[entry.fact_id].prop.subject,
            facts[entry.fact_id].prop.object,
        )
        for entry in ctx.state.minds.knowledge.get(actor, [])
    }


def test_clarify_drops_the_players_reading_but_not_what_was_heard() -> None:
    """Clarifying the second claim removes it from what the player told, but the assertions Hale heard stay."""
    ctx = together(PLAYER, HALE)
    run_proposal(ctx, proposal(PLAYER, "converse", target=HALE, choice="in_person"))
    claims = [
        Proposition(predicate="was_at", subject=PLAYER, object="loc:mess", t_from=120, t_to=240),
        Proposition(
            predicate="was_at", subject=REYES, object="loc:cold_store", t_from=120, t_to=240
        ),
    ]
    run_proposal(
        ctx, proposal(PLAYER, "say", text="I was in the mess; Reyes was not.", claims=claims)
    )
    heard = list(ctx.state.minds.assertions)

    run_instant(ctx, proposal(PLAYER, "clarify", choice="1"))

    told = ctx.state.minds.told[PLAYER]
    assert [ctx.state.minds.claims[entry.claim_id].prop.subject for entry in told] == [PLAYER]
    assert ctx.state.minds.assertions == heard


def test_public_statement_reaches_the_whole_station() -> None:
    """A public statement is asserted to the crew in other rooms, who hear it over the station audio."""
    ctx = together(PLAYER)
    claim = Proposition(predicate="was_at", subject=HALE, object="loc:cold_store", t_from=120)

    [event] = run_proposal(
        ctx, proposal(PLAYER, "public_statement", text="Hale was there.", claims=[claim])
    )

    [assertion] = ctx.state.minds.assertions
    assert set(assertion.listeners) >= {HALE, REYES}
    assert {
        perception.channel for perception in event.perceived_by if perception.actor != PLAYER
    } == {"station_audio"}


def test_present_evidence_shows_the_item_not_the_conclusion() -> None:
    """Showing Hale the glove teaches Hale the glove's property (it is Hale's), not any conclusion about it."""
    ctx = together(PLAYER, HALE)
    ctx.state.world.items["item:glove_hale"].holder = PLAYER
    run_proposal(ctx, proposal(PLAYER, "converse", target=HALE, choice="in_person"))

    run_proposal(ctx, proposal(PLAYER, "present_evidence", record="item:glove_hale"))

    assert ("has_property", "item:glove_hale", HALE) in known_facts(ctx, HALE)


def test_present_evidence_needs_a_listener() -> None:
    """Presenting evidence with nobody to show it to is rejected."""
    ctx = together(PLAYER)
    ctx.state.world.items["item:glove_hale"].holder = PLAYER

    show = proposal(PLAYER, "present_evidence", record="item:glove_hale")

    assert validate(ctx.rules(), show).reason == "failed any_of"


def test_confess_exposes_and_grants_the_reveal_power() -> None:
    """Confessing a secret exposes it, tells the listener, and grants the ability the secret unlocks on reveal."""
    ctx = together(PLAYER, HALE)
    ctx.state.world.secrets["secret:erased"] = SecretState(id="secret:erased", holder=PLAYER)
    secret_def = ctx.content.secrets["secret:erased"]
    ctx.content.secrets["secret:erased"] = secret_def.model_copy(update={"on_reveal": "guard"})
    try:
        run_proposal(ctx, proposal(PLAYER, "confess", secret="secret:erased", text="It was me."))
    finally:
        ctx.content.secrets["secret:erased"] = secret_def

    assert "secret:erased" in ctx.state.world.exposed_secrets
    assert ("has_secret", PLAYER, "secret:erased") in known_facts(ctx, HALE)
    assert AbilityState(ability_id="guard") in ctx.state.world.actors[PLAYER].abilities


def test_expose_spends_the_card_shows_proof_and_flags_a_crime() -> None:
    """Exposing Reyes's secret with leverage spends the leverage, shares the proof and makes Reyes a suspect."""
    ctx = together(PLAYER, HALE)
    world = ctx.state.world
    world.secrets["secret:debt"] = SecretState(id="secret:debt", holder=REYES)
    world.leverage["lev:1"] = Leverage(
        id="lev:1",
        holder=PLAYER,
        about=REYES,
        secret_id="secret:debt",
        proof_ids=["item:glove_hale"],
    )

    run_proposal(ctx, proposal(PLAYER, "expose", leverage="lev:1", text="Reyes is in debt."))

    assert "secret:debt" in world.exposed_secrets
    assert world.leverage["lev:1"].spent
    assert world.actors[REYES].suspicion == "suspect"
    assert ("has_property", "item:glove_hale", HALE) in known_facts(ctx, REYES)


def test_expose_without_leverage_is_rejected() -> None:
    """Exposing with leverage the player does not hold is rejected."""
    ctx = together(PLAYER, HALE)

    assert validate(ctx.rules(), proposal(PLAYER, "expose", leverage="lev:9", text="x")).reason == (
        "leverage is not available"
    )


def test_an_action_with_too_many_bindings_becomes_one_open_option() -> None:
    """Forging a log is offered as one open option; filling it in binds the rest, and an unknown room gives None."""
    ctx = together(PLAYER, place="loc:control")
    ctx.state.world.secrets["secret:knows_password"] = SecretState(
        id="secret:knows_password", holder=PLAYER
    )

    [forge] = [choice for choice in player_options(ctx) if choice.option.def_id == "forge_log"]
    assert [param.name for param in forge.open_params] == ["target", "location", "window"]

    picks = ActionParams(target=REYES, location="loc:cold_store", t_from=120)
    bound = bind_open(ctx, forge, picks)
    assert bound == ActionParams(target=REYES, location="loc:cold_store", t_from=120, t_to=240)
    assert bind_open(ctx, forge, picks.model_copy(update={"location": "loc:nowhere"})) is None


def test_instant_actions_with_parameters_are_open_options() -> None:
    """Instant actions that take parameters, such as watching a feed or reading a dossier, are open options."""
    ctx = together(PLAYER, place="loc:control")

    verbs = {choice.option.def_id for choice in player_options(ctx) if choice.open_params}

    assert {"watch_feed", "read_dossier"} <= verbs
