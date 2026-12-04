"""Writes sample data files that the Unity client is developed and tested against.

The files are the player's starting view, the stream of server messages from a short scripted
session, and the player's view after it.

Usage:
    python -m hidden_agenda.tools.export_fixture [--seed 3] [--out ../fixtures/client]

NPC model calls are answered by a mock provider with fixed replies, so the files are the same on
every machine with the same content.
"""

import argparse
import asyncio
import json
from pathlib import Path

from hidden_agenda.api.dto.commands import Command, CommandParams
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import REPO_ROOT, ProtocolSettings
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.llm.cassette import Cassette
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import LlmRequest
from hidden_agenda.llm.providers.mock import MockProvider
from hidden_agenda.runtime.player import player_options

PLAYER_SCRIPT: list[tuple[str, str | None]] = [
    ("converse", None),
    ("say", "Morning. Where were you last night?"),
    ("say", "Did you see anyone near Lab B?"),
    ("end_conversation", None),
    ("wait", None),
]


def strategist(request: LlmRequest) -> str:
    """Returns the same NPC strategic decision (thought, intention and option "A") for every request."""
    return json.dumps(
        {"thought": "Keep my head down.", "intention": "Stay on shift.", "choice": "A"}
    )


def talker(request: LlmRequest) -> str:
    """Returns the same NPC conversation reply for every request."""
    return json.dumps({"emotion": "frown", "say": "I was in my bunk. Ask the duty log."})


async def export_fixtures(seed: int, out: Path) -> None:
    """Plays `PLAYER_SCRIPT` and writes `player_view_start.json`, `stream.jsonl` and `player_view_end.json`.

    Script steps whose action is not currently available to the player are skipped.

    Args:
        seed: The run seed.
        out: The folder to write the files into; created if missing.
    """
    content = load_content(REPO_ROOT / "content")
    mock = MockProvider(responders={"StrategicDecision": strategist, "ConversationTurn": talker})
    gateway = Gateway(mock, Cassette(), "mock", content.llm.repair_message, parallel=2)
    session = RunSession("run:fixture", seed, "Ash", ProtocolSettings(), gateway)
    await session.generate(content, None)
    out.mkdir(parents=True, exist_ok=True)
    (out / "player_view_start.json").write_text(session.view().model_dump_json(indent=2))
    first_message_index = len(session.buffer)
    for step_index, (def_id, text) in enumerate(PLAYER_SCRIPT):
        option = next(
            (
                candidate
                for candidate in player_options(session.run_context())
                if candidate.option.def_id == def_id
            ),
            None,
        )
        if option is None:
            continue
        command = Command(
            client_cmd_id=f"fx{step_index}",
            affordance_id=option.affordance_id,
            params=CommandParams(text=text),
        )
        await session.submit(command)
        if session.task is not None:
            await session.task
    lines = [envelope.model_dump_json() for envelope in list(session.buffer)[first_message_index:]]
    (out / "stream.jsonl").write_text("\n".join(lines) + "\n")
    (out / "player_view_end.json").write_text(session.view().model_dump_json(indent=2))


def main() -> None:
    """Parses `--seed` and `--out` and writes the fixture files."""
    parser = argparse.ArgumentParser(description="Export Unity client fixtures")
    parser.add_argument("--seed", type=int, default=3)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "fixtures" / "client")
    args = parser.parse_args()
    asyncio.run(export_fixtures(args.seed, args.out))


if __name__ == "__main__":
    main()
