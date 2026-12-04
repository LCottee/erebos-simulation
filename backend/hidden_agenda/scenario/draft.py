"""Holds the scenario generator's working state for one attempt (the TruthBuilder of docs/05 §6)."""

import numpy as np

from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.epistemics.models import Minds
from hidden_agenda.scenario.static import build_world

MINUTES_PER_HOUR = 60


class Draft:
    """The generator's mutable working state for one attempt.

    Attributes:
        content: The loaded game content.
        rng: The attempt's random generator; every random draw during generation uses it.
        world: The world being built.
        minds: Every actor's knowledge, beliefs and relationships being built.
        roles: Incident role slot (e.g. `culprit`) to the actor id that fills it.
        order: The NPC ids in the random order used to fill role slots.
    """

    def __init__(self, content: ContentBundle, rng: np.random.Generator) -> None:
        """Starts a draft from the static world, with every NPC controlled by the LLM."""
        self.content = content
        self.rng = rng
        self.world = build_world(content, "llm")
        self.minds = Minds()
        self.roles: dict[str, str] = {}
        self.order: list[str] = []

    def resolve(self, token: str | None) -> str | None:
        """Replaces a role slot name in a content token with the actor assigned to that slot.

        A token that is exactly a slot name (e.g. `culprit`) becomes the actor id (`char:okafor`).
        A token containing a slot name (e.g. `item:culprit_badge`) gets the actor's short name in its
        place (`item:okafor_badge`). Other tokens, and None, are returned unchanged.
        """
        if token is None or token in self.roles:
            return self.roles.get(token or "", token)
        for slot, actor in self.roles.items():
            if slot in token:
                return token.replace(slot, actor.split(":", 1)[1])
        return token

    def pick(self, weights: list[float]) -> int:
        """Draws an index at random, with probability proportional to its weight."""
        total = sum(weights)
        return int(self.rng.choice(len(weights), p=[weight / total for weight in weights]))


def clock_minutes(text: str) -> int:
    """Converts an "HH:MM" clock time to minutes since 00:00."""
    hours, minutes = text.split(":")
    return int(hours) * MINUTES_PER_HOUR + int(minutes)


def clock_text(t: int) -> str:
    """Converts a game time in minutes since 00:00 to "HH:MM"."""
    return f"{t // MINUTES_PER_HOUR:02d}:{t % MINUTES_PER_HOUR:02d}"
  
