"""Seeded random-number streams and the dice-roll method every rule uses (docs/02 §7).

All randomness in the simulation comes from here, so a run can be replayed exactly from its
seed. Randomness is split into independent named streams (scenario generation, perception,
contests, the Storyteller director, presentation, plus one per actor). Separate streams mean
that an extra roll in one area does not shift the results in another.
"""

import json
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

StreamName = Literal["scenario", "perception", "contest", "director", "presentation"]
STREAM_ORDER: tuple[StreamName, ...] = (
    "scenario",
    "perception",
    "contest",
    "director",
    "presentation",
)


class Rolls(BaseModel):
    """The run's random streams (one numpy Generator per stream name) and the probability clamp.

    `min_p` and `max_p` keep every roll away from certainty, so nothing is ever guaranteed
    or impossible unless a rule asks for exactly 0 or 1.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    streams: dict[str, np.random.Generator]
    min_p: float
    max_p: float

    def chance(self, stream: StreamName, probability: float) -> bool:
        """Rolls once and returns True with the given probability.

        A probability of 0 or less always fails and 1 or more always succeeds, without drawing a
        number. Anything in between is clamped to [min_p, max_p] before the draw.

        Args:
            stream: The named stream to draw from.
            probability: The chance of success, from 0 to 1.

        Returns:
            True on success.
        """
        if probability <= 0.0:
            return False
        if probability >= 1.0:
            return True
        clamped = min(self.max_p, max(self.min_p, probability))
        return bool(self.streams[stream].random() < clamped)

    def agent_stream(self, actor_id: str) -> np.random.Generator:
        """Returns the actor's private stream, named `agents.<actor id>` (e.g. `agents.char:okafor`)."""
        return self.streams[f"agents.{actor_id}"]

    def states(self) -> dict[str, str]:
        """Returns each stream's internal generator state as a JSON string, keyed by stream name.

        Saved in run snapshots so the streams can be resumed exactly with `restore`.
        """
        return {
            name: json.dumps(generator.bit_generator.state)
            for name, generator in sorted(self.streams.items())
        }

    def restore(self, states: dict[str, str]) -> None:
        """Restores the stream states previously saved by `states`."""
        for name, state in states.items():
            self.streams[name].bit_generator.state = json.loads(state)


def make_rolls(seed: int, actor_ids: list[str], min_p: float, max_p: float) -> Rolls:
    """Creates every random stream for a run from its seed.

    Child seeds are spawned from the run seed in a fixed order (the shared streams, then one
    `agents.<id>` stream per actor in sorted id order), so the same seed always gives the same streams.

    Args:
        seed: The run seed.
        actor_ids: Every actor id.
        min_p: Lowest probability a roll may use, from tuning.
        max_p: Highest probability a roll may use, from tuning.

    Returns:
        The `Rolls` object holding all streams.
    """
    names = [*STREAM_ORDER, *(f"agents.{actor_id}" for actor_id in sorted(actor_ids))]
    child_seeds = np.random.SeedSequence(seed).spawn(len(names))
    streams = {
        name: np.random.Generator(np.random.PCG64(child_seed))
        for name, child_seed in zip(names, child_seeds, strict=True)
    }
    return Rolls(streams=streams, min_p=min_p, max_p=max_p)
