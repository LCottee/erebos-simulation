"""Tests the HTTP API at boot: bearer-token auth, error bodies, protocol checks, dev routes and packaging.

Developer-only routes exist only when the server is started with `--dev`. The committed JSON schemas
must match the current DTOs.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hidden_agenda.api.app import create_app
from hidden_agenda.api.settings import LLAMA_NAME, Settings, app_root, packaged_llama
from hidden_agenda.tools.export_schemas import SCHEMA_DIR, stale_files

TOKEN = "t" * 32


def client(dev: bool = False) -> TestClient:
    """Builds a test client for the API app, with developer routes when `dev` is true."""
    return TestClient(create_app(Settings(token=TOKEN, dev=dev)))


def test_health_needs_the_token() -> None:
    """A health request without the bearer token gets a 401 with the standard error body."""
    response = client().get("/v1/health")

    assert response.status_code == 401
    assert response.json() == {
        "error": {
            "code": "unauthorized",
            "message": "Unauthorized.",
            "action_id": None,
            "affordances": None,
        }
    }


def test_health_with_token() -> None:
    """A health request with the token on a started app reports ready and protocol 1."""
    with client() as started:
        response = started.get("/v1/health", headers={"Authorization": f"Bearer {TOKEN}"})

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["protocol"] == 1


def test_routes_are_503_until_the_app_has_started() -> None:
    """Before startup, health reports "starting" and other routes return 503."""
    unstarted = client()
    health = unstarted.get("/v1/health", headers={"Authorization": f"Bearer {TOKEN}"})
    runs = unstarted.get("/v1/runs", headers={"Authorization": f"Bearer {TOKEN}"})

    assert health.json()["status"] == "starting"
    assert runs.status_code == 503
    assert runs.json()["error"]["code"] == "starting"


def test_a_different_protocol_header_is_refused() -> None:
    """A request with a protocol header other than 1 gets a 409 protocol mismatch; protocol 1 is accepted."""
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with client() as started:
        wrong = started.get("/v1/runs", headers={**headers, "X-HA-Protocol": "2"})
        right = started.get("/v1/runs", headers={**headers, "X-HA-Protocol": "1"})

    assert wrong.status_code == 409
    assert wrong.json()["error"]["code"] == "protocol_mismatch"
    assert right.status_code == 200


def test_dev_routes_are_404_without_dev() -> None:
    """Without `--dev`, the developer truth route returns 404."""
    with client() as started:
        response = started.get("/v1/dev/runs/x/truth", headers={"Authorization": f"Bearer {TOKEN}"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_committed_schemas_are_current() -> None:
    """No committed JSON schema file differs from what the current DTOs generate."""
    assert stale_files(SCHEMA_DIR) == []


def test_a_packaged_backend_finds_its_folders_and_llama_beside_the_executable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In a frozen build, the app root and the llama-server binary are found next to the executable."""
    (tmp_path / LLAMA_NAME).write_text("")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "hidden-agenda-backend"))

    assert app_root() == tmp_path
    assert packaged_llama() == tmp_path / LLAMA_NAME
    assert Settings(token=TOKEN).llama_binary == tmp_path / LLAMA_NAME


def test_a_source_checkout_has_no_packaged_llama() -> None:
    """Run from source, the app root is the repository (it has `content/`) and there is no packaged llama-server."""
    assert (app_root() / "content").is_dir()
    assert packaged_llama() is None
    
