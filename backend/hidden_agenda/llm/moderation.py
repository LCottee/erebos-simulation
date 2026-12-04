"""Blocks player messages that match hard-block patterns before they reach any LLM (decision D-19, docs/09 §3.3).

The check runs before every player conversation call. The patterns are content, defined in YAML.
"""

import re

from hidden_agenda.content_schemas.models import ModerationRule


def hard_blocked(text: str, rules: list[ModerationRule]) -> str | None:
    """Returns the id of the first hard-block rule the text matches (case-insensitive), or None.

    The caller does not log the text of a blocked message anywhere.
    """
    for rule in rules:
        if re.search(rule.pattern, text, flags=re.IGNORECASE | re.DOTALL):
            return rule.id
    return None
        
