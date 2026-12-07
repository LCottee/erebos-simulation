"""Records a short live-model run and its player commands for offline cassette replay."""

import argparse
import asyncio
import hashlib
import json
import secrets
from pathlib import Path

import httpx

from hidden_agenda.api.dto.commands import Command, CommandParams
from hidden_agenda.api.providers import build_llm
from hidden_agenda.api.session import RunSession
from hidden_agenda.api.settings import PROTOCOL, REPO_ROOT, ProtocolSettings, Settings
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.llm.cassette import save_cassette
from hidden_agenda.runtime.player import player_options

SEED = 3
PLAYER_NAME = "Ash"
PLAYER_TEXT = "Where were you last night?"


def event_hash(session: RunSession) -> str:
    """Returns the SHA-256 hash of the run's ordered event log."""
    digest = hashlib.sha256()
    for event in session.run_context().events:
        digest.update(event.model_dump_json().encode())
    return digest.hexdigest()


async def submit_verb(session: RunSession, verb: str, command_index: int, text: str | None = None) -> Command:
    """Submits the first current affordance for one verb and returns the command."""
    options = player_options(session.run_context())
    option = next(
        (candidate for candidate in options if candidate.option.def_id == verb),
        None,
    )
    if option is None:
        offered = ", ".join(candidate.option.def_id for candidate in options)
        raise RuntimeError(f"No {verb} option is offered; available: {offered}")
    command = Command(
        client_cmd_id=f"cassette-{command_index}",
        affordance_id=option.affordance_id,
        params=CommandParams(text=text),
    )
    await session.submit(command)
    if session.task is not None:
        await session.task
    return command


async def record(output: Path) -> None:
    """Runs the fixed live sequence and writes its cassette and replay sidecar."""
    bundle = load_content(REPO_ROOT / "content")
    settings = Settings(token=secrets.token_hex(16))
    async with httpx.AsyncClient(timeout=None) as client:
        setup = await asyncio.to_thread(
            build_llm,
            settings,
            bundle,
            client,
            lambda _status, _detail: None,
        )
        if setup.gateway is None or setup.server is None:
            raise SystemExit("HA_PROVIDER must be local for cassette recording")
        await setup.server.start(bundle.tuning.latency.llama_ready_timeout_s)
        session = RunSession(
            "run:cassette-seed3",
            SEED,
            PLAYER_NAME,
            ProtocolSettings(),
            setup.gateway,
        )
        try:
            await session.generate(bundle, None)
            commands = [
                await submit_verb(session, "converse", 0),
                await submit_verb(session, "say", 1, PLAYER_TEXT),
                await submit_verb(session, "end_conversation", 2),
            ]
            for index in range(6):
                available = {option.option.def_id for option in player_options(session.run_context())}
                verb = (
                    "wait" if "wait" in available else "pass_turn" if "pass_turn" in available else "end_conversation"
                )
                commands.append(await submit_verb(session, verb, index + 3))
            assert session.gateway is not None
            save_cassette(session.gateway.cassette.records, output)
            output.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "seed": SEED,
                        "player_name": PLAYER_NAME,
                        "protocol": PROTOCOL,
                        "model_id": settings.local_model_id,
                        "commands": [command.model_dump(mode="json") for command in commands],
                        "event_hash": event_hash(session),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        finally:
            await setup.server.stop()


def main() -> None:
    """Parses the output path and records one cassette."""
    parser = argparse.ArgumentParser(description="Record a short live Hidden Agenda cassette")
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        default=Path("tests/fixtures/cassettes/seed3_short.jsonl"),
    )
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(record(args.output))


if __name__ == "__main__":
    main()
