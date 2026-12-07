"""Tests the LLM provider settings routes.

A new remote endpoint is saved only after a test call succeeds, the API key is saved privately and never
returned, and a broken local model stops new runs from starting.
"""

import json
import os
import stat
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from hidden_agenda.api import credentials
from hidden_agenda.api.app import create_app
from hidden_agenda.api.credentials import PROVIDER_FILE
from hidden_agenda.api.settings import Settings

TOKEN = "t" * 32
AUTH = {"Authorization": f"Bearer {TOKEN}"}
KEY = "sk-secret-key-0123456789"
REMOTE = {
    "kind": "remote",
    "remote_base_url": "https://llm.example.com/v1",
    "remote_model": "m",
    "api_key": KEY,
}


@pytest.fixture(autouse=True)
def credential_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keeps provider-key tests off the machine credential store."""
    stored: dict[tuple[str, str], str] = {}
    key = (credentials.KEYRING_SERVICE, credentials.KEYRING_ACCOUNT)
    monkeypatch.setattr(credentials, "read_credential", lambda: stored.get(key))
    monkeypatch.setattr(credentials, "write_credential", lambda value: stored.__setitem__(key, value))
    monkeypatch.setattr(credentials, "delete_credential", lambda: stored.pop(key, None))


def endpoint(content: str) -> httpx.MockTransport:
    """Returns a fake remote endpoint that always answers with the given message content."""

    def reply(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {}})

    return httpx.MockTransport(reply)


def test_a_test_call_with_invalid_json_is_rejected_and_the_provider_is_unchanged(
    tmp_path: Path,
) -> None:
    """If the test call to a new endpoint returns invalid JSON, the settings are rejected and nothing is saved."""
    app = create_app(Settings(token=TOKEN, data_dir=tmp_path), endpoint("not json"))
    with TestClient(app) as client:
        before = client.get("/v1/system/provider", headers=AUTH).json()
        response = client.put("/v1/system/provider", headers=AUTH, json=REMOTE)
        after = client.get("/v1/system/provider", headers=AUTH).json()

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "provider_rejected"
    assert after == before
    assert not (tmp_path / PROVIDER_FILE).exists()


def test_a_good_test_call_saves_the_key_privately_and_never_returns_it(tmp_path: Path) -> None:
    """A successful test call saves the key to an owner-only file, and no response ever contains the key."""
    app = create_app(Settings(token=TOKEN, data_dir=tmp_path), endpoint(json.dumps({"ok": True})))
    with TestClient(app) as client:
        response = client.put("/v1/system/provider", headers=AUTH, json=REMOTE)
        bodies = [
            response.text,
            client.get("/v1/system/provider", headers=AUTH).text,
            client.get("/v1/health", headers=AUTH).text,
        ]
        gateway = app.state.manager.gateway

    saved = tmp_path / PROVIDER_FILE
    assert response.status_code == 200
    assert response.json()["key_saved"] is True
    assert response.json()["remote_model"] == "m"
    assert all(KEY not in body for body in bodies)
    if os.name != "nt":
        assert stat.S_IMODE(saved.stat().st_mode) == 0o600
    assert json.loads(saved.read_text())["api_key"] is None
    assert gateway is not None


def test_shutdown_requests_clean_uvicorn_exit(tmp_path: Path) -> None:
    """The shutdown route asks Uvicorn to exit instead of killing the process."""

    class Server:
        should_exit = False

    app = create_app(Settings(token=TOKEN, data_dir=tmp_path))
    with TestClient(app) as client:
        app.state.server = Server()
        response = client.post("/v1/system/shutdown", headers=AUTH)

    assert response.status_code == 202
    assert app.state.server.should_exit is True


def test_the_saved_provider_is_loaded_at_boot_and_an_omitted_key_is_kept(tmp_path: Path) -> None:
    """Saved settings load at startup, and an update without a key keeps the saved key."""
    transport = endpoint(json.dumps({"ok": True}))
    with TestClient(create_app(Settings(token=TOKEN, data_dir=tmp_path), transport)) as client:
        client.put("/v1/system/provider", headers=AUTH, json=REMOTE)
    with TestClient(create_app(Settings(token=TOKEN, data_dir=tmp_path), transport)) as client:
        booted = client.get("/v1/system/provider", headers=AUTH).json()
        response = client.put(
            "/v1/system/provider",
            headers=AUTH,
            json={**REMOTE, "api_key": None, "remote_model": "n"},
        )

    assert booted["remote_model"] == "m"
    assert booted["key_saved"] is True
    assert response.json()["key_saved"] is True
    assert json.loads((tmp_path / PROVIDER_FILE).read_text())["api_key"] is None


def test_a_local_model_not_in_the_manifest_is_rejected(tmp_path: Path) -> None:
    """Choosing a local model the manifest does not list is rejected."""
    with TestClient(create_app(Settings(token=TOKEN, data_dir=tmp_path, models_dir=tmp_path))) as client:
        response = client.put("/v1/system/provider", headers=AUTH, json={"kind": "local", "local_model_id": "nope"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "provider_rejected"


def test_a_broken_local_model_refuses_new_runs(tmp_path: Path) -> None:
    """A local model file that fails its check shows as an error in health and new runs are refused."""
    (tmp_path / "bad.gguf").write_bytes(b"not the weights")
    entry = {
        "model_id": "bad", "label": "Bad", "filename": "bad.gguf", "size_bytes": 15,
        "sha256": "0" * 64, "min_vram_gb": 12, "licence": "test",
    }  # fmt: skip
    (tmp_path / "manifest.json").write_text(json.dumps({"models": [entry]}))
    settings = Settings(
        token=TOKEN,
        models_dir=tmp_path,
        provider="local",
        local_model_id="bad",
        llama_binary=tmp_path / "llama-server",
    )
    with TestClient(create_app(settings)) as client:
        health = client.get("/v1/health", headers=AUTH).json()
        response = client.post("/v1/runs", headers=AUTH, json={"seed": 1, "player_name": "Ash"})

    assert health["llama"]["status"] == "error"
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_unavailable"
