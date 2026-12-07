"""Plays the game in a terminal, for text-only playtests.

It drives the same `RunSession` code the HTTP API uses, but calls it directly instead of over HTTP.

Usage:
    python -m hidden_agenda.tools.play --seed 5 --name Ash

The provider comes from the same `HA_*` variables as the backend (`HA_PROVIDER=remote` with
`HA_REMOTE_BASE_URL`, `HA_REMOTE_MODEL`, `HA_REMOTE_KEY`; or `HA_PROVIDER=local` with
`HA_LLAMA_BINARY` and `HA_LOCAL_MODEL_ID`). Without a provider, NPCs run on rules only.
"""

import argparse
import asyncio
import secrets
import sys
from pathlib import Path

import httpx

from hidden_agenda.api.dto.commands import Command, CommandParams
from hidden_agenda.api.dto.player import DialogueLine, Envelope, LogLine, PlayerView
from hidden_agenda.api.providers import build_llm
from hidden_agenda.api.session import ApiError, RunSession
from hidden_agenda.api.settings import REPO_ROOT, ProtocolSettings, Settings
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.debrief.report import build_sections
from hidden_agenda.runtime.player import player_options
from hidden_agenda.scenario.draft import clock_text

SEED_BITS = 31
QUIT_WORDS = {"q", "quit", "exit"}


def show_view(view: PlayerView, names: dict[str, str]) -> None:
    """Prints the clock, the player's room, who else is there, and the numbered list of available actions.

    Args:
        view: The player's current view.
        names: Display names keyed by actor or location id.
    """
    player = view.me
    present = [
        names.get(occupant.actor_id, occupant.actor_id)
        for occupant in view.occupancy
        if occupant.location == player.location and occupant.live
    ]
    print(f"\n[{clock_text(view.clock.t)}] {names.get(player.location, player.location)} — mode {view.mode}")
    if present:
        print("  here: " + ", ".join(present))
    if view.conversation is not None:
        print(f"  talking to {view.conversation.partner_name} ({view.conversation.partner_patience})")
    for number, option in enumerate(view.affordances, 1):
        text_marker = " [text]" if option.params else ""
        print(f"  {number:>2}. {option.label} ({option.cost.minutes or 0} min){text_marker}")


def show_envelope(envelope: Envelope, names: dict[str, str]) -> None:
    """Prints one player-visible server envelope.

    Prints one streamed server message: an NPC's speech as it streams, a finished line, a time-skip
    log line, or the end of the run. Other message types are ignored.
    """
    payload = envelope.payload
    if envelope.type == "dialogue.token" and hasattr(payload, "token"):
        print(payload.token, end="", flush=True)
    elif envelope.type == "dialogue.line" and isinstance(payload, DialogueLine):
        print(f"\n  {names.get(payload.speaker_id, payload.speaker_id)}: {payload.text}")
    elif envelope.type == "timelapse.line" and isinstance(payload, LogLine):
        print(f"  {clock_text(payload.t)} {payload.text}")
    elif envelope.type == "run.ended":
        print("\n=== The relief aircraft has landed. ===")


async def drain(queue: asyncio.Queue[Envelope], names: dict[str, str]) -> None:
    """Prints messages from the session's queue as they arrive, until the task is cancelled."""
    while True:
        show_envelope(await queue.get(), names)


def print_debrief(session: RunSession) -> None:
    """Prints every section of the end-of-run debrief, with each story thread's timeline and outcomes."""
    for section in build_sections(session.run_context(), session.notes.text, session.notes.board).values():
        print(f"\n## {section.title}")
        for block in section.blocks:
            print(f"- {block.title}: {block.prose}")
            for entry in block.timeline:
                print(f"    {clock_text(entry.t)} {entry.text}")
            for mark in block.outcome_marks:
                print(f"    [{'x' if mark.status == 'succeeded' else ' '}] {mark.text}")


async def turn(session: RunSession, view: PlayerView, choice: str, command_number: int) -> None:
    """Submits the action the player picked by number and waits for it to finish.

    Asks for a line of text first if the action takes one. A rejected command prints the error.

    Args:
        session: The running game session.
        view: The view the numbered list was printed from.
        choice: The number the player typed, starting at 1.
        command_number: A counter used to make each command id unique.
    """
    option = view.affordances[int(choice) - 1]
    text = input("  say> ") if option.params else None
    command = Command(
        client_cmd_id=f"cmd{command_number}",
        affordance_id=option.id,
        params=CommandParams(text=text),
    )
    try:
        await session.submit(command)
    except ApiError as error:
        print(f"  ! {error.message}")
        return
    if session.task is not None:
        await session.task


async def play(seed: int, name: str, content_dir: Path) -> None:
    """Runs an interactive terminal game.

    Runs one game in the terminal until the run ends or the player quits, then prints the debrief
    if the run ended.

    Args:
        seed: The run seed.
        name: The player character's name.
        content_dir: The `content/` folder to load.
    """
    content = load_content(content_dir)
    settings = Settings(token=secrets.token_hex(16))
    async with httpx.AsyncClient(timeout=None) as client:
        llm_setup = await asyncio.to_thread(
            build_llm,
            settings,
            content,
            client,
            lambda status, detail: print(f"[model {status}] {detail or ''}"),
        )
        if llm_setup.server is not None:
            await llm_setup.server.start(content.tuning.latency.llama_ready_timeout_s)
        session = RunSession("run:terminal", seed, name, ProtocolSettings(), llm_setup.gateway)
        await session.generate(content, None)
        if session.ctx is None:
            print("The station log could not be compiled.")
            return
        world = session.ctx.state.world
        names = {actor.id: actor.name for actor in world.actors.values()} | {
            location.id: location.name for location in world.locations.values()
        }
        queue: asyncio.Queue[Envelope] = asyncio.Queue()
        session.subscribers.append(queue)
        printer = asyncio.create_task(drain(queue, names))
        print(f"Seed {seed}. Provider: {settings.provider}. Type a number, or q to quit.")
        command_count = 0
        while session.status == "active":
            view = session.view()
            show_view(view, names)
            choice = (await asyncio.to_thread(input, "> ")).strip().lower()
            if choice in QUIT_WORDS:
                break
            if choice.isdigit() and 1 <= int(choice) <= len(player_options(session.run_context())):
                command_count += 1
                await turn(session, view, choice, command_count)
        printer.cancel()
        if session.ctx.runtime.ended:
            print_debrief(session)
        if llm_setup.server is not None:
            await llm_setup.server.stop()


def main() -> None:
    """Parses flags and starts a terminal game, using a random seed if `--seed` is not given."""
    parser = argparse.ArgumentParser(description="Hidden Agenda text client")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--name", default="Comms")
    parser.add_argument("--content", type=Path, default=REPO_ROOT / "content")
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else secrets.randbits(SEED_BITS)
    try:
        asyncio.run(play(seed, args.name, args.content))
    except (KeyboardInterrupt, EOFError):
        sys.exit(0)


if __name__ == "__main__":
    main()
