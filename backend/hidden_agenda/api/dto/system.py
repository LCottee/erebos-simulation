"""System response and request bodies: health, the packaged model list and the LLM provider choice (docs/08 §9)."""

from typing import Literal

from pydantic import BaseModel


class LlamaStatus(BaseModel):
    """The status of the llama-server process that runs the packaged local model."""

    status: Literal["missing", "loading", "ready", "error"]
    model_id: str | None
    error: str | None


class Health(BaseModel):
    """Response body of `GET /v1/health`: protocol version, whether the backend is ready, and the local model status."""

    protocol: int
    status: Literal["starting", "ready"]
    version: str
    llama: LlamaStatus


class ModelSpec(BaseModel):
    """One packaged model from `models/manifest.json`.

    `matches` says whether the file on disk has the expected checksum.
    """

    model_id: str
    label: str
    filename: str
    sha256: str
    size_bytes: int
    matches: bool
    min_vram_gb: int


class ModelInventory(BaseModel):
    """Response body of `GET /v1/system/models`: the packaged models and how many bytes of them are on disk."""

    models: list[ModelSpec]
    bytes_on_disk: int


class ProviderPublic(BaseModel):
    """The active LLM provider as the client may see it.

    `key_saved` says whether an API key is stored; the key itself is never sent.
    """

    kind: Literal["local", "remote"]
    local_model_id: str | None
    remote_base_url: str | None
    remote_model: str | None
    key_saved: bool


class ProviderUpdate(BaseModel):
    """Request body of `PUT /v1/system/provider`. The API key can be set here but is never sent back."""

    kind: Literal["local", "remote"]
    local_model_id: str | None = None
    remote_base_url: str | None = None
    remote_model: str | None = None
    api_key: str | None = None
    
