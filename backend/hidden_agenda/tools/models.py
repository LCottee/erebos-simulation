"""Result models for the command-line evaluation harness in `tools/evals.py` (docs/09 §7)."""

from pydantic import BaseModel


class RunMetrics(BaseModel):
    """Describes the measurements for one run.

    Measurements from one evaluated run: final game time `t`, event and model-call counts, how
    often the rule-based fallback replaced a model reply, 95th-percentile call latency, any secret
    leaks found, and the number of debrief story threads.
    """

    seed: int
    ended: bool
    t: int
    events: int
    npc_actions: int
    player_actions: int = 0
    intentions: int
    llm_calls: int
    logical_llm_calls: int = 0
    fallbacks: int = 0
    schema_fallbacks: int = 0
    timeout_fallbacks: int = 0
    provider_fallbacks: int = 0
    p95_latency_ms: float
    prompt_leaks: list[str]
    view_leaks: list[str]
    threads: int
    distinct_intentions_per_npc: float
    non_top_action_rate: float
    player_involving_actions_by_act: dict[int, int]
    surprise_proxy: int
    schema_repairs: int
    p0_first_token_ms: list[float]


class EvalReport(BaseModel):
    """Summarizes all evaluated runs.

    Summary over every evaluated run: whether all runs were leak-free, the share of model calls
    that fell back to rules, and the worst per-run 95th-percentile latency.
    """

    runs: list[RunMetrics]
    leak_free: bool
    fallback_rate: float
    p95_latency_ms: float
    schema_repair_rate: float
    commit_cap_breach_rate: float | None
    timeout_fallback_rate: float = 0.0
    total_surprise_proxy: int
    suite: str
    provider: str = "none"
    model_id: str | None = None
    hardware_tier: str | None = None
