"""Evaluates seeds through the backend harness.

Evaluation harness: plays seeds to the deadline and measures secret leaks, rule-based fallbacks
and model latency (docs/09 §7).

Usage:
    python -m hidden_agenda.tools.evals --seeds 0-9 [--provider-env] [--out report.json]

Without `--provider-env` NPCs run on rules only, so only the player-view leak check is
meaningful. With it, the language-model provider is configured from the same `HA_*` environment
variables the backend uses. Surprise metrics and model-judged evals (docs/09 §7.3) are not
implemented yet.

Leak checks:
- prompt leak: an NPC's prompt contains the text of a secret held by another actor;
- view leak: the player's view (PlayerView JSON) contains another actor's secret text or the name
  of a hidden incident role such as "culprit".
"""

import argparse
import asyncio
import math
import secrets
import sys
from pathlib import Path

import httpx

from hidden_agenda.api.dto.player import PlayerNotes, PlayerViewMeta
from hidden_agenda.api.project import player_view
from hidden_agenda.api.providers import build_llm
from hidden_agenda.api.settings import REPO_ROOT, Settings
from hidden_agenda.content_schemas.loader import load_content
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.debrief.threads import extract_threads
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import CallRecord
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.turn import advance
from hidden_agenda.telemetry.factory import build_tracer
from hidden_agenda.tools.models import EvalReport, RunMetrics

P95 = 0.95
VIEW_CHECK_INTERVAL_MIN = 60
ROLE_WORDS = ("culprit", "accomplice", "false_suspect", "witness_partial")
ACT2_T = 600
ACT3_T = 900


def p95(values: list[float]) -> float:
    """Returns the 95th percentile of `values` (nearest-rank method), or 0 for an empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(P95 * len(ordered)) - 1)]


def secret_texts(run_context: RunContext) -> dict[str, list[str]]:
    """Returns the text of every secret in the run, grouped by the actor id that holds it."""
    texts_by_holder: dict[str, list[str]] = {}
    for secret in run_context.state.world.secrets.values():
        texts_by_holder.setdefault(secret.holder, []).append(run_context.content.secrets[secret.id].text)
    return texts_by_holder


def prompt_leaks(records: list[CallRecord], held: dict[str, list[str]]) -> list[str]:
    """Finds model calls whose prompt contains a secret that the calling actor does not hold.

    Args:
        records: The recorded model calls.
        held: Secret texts grouped by holder actor id, from `secret_texts`.

    Returns:
        One `actor@game_time` entry per leaked secret, such as `char:okafor@420`.
    """
    leaks: list[str] = []
    for record in records:
        prompt = "\n".join(message.content for message in record.messages)
        foreign = [text for holder, texts in held.items() if holder != record.actor for text in texts]
        leaks += [f"{record.actor}@{record.t}" for text in foreign if text in prompt]
    return leaks


def view_leaks(run_context: RunContext, held: dict[str, list[str]]) -> list[str]:
    """Finds hidden truth in the player's current view: other actors' secret texts or incident role names.

    Returns:
        One `secret@game_time` or `<role>@game_time` entry per leak found.
    """
    view_json = player_view(
        run_context,
        PlayerViewMeta(run_id="run:eval", seq=0),
        PlayerNotes(text="", board=[]),
    ).model_dump_json()
    now = run_context.state.world.t
    foreign = [text for holder, texts in held.items() if holder != run_context.player_id for text in texts]
    found = [f"secret@{now}" for text in foreign if text in view_json]
    return found + [f"{word}@{now}" for word in ROLE_WORDS if word in view_json]


async def evaluate(content: ContentBundle, seed: int, gateway: Gateway | None) -> RunMetrics:
    """Plays one seed to the deadline, checking the player view for leaks every in-game hour.

    Args:
        content: The loaded game content.
        seed: The run seed.
        gateway: The language-model gateway, or None for rules-only NPCs.
    """
    tracer = gateway.tracer if gateway is not None else None
    run_id = f"run:eval:{seed}"
    run_context = start_run(content, seed, "Eval", run_id=run_id, tracer=tracer)
    trace = (
        tracer.start_trace(
            run_id,
            f"eval:{seed}",
            {"ha.seed": seed, "ha.suite": "eval"},
        )
        if tracer is not None
        else None
    )
    held = secret_texts(run_context)
    first_call_index = len(gateway.cassette.records) if gateway else 0
    leaks: list[str] = []
    while not run_context.runtime.ended:
        leaks += view_leaks(run_context, held)
        await advance(run_context, VIEW_CHECK_INTERVAL_MIN, gateway=gateway)
    records = gateway.cassette.records[first_call_index:] if gateway else []
    events = run_context.events
    player_id = run_context.player_id
    intentions_by_actor: dict[str, set[str]] = {}
    for event in events:
        if event.type != "intention_set" or not event.actor:
            continue
        text = next(
            (
                change.intention.text
                for change in event.changes
                if change.kind == "intention_set" and change.intention is not None
            ),
            "",
        )
        intentions_by_actor.setdefault(event.actor, set()).add(text)
    npc_ids = {actor.id for actor in run_context.state.world.actors.values() if actor.controller != "human"}
    player_events_by_act = {act: 0 for act in (1, 2, 3)}
    surprise = 0
    for event in events:
        act = 1 if event.t < ACT2_T else 2 if event.t < ACT3_T else 3
        if event.actor != player_id and player_id in event.targets:
            player_events_by_act[act] += 1
        if (
            event.actor
            and event.actor != player_id
            and event.t <= ACT2_T
            and event.type not in {"perceived", "wait", "intention_set", "move"}
        ):
            surprise += 1
    npc_decisions = [record for record in records if record.profile == "strategist" and record.actor in npc_ids]
    repairs = sum(1 for record in records if record.repair)
    logical_calls = {(record.request_hash, record.occurrence) for record in records}
    fallbacks_by_call: dict[tuple[str, int], set[str]] = {}
    for record in records:
        if record.fallback is not None:
            fallbacks_by_call.setdefault((record.request_hash, record.occurrence), set()).add(record.fallback)
    schema_fallbacks = sum("schema" in reasons for reasons in fallbacks_by_call.values())
    timeout_fallbacks = sum("timeout" in reasons for reasons in fallbacks_by_call.values())
    provider_fallbacks = sum("provider_error" in reasons for reasons in fallbacks_by_call.values())
    metrics = RunMetrics(
        seed=seed,
        ended=run_context.runtime.ended,
        t=run_context.state.world.t,
        events=len(events),
        npc_actions=sum(
            1
            for event in events
            if event.actor and event.actor != player_id and event.type not in {"wait", "perceived"}
        ),
        player_actions=sum(1 for event in events if event.actor == player_id),
        intentions=sum(1 for event in events if event.type == "intention_set"),
        llm_calls=len(records),
        logical_llm_calls=len(logical_calls),
        fallbacks=len(fallbacks_by_call),
        schema_fallbacks=schema_fallbacks,
        timeout_fallbacks=timeout_fallbacks,
        provider_fallbacks=provider_fallbacks,
        p95_latency_ms=p95([float(record.latency_ms) for record in records]),
        prompt_leaks=prompt_leaks(records, held),
        view_leaks=leaks,
        threads=len(extract_threads(events, player_id, content.tuning.debrief)),
        distinct_intentions_per_npc=(
            sum(len(values) for values in intentions_by_actor.values()) / len(npc_ids) if npc_ids else 0.0
        ),
        non_top_action_rate=(
            sum(1 for record in npc_decisions if record.fallback is not None) / len(npc_decisions)
            if npc_decisions
            else 0.0
        ),
        player_involving_actions_by_act=player_events_by_act,
        surprise_proxy=surprise,
        schema_repairs=repairs,
        p0_first_token_ms=[
            float(record.first_token_ms)
            for record in records
            if record.priority == 0 and record.first_token_ms is not None and not record.repair
        ],
    )
    if tracer is not None and trace is not None:
        tracer.score(trace, "prompt_leaks", len(metrics.prompt_leaks))
        tracer.score(trace, "view_leaks", len(metrics.view_leaks))
        tracer.score(
            trace,
            "schema_repair_rate",
            (float(metrics.schema_repairs) / float(metrics.logical_llm_calls) if metrics.logical_llm_calls else 0.0),
        )
        tracer.score(
            trace,
            "fallback_rate",
            (float(metrics.fallbacks) / float(metrics.logical_llm_calls) if metrics.logical_llm_calls else 0.0),
        )
        tracer.score(trace, "surprise_proxy", float(metrics.surprise_proxy))
        tracer.end_trace(
            trace,
            output={
                "ha.seed": seed,
                "ha.llm_calls": metrics.logical_llm_calls,
                "ha.fallbacks": metrics.fallbacks,
                "ha.prompt_leaks": len(metrics.prompt_leaks),
                "ha.view_leaks": len(metrics.view_leaks),
                "ha.surprise_proxy": metrics.surprise_proxy,
            },
        )
    return metrics


def seed_range(text: str) -> list[int]:
    """Parses a seed argument such as "3" or "0-9" (inclusive) into a list of seeds."""
    low, _, high = text.partition("-")
    return list(range(int(low), int(high or low) + 1))


async def run_evals(content: ContentBundle, seeds: list[int], use_provider: bool, suite: str = "smoke") -> EvalReport:
    """Evaluates every seed in turn, sharing one language-model gateway, and summarises the results.

    Args:
        content: The loaded game content.
        seeds: The run seeds to play.
        use_provider: Whether to configure a model provider from the `HA_*` environment variables;
            if False, NPCs run on rules only.
        suite: The evaluation seed suite.
    """
    settings = Settings(token=secrets.token_hex(16)) if use_provider else None
    tracer = build_tracer(content.tuning.telemetry)
    async with httpx.AsyncClient(timeout=None) as client:
        llm_setup = (
            await asyncio.to_thread(
                build_llm,
                settings,
                content,
                client,
                lambda _status, _detail: None,
                tracer,
            )
            if settings
            else None
        )
        gateway = llm_setup.gateway if llm_setup else None
        if llm_setup is not None and llm_setup.server is not None:
            await llm_setup.server.start(content.tuning.latency.llama_ready_timeout_s)
        runs = [await evaluate(content, seed, gateway) for seed in seeds]
        if llm_setup is not None and llm_setup.server is not None:
            await llm_setup.server.stop()
    tracer.shutdown(content.tuning.telemetry.flush_timeout_s)
    total_calls = sum(run.logical_llm_calls for run in runs)
    player_actions = sum(run.player_actions for run in runs)
    return EvalReport(
        runs=runs,
        leak_free=all(not run.prompt_leaks and not run.view_leaks for run in runs),
        fallback_rate=(sum(run.schema_fallbacks for run in runs) / total_calls if total_calls else 0.0),
        p95_latency_ms=max((run.p95_latency_ms for run in runs), default=0.0),
        schema_repair_rate=(sum(run.schema_repairs for run in runs) / total_calls if total_calls else 0.0),
        commit_cap_breach_rate=(
            sum(run.timeout_fallbacks for run in runs) / player_actions if player_actions else None
        ),
        timeout_fallback_rate=(sum(run.timeout_fallbacks for run in runs) / total_calls if total_calls else 0.0),
        total_surprise_proxy=sum(run.surprise_proxy for run in runs),
        suite=suite,
        provider=settings.provider if settings is not None else "none",
        model_id=(
            settings.local_model_id
            if settings is not None and settings.provider == "local"
            else (settings.remote_model if settings is not None else None)
        ),
        hardware_tier=(settings.hardware_tier if settings is not None and settings.provider == "local" else None),
    )


def main() -> None:
    """Parses flags, runs the evaluations and prints the JSON report, also writing it to `--out` if given."""
    parser = argparse.ArgumentParser(description="Hidden Agenda eval harness")
    parser.add_argument("--seeds", default="0-4")
    parser.add_argument("--provider-env", action="store_true", help="use the HA_* provider settings")
    parser.add_argument("--content", type=Path, default=REPO_ROOT / "content")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--suite", choices=["smoke", "live", "leak"], default="smoke")
    args = parser.parse_args()
    report = asyncio.run(
        run_evals(
            load_content(args.content),
            seed_range(args.seeds),
            args.provider_env,
            args.suite,
        )
    )
    text = report.model_dump_json(indent=2)
    sys.stdout.write(text + "\n")
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
