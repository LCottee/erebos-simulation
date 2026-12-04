"""Limits how many background LLM calls NPCs may make per 15 minutes of game time (docs/03 §8.1, docs/09 §3.6).

Game time is split into 15-minute buckets aligned to the run's start. Each bucket allows a
fixed number of strategic decisions, NPC-to-NPC exchanges and reflections, plus a ceiling on
output tokens, set per hardware tier in tuning. Unused budget does not carry over. Calls of
kind "free" (such as player conversation) are never limited.
"""

from hidden_agenda.content_schemas.models import BudgetTierTuning
from hidden_agenda.llm.models import BudgetKind, BudgetState

BUCKET_MINUTES = 15


def bucket_for(state: BudgetState, t: int, start_t: int) -> BudgetState:
    """Returns the budget for the bucket containing `t`, starting an unspent one if `t` is in a new bucket.

    Args:
        state: The current budget.
        t: The game time (minutes since 00:00 on day 1) of the tick that wants to spend.
        start_t: The run's start time; buckets are aligned to it.
    """
    start = start_t + ((t - start_t) // BUCKET_MINUTES) * BUCKET_MINUTES
    if start == state.bucket_start:
        return state
    return BudgetState(bucket_start=start)


def can_spend(state: BudgetState, kind: BudgetKind, tier: BudgetTierTuning) -> bool:
    """Checks whether one more call of `kind` fits in the current bucket's caps."""
    if kind == "free":
        return True
    if state.out_tokens >= tier.out_tokens:
        return False
    caps = {"strategic": tier.strategic, "exchanges": tier.exchanges, "reflection": tier.reflection}
    return int(getattr(state, kind)) < caps[kind]


def charge_call(state: BudgetState, kind: BudgetKind, tokens_out: int) -> BudgetState:
    """Returns a new budget with one committed call of `kind` and its `tokens_out` output tokens added."""
    update: dict[str, int] = {"out_tokens": state.out_tokens + tokens_out}
    if kind != "free":
        update[kind] = int(getattr(state, kind)) + 1
    return state.model_copy(update=update)
    
