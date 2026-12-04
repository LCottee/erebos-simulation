"""Works out what a line of speech is about from the entities it names (docs/03 §6.1).

The topic decides which of an NPC's secrets a conversation touches, and lets the game notice when
the player keeps pressing on the same subject.
"""

import re

MIN_NAME_TOKEN = 3


def named_entities(names: dict[str, str], text: str) -> set[str]:
    """Returns the ids of entities whose full name, or any word of their name, appears in the text.

    Matching ignores case, and name words shorter than `MIN_NAME_TOKEN` letters are ignored.

    Args:
        names: Display name by entity id, such as `Dr. Okafor` for `char:okafor`.
        text: The line of speech.
    """
    lowered = text.lower()
    found: set[str] = set()
    for entity, name in names.items():
        tokens = [
            token for token in re.split(r"[^a-z0-9]+", name.lower()) if len(token) >= MIN_NAME_TOKEN
        ]
        if name.lower() in lowered or any(
            re.search(rf"\b{re.escape(token)}\b", lowered) for token in tokens
        ):
            found.add(entity)
    return found


def topic_key(names: dict[str, str], text: str) -> str:
    """Returns the topic of a line: the ids it names, sorted and comma-joined, or "" if it names none."""
    return ",".join(sorted(named_entities(names, text)))
