"""Settings for the backend process: version constants, file locations and the chosen LLM provider.

Values come from `HA_*` environment variables. The bearer token that the Unity client must send
comes from `HA_TOKEN` and is never passed on the command line, where other processes could read it.
"""

import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROTOCOL = 1
VERSION = "0.1.0"
LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 47613
LLAMA_NAME = "llama-server.exe" if sys.platform == "win32" else "llama-server"


def app_root() -> Path:
    """Returns the folder that holds `content/`, `schemas/` and `models/`.

    That is the folder of the packaged executable in a shipped build, otherwise the repo root.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def packaged_llama() -> Path | None:
    """Returns the llama-server binary shipped beside the packaged executable, or None when running from source."""
    binary = app_root() / LLAMA_NAME
    return binary if getattr(sys, "frozen", False) and binary.exists() else None


REPO_ROOT = app_root()


class ProtocolSettings(BaseModel):
    """Timing and size limits of the client-server protocol (docs/08 §1 rule 9).

    Routes read these values instead of hardcoding numbers. `replay_buffer` is how many recent
    messages a session keeps so a reconnecting client can catch up; `delta_limit_bytes` caps the
    size of one view update before the client is told to refetch the whole view.
    """

    ping_interval_s: float = 15.0
    silence_timeout_s: float = 40.0
    replay_buffer: int = 1024
    delta_limit_bytes: int = 64 * 1024


class Settings(BaseSettings):
    """Backend settings read from `HA_*` environment variables.

    `provider` chooses how NPCs think: `none` uses rule-based behaviour only, `remote` calls the
    player's OpenAI-compatible endpoint (API key from `HA_REMOTE_KEY`, never logged), and `local`
    starts llama-server on a model file (GGUF) packaged with the game.
    """

    model_config = SettingsConfigDict(env_prefix="HA_", frozen=True)

    token: str = Field(min_length=16)
    dev: bool = False
    port: int = DEFAULT_PORT
    content_dir: Path = REPO_ROOT / "content"
    data_dir: Path | None = None
    models_dir: Path = REPO_ROOT / "models"
    llama_binary: Path | None = Field(default_factory=packaged_llama)
    hardware_tier: Literal["min", "rec", "dev"] = "min"
    provider: Literal["none", "remote", "local"] = "none"
    local_model_id: str | None = None
    remote_base_url: str | None = None
    remote_model: str | None = None
    remote_key: str | None = Field(default=None, repr=False)
    protocol: ProtocolSettings = ProtocolSettings()


class RunProvider(BaseModel):
    """The kind of model a run is played with and its display name, shown on the continue screen (docs/08 §9)."""

    kind: Literal["none", "remote", "local"] = "none"
    model_label: str | None = None


class SavedProvider(BaseModel):
    """The player's provider choice as stored in `{data_dir}/provider.json` (docs/08 §9).

    This file is the only place the remote API key is ever written to disk.
    """

    kind: Literal["none", "remote", "local"]
    local_model_id: str | None = None
    remote_base_url: str | None = None
    remote_model: str | None = None
    api_key: str | None = Field(default=None, repr=False)
            
