"""Tests invariant 9: no content ids such as `char:okafor` appear in the Python package (docs/09 §7).

Game content lives in YAML under `content/`; code must only refer to it through loaded data.
"""

import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "hidden_agenda"
CONTENT_ID = re.compile(
    r"""["'](char|loc|item|cont|door|cam|secret|obj|incident|role|deck|opp|anomaly|ability):[a-z]"""
)


def test_no_content_ids_in_code() -> None:
    """No line of package code contains a quoted content id."""
    offenders = [
        f"{path.relative_to(PACKAGE)}:{line_number}"
        for path in PACKAGE.rglob("*.py")
        for line_number, line in enumerate(path.read_text().splitlines(), 1)
        if CONTENT_ID.search(line)
    ]

    assert offenders == []
    
