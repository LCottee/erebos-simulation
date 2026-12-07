"""Stores provider choices in JSON and the remote key in the operating-system credential store."""

import logging
import os
from pathlib import Path

import keyring
from keyring.errors import KeyringError

from hidden_agenda.api.dto.system import ProviderPublic
from hidden_agenda.api.settings import RunProvider, SavedProvider, Settings
from hidden_agenda.llm.manifest import load_manifest

PROVIDER_FILE = "provider.json"
OWNER_ONLY = 0o600
KEYRING_SERVICE = "Hidden Agenda"
KEYRING_ACCOUNT = "remote-provider"
LOG = logging.getLogger(__name__)


class ProviderCredentialError(Exception):
    """Raised when the operating system refuses to store a provider key."""


def read_credential() -> str | None:
    """Reads the remote provider key from the OS credential store."""
    return keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)


def write_credential(key: str) -> None:
    """Writes the remote provider key to the OS credential store."""
    keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, key)


def delete_credential() -> None:
    """Deletes the remote provider key when it exists."""
    if keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT) is not None:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_ACCOUNT)


def load_saved(data_dir: Path | None) -> SavedProvider | None:
    """Returns the saved provider choice, or None if nothing has been saved."""
    path = data_dir / PROVIDER_FILE if data_dir is not None else None
    if path is None or not path.exists():
        return None
    saved = SavedProvider.model_validate_json(path.read_text(encoding="utf-8"))
    if saved.kind != "remote":
        return saved
    disk_key = saved.api_key
    try:
        key = read_credential()
        if key is None and disk_key is not None:
            key = disk_key
            write_credential(disk_key)
            saved_without_key = saved.model_copy(update={"api_key": None})
            path.write_text(saved_without_key.model_dump_json(), encoding="utf-8")
    except KeyringError:
        LOG.warning("The operating-system credential store is unavailable.")
        key = None
    return saved.model_copy(update={"api_key": key})


def save_provider(data_dir: Path | None, saved: SavedProvider) -> None:
    """Writes the provider choice with owner-only file permissions. Does nothing without a data directory."""
    if data_dir is None:
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        if saved.kind == "remote" and saved.api_key is not None:
            write_credential(saved.api_key)
        else:
            delete_credential()
    except KeyringError as error:
        raise ProviderCredentialError("credential store failed") from error
    path = data_dir / PROVIDER_FILE
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, OWNER_ONLY)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(saved.model_copy(update={"api_key": None}).model_dump_json())
    path.chmod(OWNER_ONLY)


def with_saved_provider(settings: Settings, saved: SavedProvider) -> Settings:
    """Returns a copy of the settings with the saved provider choice replacing the one from the environment."""
    return settings.model_copy(
        update={
            "provider": saved.kind, "local_model_id": saved.local_model_id, "remote_base_url": saved.remote_base_url,
            "remote_model": saved.remote_model, "remote_key": saved.api_key,
        }
    )  # fmt: skip


def public_provider(settings: Settings) -> ProviderPublic:
    """Returns what the client may see of the active provider choice: never the key, only whether one is saved."""
    return ProviderPublic(
        kind="remote" if settings.provider == "remote" else "local",
        local_model_id=settings.local_model_id, remote_base_url=settings.remote_base_url,
        remote_model=settings.remote_model, key_saved=settings.remote_key is not None,
    )  # fmt: skip


def run_provider(settings: Settings) -> RunProvider:
    """Returns the provider kind with a readable model name, using the manifest label for a packaged model."""
    if settings.provider == "remote":
        return RunProvider(kind="remote", model_label=settings.remote_model)
    if settings.provider == "local":
        labels = {entry.model_id: entry.label for entry in load_manifest(settings.models_dir).models}
        return RunProvider(
            kind="local",
            model_label=labels.get(settings.local_model_id or "", settings.local_model_id),
        )
    return RunProvider()
