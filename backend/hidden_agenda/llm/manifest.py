"""Reads the list of model files shipped with the game and verifies them at startup (D-26, docs/09 §8).

`models/manifest.json` is the allowlist: only model files listed there, with a matching size
and SHA-256 checksum, may be loaded by the local llama-server.
"""

import hashlib
from pathlib import Path

from hidden_agenda.llm.models import ModelCheck, ModelManifest

MANIFEST_NAME = "manifest.json"
READ_CHUNK_BYTES = 1 << 20


def load_manifest(models_dir: Path) -> ModelManifest:
    """Reads `manifest.json` from the models directory; a missing file means no models are allowed."""
    path = models_dir / MANIFEST_NAME
    if not path.exists():
        return ModelManifest(models=[])
    return ModelManifest.model_validate_json(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    """Returns a file's SHA-256 hex digest, read in 1 MiB chunks so a multi-gigabyte model never sits in memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(READ_CHUNK_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def check_models(models_dir: Path, manifest: ModelManifest) -> list[ModelCheck]:
    """Checks every listed model file: present directly in `models_dir`, with the listed size and SHA-256."""
    checks: list[ModelCheck] = []
    for entry in manifest.models:
        path = models_dir / entry.filename
        present = path.is_file() and path.parent.resolve() == models_dir.resolve()
        matches = (
            present
            and path.stat().st_size == entry.size_bytes
            and file_sha256(path) == entry.sha256
        )
        checks.append(ModelCheck(entry=entry, present=present, matches=matches))
    return checks
        
