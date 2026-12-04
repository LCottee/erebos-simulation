"""Tests the flavour pass, the last scenario-generation step (step 11), which writes the morning briefing and
crew bios.

The flavour text comes from a language-model call. Its answer is checked (no invented characters, no secret
keywords, a bio for everyone), retried on failure, replaced by template text if every retry fails, and it
never changes the world or the hidden truth.
"""

import asyncio
import json

from hidden_agenda.api.project import dossiers
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import ProtocolSettings
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.flavour import (
    crew_ids,
    fallback_flavour,
    flavour_messages,
    flavour_problem,
)
from hidden_agenda.runtime.start import start_run
from hidden_agenda.scenario.models import BioLine, Flavour
from tests.builders import content

SEED = 3


def answer(
    ctx: RunContext,
    bio: str = "Keeps to the work and says little.",
    briefing: str = "Morning report. Keep your eyes open.",
) -> str:
    """Builds a flavour answer as JSON: the briefing, and one bio per crew member ending with `bio`."""
    bios = [
        {"actor": actor, "text": f"{ctx.state.world.actors[actor].name} is listed here. {bio}"}
        for actor in crew_ids(ctx)
    ]
    return json.dumps({"briefing": briefing, "bios": bios})


def session_with(replies: list[str]) -> tuple[RunSession, MockProvider]:
    """Generates a session whose flavour calls get the given replies in order."""
    bundle = content()
    mock = MockProvider(replies={"Flavour": replies})
    gateway = Gateway(mock, Cassette(), "mock", bundle.llm.repair_message, parallel=2)
    session = RunSession("run:test", SEED, "Ash", ProtocolSettings(), gateway)
    asyncio.run(session.generate(bundle, None))
    return session, mock


def test_a_clean_answer_becomes_the_briefing_and_the_bios() -> None:
    """A valid first answer is used after one call for the briefing and every dossier bio."""
    ctx = start_run(content(), SEED, "Ash")
    session, mock = session_with([answer(ctx)])
    live = session.run_context()

    assert len(mock.calls) == 1
    assert (
        live.flavour is not None and live.flavour.briefing == "Morning report. Keep your eyes open."
    )
    assert all(dossier.public_bio.endswith("says little.") for dossier in dossiers(live))
    assert session.view().me.briefing == live.flavour.briefing


def test_an_invented_character_is_rejected_then_the_fallback_is_used() -> None:
    """Answers that mention a character who does not exist are retried, and after every retry fails the template
    text is used.
    """
    ctx = start_run(content(), SEED, "Ash")
    bad = answer(ctx, bio="Was close to Dr Marlowe before the winter.")
    retries = content().tuning.generator.flavour_retries
    session, mock = session_with([bad] * (2 * (retries + 1)))

    assert len(mock.calls) == 2 * (retries + 1)
    assert session.run_context().flavour == fallback_flavour(session.run_context())


def test_a_retry_that_passes_is_kept() -> None:
    """After two answers mentioning an unknown content id, a valid third answer is used."""
    ctx = start_run(content(), SEED, "Ash")
    bad = answer(ctx, bio="See char:ghost for details.")
    session, _ = session_with([bad, bad, answer(ctx)])
    flavour = session.run_context().flavour

    assert flavour is not None and flavour.briefing == "Morning report. Keep your eyes open."


def test_the_check_rejects_secret_keywords_and_missing_bios() -> None:
    """The answer check passes a clean answer and rejects one missing a bio or containing a secret keyword."""
    ctx = start_run(content(), SEED, "Ash")
    prompt = flavour_messages(ctx)[-1].content
    word = next(
        keyword.removeprefix("(?i)")
        for secret_id in sorted(ctx.state.world.secrets)
        for keyword in ctx.content.secrets[secret_id].keywords
        if keyword.removeprefix("(?i)").isalpha()
    )  # fmt: skip
    clean = Flavour.model_validate_json(answer(ctx))
    short = clean.model_copy(update={"bios": clean.bios[1:]})
    leak = clean.model_copy(update={"briefing": f"Rumour has it: {word.lower()}."})

    assert flavour_problem(ctx, clean, prompt) is None
    assert flavour_problem(ctx, short, prompt) is not None
    assert flavour_problem(ctx, leak, prompt) is not None


def test_the_prompt_holds_no_secret_or_role() -> None:
    """The flavour prompt contains no secret text and no hidden role name."""
    ctx = start_run(content(), SEED, "Ash")
    prompt = flavour_messages(ctx)[-1].content

    assert all(
        ctx.content.secrets[secret_id].text not in prompt for secret_id in ctx.state.world.secrets
    )
    assert ctx.truth is not None and not any(slot in prompt for slot in ctx.truth.roles)


def test_flavour_never_changes_the_world() -> None:
    """A session after the flavour pass has the same world and hidden truth as a run started without it."""
    ctx = start_run(content(), SEED, "Ash")
    session, _ = session_with([answer(ctx)])

    assert session.run_context().state.world == ctx.state.world
    assert session.run_context().truth == ctx.truth


def test_the_fallback_names_every_crew_member() -> None:
    """The template text has one bio per crew member, in order, each mentioning that person's name."""
    ctx = start_run(content(), SEED, "Ash")

    assert [bio.actor for bio in fallback_flavour(ctx).bios] == crew_ids(ctx)
    assert all(
        isinstance(bio, BioLine) and ctx.state.world.actors[bio.actor].name in bio.text
        for bio in fallback_flavour(ctx).bios
    )
