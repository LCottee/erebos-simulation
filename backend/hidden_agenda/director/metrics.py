"""Computes the Storyteller's per-tick pacing measurements: tension, stagnation, spotlight debt (docs/06 §A4)."""

from typing import Literal

from hidden_agenda.content_schemas.models import StorytellerTuning
from hidden_agenda.director.models import DirectorInputs, StoryMetrics


def act_at(t: int, tuning: StorytellerTuning) -> Literal[1, 2, 3]:
    """Returns the act at game time `t` (minutes since 00:00 day 1): 1 before `act2_t`, 2 before `act3_t`, else 3."""
    if t < tuning.act2_t:
        return 1
    return 2 if t < tuning.act3_t else 3


def compute_metrics(inputs: DirectorInputs, tuning: StorytellerTuning) -> StoryMetrics:
    """Computes this tick's tension, the minutes since player contact and progress, and each NPC's spotlight debt.

    Tension is a weighted sum of open threats, recently broken commitments, mean NPC stress and how
    close the deadline is, clamped to 0..1.
    """
    weights = tuning.tension
    day_length = max(1, inputs.deadline_t - inputs.start_t)
    minutes_left = max(0, inputs.deadline_t - inputs.t)
    tension = (
        weights.threats * min(1.0, inputs.open_threats / tuning.tension_norm)
        + weights.hostile * min(1.0, inputs.broken_commitments / tuning.tension_norm)
        + weights.stress * inputs.mean_npc_stress
        + weights.deadline * (1.0 - minutes_left / day_length)
    )
    return StoryMetrics(
        tension=min(1.0, max(0.0, tension)),
        player_contact_gap=inputs.t - inputs.last_contact_t,
        player_stagnation=inputs.t - inputs.last_player_progress_t,
        stagnation=inputs.t - inputs.last_npc_action_t,
        spotlight_debt={
            actor: inputs.t - inputs.last_seen_t.get(actor, inputs.start_t)
            for actor in sorted(inputs.npc_locations)
        },
        act=act_at(inputs.t, tuning),
    )
