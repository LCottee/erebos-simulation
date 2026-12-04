"""Tests end-to-end play against the mock model provider.

Covers NPCs thinking through the model gateway, a player conversation, checks that no prompt contains a
secret it should not, and the debrief after the deadline.
"""

import asyncio
import json

from fastapi.testclient import TestClient
from hidden_agenda.runtime.player import player_options

from hidden_agenda.api.app import create_app
from hidden_agenda.api.dto.commands import Command, CommandParams
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import ProtocolSettings, Settings
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.turn import advance
from tests.builders import content

TOKEN = "t" * 32
AUTH = {"Authorization": f"Bearer {TOKEN}"}
SEED = 3


def strategist(request: LlmRequest) -> str:
    """Answers every mock strategic decision with option A and a "stay on shift" intention."""
    return json.dumps(
        {"thought": "Keep my head down.", "intention": "Stay on shift.", "choice": "A"}
    )


def talker(request: LlmRequest) -> str:
    """Answers every mock conversation turn with the same neutral line."""
    return json.dumps({"emotion": "neutral", "say": "Morning. What do you need?"})


def mock_session() -> tuple[RunSession, MockProvider]:
    """Generates a seed-3 session backed by the mock provider and returns the session and the mock."""
    mock = MockProvider(responders={"StrategicDecision": strategist, "ConversationTurn": talker})
    bundle = content()
    gateway = Gateway(mock, Cassette(), "mock", bundle.llm.repair_message, parallel=2)
    session = RunSession("run:test", SEED, "Ash", ProtocolSettings(), gateway)
    asyncio.run(session.generate(bundle, None))
    return session, mock


def submit_verb(
    session: RunSession, verb: str, text: str | None = None, command_number: int = 0
) -> None:
    """Submits the player's first option for the given action and waits for it to resolve.

    Args:
        command_number: Appended to the verb to make the client command id unique within a test.
    """
    option = next(
        choice for choice in player_options(session.run_context()) if choice.option.def_id == verb
    )

    async def submit() -> None:
        command = Command(
            client_cmd_id=f"{verb}{command_number}",
            affordance_id=option.affordance_id,
            params=CommandParams(text=text),
        )
        await session.submit(command)
        if session.task is not None:
            await session.task

    asyncio.run(submit())


def test_npcs_think_through_the_gateway_and_record_intentions() -> None:
    """After 30 minutes NPCs have made strategist calls, set intentions, and tagged their actions with them."""
    session, mock = mock_session()
    ctx = session.run_context()

    asyncio.run(advance(ctx, 30, gateway=session.gateway))

    assert any(call.schema_name == "StrategicDecision" for call in mock.calls)
    assert any(e.type == "intention_set" for e in ctx.events)
    assert any(e.intent_id for e in ctx.events if e.actor and e.actor != ctx.player_id)


def test_strategist_prompts_hold_no_other_actor_secret() -> None:
    """No prompt sent for an actor contains the text of a secret held by someone else."""
    session, mock = mock_session()
    ctx = session.run_context()
    asyncio.run(advance(ctx, 30, gateway=session.gateway))
    texts = {
        secret.holder: ctx.content.secrets[secret.id].text
        for secret in ctx.state.world.secrets.values()
    }

    for request in mock.calls:
        prompt = "\n".join(message.content for message in request.messages)
        leaked = [
            holder for holder, text in texts.items() if holder != request.actor and text in prompt
        ]
        assert leaked == [], request.actor


def test_player_conversation_streams_and_records_the_reply() -> None:
    """Saying something in a conversation streams the partner's reply, makes a talker call and costs patience."""
    session, mock = mock_session()
    submit_verb(session, "converse")
    world = session.run_context().state.world
    assert world.conversation is not None
    partner, patience = world.conversation.partner, world.conversation.patience

    submit_verb(session, "say", text="Morning. Did you sleep?")

    conversation = session.run_context().state.world.conversation
    lines = [envelope for envelope in session.buffer if envelope.type == "dialogue.line"]
    assert lines and lines[-1].payload.text == "Morning. What do you need?"  # type: ignore[union-attr]
    assert any(
        call.schema_name == "ConversationTurn" and call.actor == partner for call in mock.calls
    )
    assert conversation is not None and conversation.patience < patience


def test_talker_prompt_conceals_the_partner_secret() -> None:
    """The conversation prompt for the partner never contains the text of the partner's own secrets."""
    session, mock = mock_session()
    submit_verb(session, "converse")
    partner = session.run_context().state.world.conversation.partner  # type: ignore[union-attr]
    secrets = [
        session.run_context().content.secrets[secret.id].text
        for secret in session.run_context().state.world.secrets.values()
        if secret.holder == partner
    ]

    submit_verb(session, "say", text="Where were you last night?")

    prompt = "\n".join(
        message.content
        for call in mock.calls
        if call.schema_name == "ConversationTurn"
        for message in call.messages
    )
    assert all(text not in prompt for text in secrets)


def test_debrief_after_the_deadline_names_the_culprit() -> None:
    """Once a run started over HTTP passes the deadline, the debrief is served and the culprit's block says so."""
    with TestClient(create_app(Settings(token=TOKEN))) as client:
        run_id = client.post(
            "/v1/runs", json={"seed": SEED, "player_name": "Ash"}, headers=AUTH
        ).json()["run_id"]
        while client.get(f"/v1/runs/{run_id}", headers=AUTH).json()["status"] != "active":
            pass
        ctx = client.app.state.manager.sessions[run_id].run_context()  # type: ignore[attr-defined]
        while not ctx.runtime.ended:
            asyncio.run(advance(ctx, max(15, ctx.state.world.deadline_t - ctx.state.world.t)))

        manifest = client.get(f"/v1/runs/{run_id}/debrief", headers=AUTH)
        personnel = client.get(f"/v1/runs/{run_id}/debrief/sections/personnel", headers=AUTH).json()

    culprit = ctx.truth.roles["culprit"]
    assert manifest.status_code == 200
    assert "culprit" in next(
        block["prose"] for block in personnel["blocks"] if block["portrait_ids"] == [culprit]
    )
