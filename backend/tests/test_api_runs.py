"""Tests the run lifecycle over HTTP and the event stream (docs/08 §5\u2013§10).

Covers creating, viewing, listing and resuming runs, sending player commands (including repeats with the same
command id), refusing the debrief while a run is live, and the developer-only truth and trace pages.
"""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hidden_agenda.api.app import create_app
from hidden_agenda.api.settings import Settings
from hidden_agenda.core.models import ActionParams
from hidden_agenda.persistence.store import open_store
from hidden_agenda.runtime.checkpoint import CONTENT_KEY
from hidden_agenda.runtime.models import ScriptStep

TOKEN = "t" * 32
AUTH = {"Authorization": f"Bearer {TOKEN}"}
POLL_S = 0.02
POLL_LIMIT = 500


@pytest.fixture
def api() -> Iterator[TestClient]:
    """Yields a test client for an app with the test token."""
    with TestClient(create_app(Settings(token=TOKEN))) as client:
        yield client


def wait_for_status(api: TestClient, run_id: str, status: str) -> None:
    """Polls the run until it has the given status, failing if it never does."""
    for _ in range(POLL_LIMIT):
        if api.get(f"/v1/runs/{run_id}", headers=AUTH).json()["status"] == status:
            return
        time.sleep(POLL_S)
    raise AssertionError(f"run never reached {status}")


def wait_until_free(api: TestClient, run_id: str) -> dict[str, object]:
    """Polls the player view until the current action has finished and returns that view."""
    for _ in range(POLL_LIMIT):
        view: dict[str, object] = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()
        if view["mode"] != "resolving":
            return view
        time.sleep(POLL_S)
    raise AssertionError("action never finished")


def create_active_run(api: TestClient, seed: int = 3) -> str:
    """Creates a run, waits until it is active and returns its id."""
    created = api.post("/v1/runs", json={"seed": seed, "player_name": "Ash"}, headers=AUTH)
    assert created.status_code == 202
    run_id: str = created.json()["run_id"]
    wait_for_status(api, run_id, "active")
    return run_id


def affordance(view: dict[str, object], verb: str) -> dict[str, object]:
    """Returns the first action the view offers for the given verb."""
    options = view["affordances"]
    assert isinstance(options, list)
    return next(option for option in options if option["verb"] == verb)


def test_new_run_serves_the_briefing_view(api: TestClient) -> None:
    """A new run serves the player a free view with actions on offer."""
    run_id = create_active_run(api)

    view = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()

    assert view["mode"] == "free"
    assert view["me"]["id"] == "char:player"
    assert view["affordances"]


def test_watch_feed_requires_a_terminal(api: TestClient) -> None:
    """Camera controls appear and update the view after the player reaches the control room."""
    run_id = create_active_run(api)
    view = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()
    assert all(option["verb"] != "watch_feed" for option in view["affordances"])

    for client_id, destination in enumerate(
        ("Go to Corridor A", "Go to Control Room"),
        1,
    ):
        move = next(
            option for option in view["affordances"] if option["verb"] == "move" and option["label"] == destination
        )
        response = api.post(
            f"/v1/runs/{run_id}/actions",
            json={
                "client_cmd_id": f"move-{client_id}",
                "affordance_id": move["id"],
            },
            headers=AUTH,
        )
        assert response.status_code == 202
        view = wait_until_free(api, run_id)

    watch = affordance(view, "watch_feed")
    response = api.post(
        f"/v1/runs/{run_id}/actions",
        json={
            "client_cmd_id": "watch-cam-02",
            "affordance_id": watch["id"],
            "params": {"cameras": ["cam:02"]},
        },
        headers=AUTH,
    )
    assert response.status_code == 202
    updated = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()
    cam02 = next(feed for feed in updated["feeds"] if feed["camera"] == "cam:02")
    assert cam02["watching"] is True


def test_view_has_no_truth_words(api: TestClient) -> None:
    """The player view contains none of the words used only in the hidden truth."""
    run_id = create_active_run(api)

    text = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).text

    for word in ("culprit", "hiding_place", "accomplice", "rationale", "sincere"):
        assert word not in text


def test_wait_advances_time_and_is_idempotent(api: TestClient) -> None:
    """Waiting advances the clock, and sending the same command again returns the same reply without acting twice."""
    run_id = create_active_run(api)
    view = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()
    wait = affordance(view, "wait")
    body = {"client_cmd_id": "c1", "affordance_id": wait["id"]}

    first = api.post(f"/v1/runs/{run_id}/actions", json=body, headers=AUTH)
    after = wait_until_free(api, run_id)
    again = api.post(f"/v1/runs/{run_id}/actions", json=body, headers=AUTH)

    assert first.status_code == 202
    assert after["clock"]["t"] > view["clock"]["t"]  # type: ignore[index]
    assert again.json() == first.json()
    assert api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()["clock"] == after["clock"]


def test_reused_command_id_with_a_new_body_conflicts(api: TestClient) -> None:
    """Reusing a command id for a different action is rejected as a mismatch."""
    run_id = create_active_run(api)
    view = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()
    wait = affordance(view, "wait")
    api.post(
        f"/v1/runs/{run_id}/actions",
        json={"client_cmd_id": "c1", "affordance_id": wait["id"]},
        headers=AUTH,
    )
    wait_until_free(api, run_id)

    clash = api.post(
        f"/v1/runs/{run_id}/actions",
        json={"client_cmd_id": "c1", "affordance_id": "aff:x"},
        headers=AUTH,
    )

    assert clash.status_code == 409
    assert clash.json()["error"]["code"] == "command_mismatch"


def test_stale_affordance_returns_the_current_list(api: TestClient) -> None:
    """Choosing an action that is no longer offered is rejected and returns the actions offered now."""
    run_id = create_active_run(api)

    response = api.post(
        f"/v1/runs/{run_id}/actions",
        json={"client_cmd_id": "c9", "affordance_id": "aff:nope"},
        headers=AUTH,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "stale_affordance"
    assert response.json()["error"]["affordances"]


def test_debrief_is_refused_while_the_run_is_live(api: TestClient) -> None:
    """The debrief is refused until the run has ended."""
    run_id = create_active_run(api)

    response = api.get(f"/v1/runs/{run_id}/debrief", headers=AUTH)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "run_still_active"


def test_second_run_needs_abandon(api: TestClient) -> None:
    """A second run is refused while one is active, unless the request abandons the active run."""
    create_active_run(api)

    refused = api.post("/v1/runs", json={"seed": 4, "player_name": "Ash"}, headers=AUTH)
    allowed = api.post("/v1/runs", json={"seed": 4, "player_name": "Ash", "abandon_active": True}, headers=AUTH)

    assert refused.json()["error"]["code"] == "run_active"
    assert allowed.status_code == 202


def test_stream_replays_ready_then_deltas(api: TestClient) -> None:
    """A new stream connection first replays the progress and ready messages, in sequence."""
    run_id = create_active_run(api)

    with api.websocket_connect(f"/v1/runs/{run_id}/stream", headers=AUTH) as socket:
        first = socket.receive_json()
        second = socket.receive_json()

    assert [first["type"], second["type"]] == ["run.progress", "run.ready"]
    assert second["seq"] == first["seq"] + 1


def test_stream_needs_the_token(api: TestClient) -> None:
    """Connecting to the stream without the token fails."""
    run_id = create_active_run(api)

    with pytest.raises(Exception), api.websocket_connect(f"/v1/runs/{run_id}/stream") as socket:  # noqa: B017
        socket.receive_json()


def test_dev_truth_is_served_with_dev() -> None:
    """With developer mode on, the truth route returns the hidden roles."""
    with TestClient(create_app(Settings(token=TOKEN, dev=True))) as client:
        run_id = create_active_run(client)

        truth = client.get(f"/v1/dev/runs/{run_id}/truth", headers=AUTH).json()

    assert truth["truth"]["roles"]["culprit"].startswith("char:")


def test_an_alarm_interrupts_a_search_and_refunds_the_rest(api: TestClient) -> None:
    """A fire alarm ten minutes into a search stops it and gives back the unused minutes."""
    run_id = create_active_run(api)
    session = api.app.state.manager.sessions[run_id]  # type: ignore[attr-defined]
    ctx = session.run_context()
    start = ctx.state.world.t
    ctx.state.world.actors["char:vahl"].location = "loc:control"
    alarm = ScriptStep(
        at_t=start + 10,
        actor="char:vahl",
        def_id="trigger_alarm",
        params=ActionParams(choice="fire"),
    )
    ctx.scripts = [alarm]
    view = api.get(f"/v1/runs/{run_id}/view", headers=AUTH).json()

    api.post(
        f"/v1/runs/{run_id}/actions",
        json={"client_cmd_id": "s1", "affordance_id": affordance(view, "search")["id"]},
        headers=AUTH,
    )
    after = wait_until_free(api, run_id)

    kinds = [envelope.type for envelope in session.buffer]
    stopped = next(envelope.payload for envelope in session.buffer if envelope.type == "action.interrupted")
    assert "action.completed" not in kinds[kinds.index("action.accepted") :]
    assert stopped.refunded_min == 10
    assert stopped.alert.severity == "alarm"
    assert after["mode"] == "free"
    assert after["clock"]["t"] == start + 10  # type: ignore[index]


def test_the_trace_page_is_served_only_with_dev() -> None:
    """Developer pages accept the token in the query and exist only in developer mode; the player view does not."""
    with TestClient(create_app(Settings(token=TOKEN, dev=True))) as client:
        run_id = create_active_run(client)
        page = client.get(f"/v1/dev/trace?token={TOKEN}")
        truth = client.get(f"/v1/dev/runs/{run_id}/truth?token={TOKEN}")
        view = client.get(f"/v1/runs/{run_id}/view?token={TOKEN}")
    with TestClient(create_app(Settings(token=TOKEN))) as client:
        hidden = client.get("/v1/dev/trace", headers=AUTH)

    assert page.status_code == 200 and "/v1/dev/runs/" in page.text
    assert truth.status_code == 200
    assert view.status_code == 401
    assert hidden.status_code == 404


def test_an_active_run_is_listed_and_resumable_after_a_restart(tmp_path: Path) -> None:
    """After a restart, the stored active run is listed, still blocks new runs and can be resumed."""
    settings = Settings(token=TOKEN, data_dir=tmp_path)
    with TestClient(create_app(settings)) as first:
        run_id = create_active_run(first)
        listed = first.get("/v1/runs", headers=AUTH).json()["runs"]
    with TestClient(create_app(settings)) as second:
        after = second.get("/v1/runs", headers=AUTH).json()["runs"]
        refused = second.post("/v1/runs", json={"seed": 4, "player_name": "Ash"}, headers=AUTH)
        resumed = second.post(f"/v1/runs/{run_id}/resume", headers=AUTH)

    assert [listed_run["run_id"] for listed_run in listed] == [run_id]
    assert [listed_run["run_id"] for listed_run in after] == [run_id]
    assert after[0]["player_name"] == "Ash"
    assert after[0]["provider_kind"] == "none"
    assert refused.json()["error"]["code"] == "run_active"
    assert resumed.status_code == 200
    assert resumed.json()["run_id"] == run_id


def test_abandoning_a_stored_run_removes_it_from_the_list(tmp_path: Path) -> None:
    """Abandoning a stored run for a new one leaves only the new run in the list."""
    settings = Settings(token=TOKEN, data_dir=tmp_path)
    with TestClient(create_app(settings)) as first:
        old = create_active_run(first)
    with TestClient(create_app(settings)) as second:
        created = second.post("/v1/runs", json={"seed": 4, "player_name": "Ash", "abandon_active": True}, headers=AUTH)
        wait_for_status(second, created.json()["run_id"], "active")
        listed = second.get("/v1/runs", headers=AUTH).json()["runs"]

    assert [listed_run["run_id"] for listed_run in listed] == [created.json()["run_id"]]
    assert old not in [listed_run["run_id"] for listed_run in listed]


def test_player_notes_survive_resume(tmp_path: Path) -> None:
    """Free-text notes and board edges persist with the run database."""
    settings = Settings(token=TOKEN, data_dir=tmp_path)
    notes = {
        "text": "Hale knew about the sample.",
        "board": [{"a": "char:hale", "b": "item:sample_erb7"}],
    }
    with TestClient(create_app(settings)) as first:
        run_id = create_active_run(first)
        assert first.put(f"/v1/runs/{run_id}/notes", json=notes, headers=AUTH).status_code == 200
    with TestClient(create_app(settings)) as second:
        resumed = second.post(f"/v1/runs/{run_id}/resume", headers=AUTH)

    assert resumed.status_code == 200
    assert resumed.json()["notes"] == notes


def test_active_player_wire_view_omits_foreign_secret_text() -> None:
    """Live player HTTP responses never contain another actor's secret text."""
    with TestClient(create_app(Settings(token=TOKEN))) as client:
        run_id = create_active_run(client)
        session = cast(FastAPI, client.app).state.manager.get(run_id)
        ctx = session.run_context()
        foreign = next(
            ctx.content.secrets[secret.id].text
            for secret in ctx.state.world.secrets.values()
            if secret.holder != ctx.player_id
        )
        view = client.get(f"/v1/runs/{run_id}/view", headers=AUTH).text

    assert foreign not in view


def test_run_meta_names_the_provider(api: TestClient) -> None:
    """The run summary names the LLM provider kind and model label."""
    run_id = create_active_run(api)

    meta = api.get(f"/v1/runs/{run_id}", headers=AUTH).json()

    assert meta["provider_kind"] == "none"
    assert meta["model_label"] is None


def test_resuming_a_run_saved_by_different_content_is_incompatible(tmp_path: Path) -> None:
    """A run saved with different game content cannot be resumed."""
    settings = Settings(token=TOKEN, data_dir=tmp_path)
    with TestClient(create_app(settings)) as first:
        run_id = create_active_run(first)
    open_store(tmp_path / f"{run_id.split(':', 1)[1]}.sqlite").write_meta({CONTENT_KEY: "other"})
    with TestClient(create_app(settings)) as second:
        response = second.post(f"/v1/runs/{run_id}/resume", headers=AUTH)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "run_incompatible"
