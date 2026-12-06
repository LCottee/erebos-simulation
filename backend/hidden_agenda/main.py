"""Starts the backend HTTP server: `python -m hidden_agenda.main [--dev]` (docs/07 §7, docs/08 §1).

The Unity client launches this process and talks to it on 127.0.0.1 only. The API token comes
from the `HA_TOKEN` environment variable, never from the command line. With `--parent-pid` the
server shuts down when the client process exits, so an orphaned backend never keeps holding the
GPU. A lock file in the data folder stops a second backend from using the same save folder.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

import uvicorn

from hidden_agenda.api.app import create_app
from hidden_agenda.api.settings import LOOPBACK, Settings

PARENT_POLL_INTERVAL_S = 2.0
LOCK_FILE_NAME = "backend.lock"
EXIT_CODE_LOCKED = 3


def process_alive(pid: int) -> bool:
    """Checks whether a process with this id still exists."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def take_lock(data_dir: Path) -> Path | None:
    """Writes this process's id into the data folder's lock file and returns the lock file path.

    Returns None if the lock file names another process that is still running. A lock left by a
    process that has exited is taken over.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    lock_path = data_dir / LOCK_FILE_NAME
    if lock_path.exists():
        holder_pid = lock_path.read_text(encoding="utf-8").strip()
        if holder_pid.isdigit() and process_alive(int(holder_pid)):
            return None
    lock_path.write_text(str(os.getpid()), encoding="utf-8")
    return lock_path


async def serve(server: uvicorn.Server, parent_pid: int | None) -> None:
    """Runs the server until it stops, asking it to exit once the parent process has gone.

    Args:
        server: The configured uvicorn server.
        parent_pid: The launching client's process id, or None to run until stopped.
    """

    async def watch_parent() -> None:
        while parent_pid is not None and process_alive(parent_pid):
            await asyncio.sleep(PARENT_POLL_INTERVAL_S)
        if parent_pid is not None:
            server.should_exit = True

    watcher = asyncio.create_task(watch_parent())
    await server.serve()
    watcher.cancel()


def main() -> None:
    """Parses flags, reads `HA_TOKEN` from the environment and serves the API on loopback.

    Exits with code 3 if another running backend holds the data folder's lock.
    """
    parser = argparse.ArgumentParser(description="Hidden Agenda backend")
    parser.add_argument("--dev", action="store_true", help="mount the dev routes")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--models-dir", type=Path, default=None)
    parser.add_argument("--parent-pid", type=int, default=None)
    args = parser.parse_args()
    overrides: dict[str, object] = {"dev": args.dev}
    for setting_name in ("port", "data_dir", "models_dir"):
        if getattr(args, setting_name) is not None:
            overrides[setting_name] = getattr(args, setting_name)
    settings = Settings().model_copy(update=overrides)
    lock_path = take_lock(settings.data_dir) if settings.data_dir is not None else None
    if settings.data_dir is not None and lock_path is None:
        print("Another backend is using this data folder.", file=sys.stderr)
        sys.exit(EXIT_CODE_LOCKED)
    app = create_app(settings)
    server = uvicorn.Server(uvicorn.Config(app, host=LOOPBACK, port=settings.port))
    app.state.server = server
    try:
        asyncio.run(serve(server, args.parent_pid))
    finally:
        if lock_path is not None:
            lock_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
