"""Tests content loading: the real YAML content validates, and broken content is rejected with a reason."""

import shutil
from pathlib import Path

import pytest

from hidden_agenda.content_schemas.errors import ContentError
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.runtime.content_check import registry_problems
from tests.builders import CONTENT_ROOT, content


def test_real_content_loads_and_every_name_has_code() -> None:
    """The real content loads, and every check or effect name it uses has registered code behind it."""
    bundle = content()

    assert "move" in bundle.actions
    assert len(bundle.locations.locations) == 13
    assert registry_problems(bundle) == []


def broken_copy(tmp_path: Path, relative: str, old: str, new: str) -> Path:
    """Copies the content folder and replaces the first `old` with `new` in one file, returning the copy's root."""
    root = tmp_path / "content"
    shutil.copytree(CONTENT_ROOT, root)
    target = root / relative
    text = target.read_text()
    assert old in text
    target.write_text(text.replace(old, new, 1))
    return root


@pytest.mark.parametrize(
    ("relative", "old", "new"),
    [
        ("actions/move.yaml", "band: movement", "band: movement\nsurprise: 1"),
        ("scenarios/erebus/items.yaml", "holder: char:reyes", "holder: char:nobody"),
        (
            "scenarios/erebus/locations.yaml",
            "a: loc:corridor_a, b: loc:mess",
            "a: loc:plant, b: loc:mess",
        ),
        ("tuning.yaml", "tick_min: 5", "tick_min: five"),
        ("actions/take.yaml", "chance: trace.take", "chance: trace.nonexistent"),
    ],
    ids=[
        "unknown_field",
        "broken_reference",
        "door_not_adjacent",
        "bad_type",
        "unknown_chance_key",
    ],
)
def test_broken_content_is_rejected(tmp_path: Path, relative: str, old: str, new: str) -> None:
    """Content with an unknown field, broken reference, door between rooms that do not touch, wrong type or
    unknown chance key raises a content error.
    """
    root = broken_copy(tmp_path, relative, old, new)

    with pytest.raises(ContentError):
        load_content(root)


def test_unregistered_check_is_reported(tmp_path: Path) -> None:
    """An action that names a check with no registered code is reported by name."""
    root = broken_copy(tmp_path, "actions/wait.yaml", "check: can_act", "check: can_fly")

    assert registry_problems(load_content(root)) == ["wait: unknown check can_fly"]
    
