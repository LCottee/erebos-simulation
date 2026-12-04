"""Tests the speech interpreter, which turns what the player says to the station into structured claims.

A claim is something a character asserts, which may be false (docs/03 §6, §9). The interpreter is a
language-model call; if it is too slow, the speech still happens but carries no claims.
"""

import asyncio
import json

from hidden_agenda.runtime.player import player_options

from hidden_agenda.api.dto.commands import Command, CommandParams
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import ProtocolSettings
from hidden_agenda.epistemics.models import ClaimAdded
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.sim.models import Event
from tests.builders import content

SEED = 3
HALE = "char:hale"


def strategist(request: LlmRequest) -> str:
    """Answers every mock strategic decision by holding with option A."""
    return json.dumps({"thought": "Hold.", "choice": "A"})


def accuse_hale(request: LlmRequest) -> str:
    """Answers a mock interpreter request by reading the speech as an accusation that Hale caused the incident."""
    lines = request.messages[-1].content.splitlines()
    incident = next(line.split(": ")[0] for line in lines if line.startswith("incident:"))
    act = {
        "act": "accuse",
        "prop": {"subject": HALE, "predicate": "is_culprit_of", "object": incident},
        "sentiment": -0.6,
    }
    return json.dumps({"acts": [act]})


def announce(
    replies: dict[str, list[str]], timeout_s: float | None = None
) -> tuple[RunSession, MockProvider]:
    """Starts a session and has the player publicly say "Hale took the sample.", returning the session and mock.

    Args:
        replies: Canned mock replies by response schema name, used before the default responders.
        timeout_s: If set, overrides the player-conversation timeout in seconds.
    """
    mock = MockProvider(
        replies=replies,
        responders={"StrategicDecision": strategist, "InterpretedSpeech": accuse_hale},
    )
    bundle = content()
    gateway = Gateway(mock, Cassette(), "mock", bundle.llm.repair_message, parallel=2)
    session = RunSession("run:test", SEED, "Ash", ProtocolSettings(), gateway)
    asyncio.run(session.generate(bundle, None))
    ctx = session.run_context()
    if timeout_s is not None:
        ctx.tuning = ctx.tuning.model_copy(
            update={"latency": ctx.tuning.latency.model_copy(update={"p0_timeout_s": timeout_s})}
        )
    option = next(
        choice for choice in player_options(ctx) if choice.option.def_id == "public_statement"
    )

    async def submit_statement() -> None:
        command = Command(
            client_cmd_id="ps1",
            affordance_id=option.affordance_id,
            params=CommandParams(text="Hale took the sample."),
        )
        await session.submit(command)
        if session.task is not None:
            await session.task

    asyncio.run(submit_statement())
    return session, mock


def statement(session: RunSession) -> Event:
    """Returns the session's public-statement event."""
    return next(e for e in session.run_context().events if e.type == "public_statement")


def test_an_accusation_to_the_station_becomes_a_claim_everyone_hears() -> None:
    """The accusation becomes one claim about Hale that three or more characters believe; no secret is in the prompt."""
    session, mock = announce({})
    ctx = session.run_context()

    claims = [
        change.claim for change in statement(session).changes if isinstance(change, ClaimAdded)
    ]
    believers = [
        actor
        for actor, beliefs in ctx.state.minds.beliefs.items()
        if claims and claims[0].id in beliefs
    ]
    prompt = (
        next(call for call in mock.calls if call.schema_name == "InterpretedSpeech")
        .messages[-1]
        .content
    )

    assert [(claim.prop.subject, claim.prop.predicate) for claim in claims] == [
        (HALE, "is_culprit_of")
    ]
    assert claims[0].prop.object == ctx.incident.id if ctx.incident else False
    assert len(believers) >= 3
    assert "Hale took the sample." in prompt
    for secret in ctx.content.secrets.values():
        assert secret.text not in prompt


def test_a_slow_interpreter_falls_back_to_no_claims_and_the_speech_still_happens() -> None:
    """An interpreter reply that misses the timeout leaves the statement successful but with no claims."""
    session, _ = announce(
        {"InterpretedSpeech": ["SLEEP:0.5", json.dumps({"acts": []})]}, timeout_s=0.05
    )

    event = statement(session)

    assert event.outcome == "success"
    assert not any(isinstance(change, ClaimAdded) for change in event.changes)
