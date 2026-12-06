"""Replays the committed live-model cassette without network or GPU access."""

import asyncio
import json
from pathlib import Path

import pytest

from hidden_agenda.api.dto.commands import Command
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import ProtocolSettings
from hidden_agenda.llm.cassette import Cassette, load_cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.tools.record_cassette import event_hash
from tests.builders import content

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "cassettes" / "seed3_short.jsonl"
SIDECAR = FIXTURE.with_suffix(".json")


@pytest.mark.skipif(not FIXTURE.exists(), reason="live cassette has not been recorded")
def test_short_live_run_replays_exactly() -> None:
    """The replay follows the committed commands and reproduces the live event hash."""
    sidecar = json.loads(SIDECAR.read_text(encoding="utf-8"))
    gateway = Gateway(
        None,
        Cassette(load_cassette(FIXTURE), replay=True),
        sidecar["model_id"],
        content().llm.repair_message,
        parallel=2,
    )
    session = RunSession(
        "run:replay",
        sidecar["seed"],
        sidecar["player_name"],
        ProtocolSettings(),
        gateway,
    )

    async def replay() -> None:
        await session.generate(content(), None)
        for raw in sidecar["commands"]:
            await session.submit(Command.model_validate(raw))
            if session.task is not None:
                await session.task

    asyncio.run(replay())

    assert event_hash(session) == sidecar["event_hash"]
