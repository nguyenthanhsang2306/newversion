"""Provider vs estimated token accounting without double counting across 9 workloads (<20 KB, stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from typing import Any

WORKLOAD_CATEGORIES: tuple[str, ...] = (
    "short_question",
    "academic_exercise",
    "long_lecture_pdf",
    "large_source_tree",
    "long_compiler_log",
    "repeated_debugging",
    "research_task",
    "incremental_kb_update",
    "multi_file_embedded",
)


def summarize_task_tokens(record: dict[str, Any]) -> dict[str, Any]:
    """Compute non-double-counted token accounting separating provider actuals from chars/4 heuristics."""
    has_provider = all(
        isinstance(record.get(k), (int, float)) and not isinstance(record.get(k), bool)
        for k in ("provider_input_tokens", "provider_output_tokens")
    )
    cached = int(record.get("provider_cached_tokens") or 0) if has_provider else None
    if has_provider:
        # Provider input_tokens already reflects tool history replayed per turn; do NOT add raw tool text on top!
        p_in = int(record["provider_input_tokens"])
        p_out = int(record["provider_output_tokens"])
        uncached_in = max(0, p_in - int(cached or 0))
        total_actual: int | None = int(record.get("provider_total_tokens") or (p_in + p_out))
        usage_status = "MEASURED_PROVIDER_TOKENS"
    else:
        p_in = None
        p_out = None
        uncached_in = None
        total_actual = None
        usage_status = "TOKEN_USAGE_UNAVAILABLE"

    # Separate static/estimated overhead (chars/4) — NEVER labeled as actual provider telemetry
    comp_chars = {
        "system_instruction_chars": int(record.get("system_instruction_chars") or 0),
        "skill_description_chars": int(record.get("skill_description_chars") or 0),
        "loaded_skill_body_chars": int(record.get("loaded_skill_body_chars") or 0),
        "loaded_reference_chars": int(record.get("loaded_reference_chars") or 0),
        "user_prompt_chars": int(record.get("user_prompt_chars") or 0),
        "tool_io_chars": int(record.get("tool_io_chars") or 0),
        "model_output_chars": int(record.get("model_output_chars") or 0),
        "retry_extra_chars": int(record.get("retry_extra_chars") or 0),
    }
    est_tokens = round(sum(comp_chars.values()) / 4.0, 2)
    return {
        "task_id": str(record.get("task_id") or "unknown"),
        "workload": str(record.get("workload") or "unknown"),
        "success": bool(record.get("success", False)),
        "usage_status": usage_status,
        "provider_input_tokens": p_in,
        "provider_cached_tokens": cached,
        "provider_uncached_input_tokens": uncached_in,
        "provider_output_tokens": p_out,
        "provider_total_tokens": total_actual,
        "estimated_tokens_chars4": est_tokens,
        "estimated_breakdown_chars4": {k.replace("_chars", "_est"): round(v / 4.0, 2) for k, v in comp_chars.items()},
        "retries": int(record.get("retries") or 0),
        "tool_calls": int(record.get("tool_calls") or 0),
    }


def _percentile_90(vals: list[float]) -> float | None:
    if len(vals) < 5:
        return None
    s = sorted(vals)
    idx = math.ceil(0.9 * len(s)) - 1
    return round(float(s[max(0, min(len(s) - 1, idx))]), 2)


def aggregate_token_efficiency(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate median, mean, P90 (when N>=5), quality-adjusted token cost, and failed-task waste."""
    parsed = [summarize_task_tokens(r) for r in records]
    all_actual = [r["provider_total_tokens"] for r in parsed if r["provider_total_tokens"] is not None]
    all_est = [float(r["estimated_tokens_chars4"]) for r in parsed]

    metric_vals = [float(v) for v in all_actual] if len(all_actual) == len(parsed) and parsed else all_est
    metric_basis = "MEASURED_PROVIDER_TOKENS" if (len(all_actual) == len(parsed) and parsed) else "ESTIMATED_CHARS_DIV_4"

    succ = [r for r in parsed if r["success"]]
    fail = [r for r in parsed if not r["success"]]
    succ_vals = [float(r["provider_total_tokens"] if metric_basis == "MEASURED_PROVIDER_TOKENS" else r["estimated_tokens_chars4"]) for r in succ]
    fail_vals = [float(r["provider_total_tokens"] if metric_basis == "MEASURED_PROVIDER_TOKENS" else r["estimated_tokens_chars4"]) for r in fail]

    total_sum = sum(metric_vals)
    success_cnt = len(succ)
    return {
        "schema_version": "1.0.0",
        "total_tasks": len(parsed),
        "completed_success": success_cnt,
        "failed_tasks": len(fail),
        "metric_basis": metric_basis,
        "actual_telemetry_count": len(all_actual),
        "mean_tokens": round(statistics.mean(metric_vals), 2) if metric_vals else None,
        "median_tokens": round(statistics.median(metric_vals), 2) if metric_vals else None,
        "p90_tokens": _percentile_90(metric_vals),
        "cost_per_successful_task_tokens": round(total_sum / success_cnt, 2) if success_cnt > 0 else None,
        "quality_adjusted_token_cost": round(statistics.mean(succ_vals) / (success_cnt / len(parsed)), 2) if (succ_vals and parsed) else None,
        "failed_task_token_waste": round(sum(fail_vals), 2),
        "records": parsed,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Non-double-counted token accounting aggregator.")
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    rows = json.loads(open(args.input, "r", encoding="utf-8").read())
    print(json.dumps(aggregate_token_efficiency(rows), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
