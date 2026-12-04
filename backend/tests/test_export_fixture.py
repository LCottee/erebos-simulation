"""Tests that the fixture exporter writes files the Unity client can parse as its wire DTOs."""

import asyncio
from pathlib import Path

from hidden_agenda.api.dto.player import Envelope, PlayerView
from hidden_agenda.tools.export_fixture import export_fixtures


def test_fixture_files_parse_as_the_wire_dtos(tmp_path: Path) -> None:
    """The exported player views and event stream parse as DTOs, time moves forward, and stream numbers are ordered."""
    asyncio.run(export_fixtures(3, tmp_path))

    start = PlayerView.model_validate_json((tmp_path / "player_view_start.json").read_text())
    stream = [
        Envelope.model_validate_json(line)
        for line in (tmp_path / "stream.jsonl").read_text().splitlines()
    ]

    assert (
        start.clock.t
        < PlayerView.model_validate_json((tmp_path / "player_view_end.json").read_text()).clock.t
    )
    assert any(e.type == "dialogue.line" for e in stream)
    assert [e.seq for e in stream if e.seq is not None] == sorted(
        e.seq for e in stream if e.seq is not None
    )
