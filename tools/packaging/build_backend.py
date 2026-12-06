"""Packages the Python backend as a standalone folder for Unity's `StreamingAssets/backend/` (docs/07 §7, docs/09 §8).

PyInstaller bundles the backend and its Python runtime into one executable, so players need no
Python install. Run it with the backend's virtual environment, on the operating system you are
building for:

    backend/.venv/bin/python tools/packaging/build_backend.py --llama-binary /path/to/llama-server

The result is `dist/hidden-agenda-backend/`: the executable, `content/`, `schemas/`,
`models/` (the model manifest plus every listed GGUF model file that is present) and `llama-server`.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
BUILD_NAME = "hidden-agenda-backend"
MANIFEST_NAME = "manifest.json"
LLAMA_NAME = "llama-server.exe" if sys.platform == "win32" else "llama-server"


def copy_models(models_dir: Path, target: Path) -> list[str]:
    """Copies the model manifest and every GGUF model file it lists into `target`.

    If there is no manifest, writes an empty one instead.

    Returns:
        The file names listed in the manifest that were not found in `models_dir`.
    """
    target.mkdir(parents=True, exist_ok=True)
    manifest_path = models_dir / MANIFEST_NAME
    if not manifest_path.exists():
        (target / MANIFEST_NAME).write_text(
            json.dumps({"models": []}), encoding="utf-8"
        )
        return []
    shutil.copy2(manifest_path, target / MANIFEST_NAME)
    listed = [
        entry["filename"]
        for entry in json.loads(manifest_path.read_text(encoding="utf-8"))["models"]
    ]
    for name in [name for name in listed if (models_dir / name).exists()]:
        shutil.copy2(models_dir / name, target / name)
    return [name for name in listed if not (models_dir / name).exists()]


def copy_llama_runtime(binary: Path, target: Path) -> None:
    """Copy llama-server and its sibling DLLs from a Windows release folder."""
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary, target / LLAMA_NAME)
    if sys.platform != "win32":
        return
    for dependency in sorted(binary.parent.glob("*.dll")):
        shutil.copy2(dependency, target / dependency.name)
    for licence in sorted(binary.parent.glob("LICENSE*")):
        shutil.copy2(licence, target / licence.name)


def main() -> None:
    """Runs PyInstaller, then copies `content/`, `schemas/`, the models and `llama-server` beside the
    executable, printing a warning for anything missing.
    """
    parser = argparse.ArgumentParser(description="Package the Hidden Agenda backend")
    parser.add_argument(
        "--llama-binary", type=Path, default=None, help="llama-server for the target OS"
    )
    parser.add_argument("--models-dir", type=Path, default=REPO_ROOT / "models")
    parser.add_argument("--dist", type=Path, default=REPO_ROOT / "dist")
    args = parser.parse_args()
    work_dir = REPO_ROOT / "build" / "pyinstaller"
    command = [
        sys.executable, "-m", "PyInstaller", str(SCRIPT_DIR / "backend.spec"), "--noconfirm",
        "--distpath", str(args.dist), "--workpath", str(work_dir),
    ]  # fmt: skip
    subprocess.run(command, check=True)
    build_dir = args.dist / BUILD_NAME
    for folder in ("content", "schemas"):
        shutil.rmtree(build_dir / folder, ignore_errors=True)
        shutil.copytree(REPO_ROOT / folder, build_dir / folder)
    missing = copy_models(args.models_dir, build_dir / "models")
    if args.llama_binary is not None:
        copy_llama_runtime(args.llama_binary, build_dir)
    print(f"Built {build_dir}")
    for name in missing:
        print(
            f"warning: {name} is in the manifest but not in {args.models_dir}",
            file=sys.stderr,
        )
    if args.llama_binary is None:
        print(
            "warning: no --llama-binary; only remote or rules-only play will work",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
