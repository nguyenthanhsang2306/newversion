"""Provider vs estimated token accounting without double counting or cohort pollution (<20 KB, stdlib)."""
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
_CHAR_KEYS: tuple[str, ...] = (
    "system_instruction_chars",
    "skill_description_chars",
    "loaded_skill_body_chars",
    "loaded_reference_chars",
    "user_prompt_chars",
    "tool_io_chars",
    "model_output_chars",
    "retry_extra_chars",
)


def _require_nonneg_int(val: Any, name: str, *, allow_none: bool = False) -> int | None:
    if val is None:
        if allow_none:
            return None
        raise ValueError(f"{name} is required")
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"{name} must be a non-negative integer, got {val!r}")
    return int(val)


def summarize_task_tokens(record: dict[str, Any]) -> dict[str, Any]:
    """Compute strict non-double-counted token accounting separating measured, estimated, and unavailable cohorts."""
    if not isinstance(record, dict):
        raise ValueError("Token record must be a dict")
    tid = str(record.get("task_id") or "").strip()
    if not tid:
        raise ValueError("task_id must be a non-empty string")
    succ = record.get("success")
    if not isinstance(succ, bool):
        raise ValueError(f"success must be strict bool for {tid}, got {succ!r}")

    # Always validate supplied optional provider & bool fields even when full telemetry is absent (R3-P2-04).
    cached_val = _require_nonneg_int(record.get("provider_cached_tokens"), "provider_cached_tokens", allow_none=True)
    p_tot_raw = _require_nonneg_int(record.get("provider_total_tokens"), "provider_total_tokens", allow_none=True)
    if "tool_io_includes_retries" in record and record["tool_io_includes_retries"] is not None:
        if not isinstance(record["tool_io_includes_retries"], bool):
            raise ValueError(f"{tid}: tool_io_includes_retries must be strict bool, got {record['tool_io_includes_retries']!r}")

    has_in = "provider_input_tokens" in record and record.get("provider_input_tokens") is not None
    has_out = "provider_output_tokens" in record and record.get("provider_output_tokens") is not None
    if has_in != has_out:
        raise ValueError(f"{tid}: partial provider telemetry (both provider_input_tokens and provider_output_tokens required)")

    if has_in and has_out:
        p_in = _require_nonneg_int(record["provider_input_tokens"], "provider_input_tokens")
        p_out = _require_nonneg_int(record["provider_output_tokens"], "provider_output_tokens")
        assert p_in is not None and p_out is not None
        cached = cached_val
        if cached is not None and cached > p_in:
            raise ValueError(f"{tid}: provider_cached_tokens ({cached}) exceeds provider_input_tokens ({p_in})")
        uncached_in = (p_in - cached) if cached is not None else None
        if p_tot_raw is not None and p_tot_raw != (p_in + p_out):
            raise ValueError(f"{tid}: provider_total_tokens ({p_tot_raw}) != input + output ({p_in + p_out})")
        total_actual: int | None = p_tot_raw if p_tot_raw is not None else (p_in + p_out)
        usage_status = "MEASURED_PROVIDER_TOKENS"
    else:
        p_in = p_out = cached = uncached_in = total_actual = None
        usage_status = "TOKEN_USAGE_UNAVAILABLE"

    # Estimate strictly from explicit *_chars fields; NEVER zero-fill absent character counts!
    present_chars = {k: _require_nonneg_int(record[k], k) for k in _CHAR_KEYS if k in record and record[k] is not None}
    if present_chars:
        if record.get("tool_io_includes_retries") is True and present_chars.get("retry_extra_chars", 0) > 0:
            raise ValueError(f"{tid}: tool_io_includes_retries=True conflicts with non-zero retry_extra_chars")
        est_tokens: float | None = round(sum(v for v in present_chars.values() if v is not None) / 4.0, 2)
        est_breakdown = {k.replace("_chars", "_est"): round((v or 0) / 4.0, 2) for k, v in present_chars.items()}
        estimate_status = "ESTIMATED_CHARS_DIV_4"
    else:
        est_tokens = None
        est_breakdown = {}
        estimate_status = "ESTIMATE_UNAVAILABLE"

    retries = _require_nonneg_int(record.get("retries", 0), "retries") or 0
    tool_calls = _require_nonneg_int(record.get("tool_calls", 0), "tool_calls") or 0
    return {
        "task_id": tid,
        "workload": str(record.get("workload") or "unknown"),
        "success": succ,
        "usage_status": usage_status,
        "estimate_status": estimate_status,
        "provider_input_tokens": p_in,
        "provider_cached_tokens": cached,
        "provider_uncached_input_tokens": uncached_in,
        "provider_output_tokens": p_out,
        "provider_total_tokens": total_actual,
        "estimated_tokens_chars4": est_tokens,
        "estimated_breakdown_chars4": est_breakdown,
        "retries": retries,
        "tool_calls": tool_calls,
    }


def _percentile_90(vals: list[float]) -> float | None:
    if len(vals) < 5:
        return None
    s = sorted(vals)
    idx = math.ceil(0.9 * len(s)) - 1
    return round(float(s[max(0, min(len(s) - 1, idx))]), 2)


def _cohort_stats(items: list[tuple[bool, float]]) -> dict[str, Any]:
    if not items:
        return {
            "count": 0, "success_count": 0, "failed_count": 0,
            "mean_tokens": None, "median_tokens": None, "p90_tokens": None,
            "cost_per_successful_task_tokens": None, "quality_adjusted_token_cost": None,
            "failed_task_token_waste": 0.0,
        }
    all_v = [v for _, v in items]
    succ_v = [v for ok, v in items if ok]
    fail_v = [v for ok, v in items if not ok]
    tot = sum(all_v)
    n_tot, n_succ = len(items), len(succ_v)
    return {
        "count": n_tot,
        "success_count": n_succ,
        "failed_count": len(fail_v),
        "mean_tokens": round(statistics.mean(all_v), 2),
        "median_tokens": round(statistics.median(all_v), 2),
        "p90_tokens": _percentile_90(all_v),
        "cost_per_successful_task_tokens": round(tot / n_succ, 2) if n_succ > 0 else None,
        "quality_adjusted_token_cost": round(tot / n_succ, 2) if n_succ > 0 else None,
        "failed_task_token_waste": round(sum(fail_v), 2),
    }


def aggregate_token_efficiency(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate measured and estimated cohorts completely separately (never zero-fill missing measurements)."""
    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for r in records:
        row = summarize_task_tokens(r)
        if row["task_id"] in seen_ids:
            raise ValueError(f"Duplicate task_id in token cohort: {row['task_id']}")
        seen_ids.add(row["task_id"])
        parsed.append(row)

    measured_pairs = [(r["success"], float(r["provider_total_tokens"])) for r in parsed if r["provider_total_tokens"] is not None]
    estimated_pairs = [(r["success"], float(r["estimated_tokens_chars4"])) for r in parsed if r["estimated_tokens_chars4"] is not None]

    measured_stats = _cohort_stats(measured_pairs)
    estimated_stats = _cohort_stats(estimated_pairs)

    n_tot = len(parsed)
    n_meas = len(measured_pairs)
    n_est = len(estimated_pairs)
    if n_tot == 0:
        basis = "TOKEN_USAGE_UNAVAILABLE"
    elif n_meas == n_tot:
        basis = "MEASURED_PROVIDER_TOKENS"
    elif n_meas > 0:
        basis = "MIXED_PARTIAL_TELEMETRY"
    elif n_est > 0:
        basis = "ESTIMATED_CHARS_DIV_4"
    else:
        basis = "TOKEN_USAGE_UNAVAILABLE"

    primary = measured_stats if basis == "MEASURED_PROVIDER_TOKENS" else estimated_stats
    return {
        "schema_version": "1.1.0",
        "total_tasks": n_tot,
        "completed_success": sum(1 for r in parsed if r["success"]),
        "failed_tasks": sum(1 for r in parsed if not r["success"]),
        "metric_basis": basis,
        "actual_telemetry_count": n_meas,
        "unavailable_telemetry_count": n_tot - n_meas,
        "measured_coverage_pct": round(100.0 * n_meas / n_tot, 2) if n_tot else 0.0,
        "estimated_coverage_pct": round(100.0 * n_est / n_tot, 2) if n_tot else 0.0,
        "measured_metrics": measured_stats,
        "estimated_metrics": estimated_stats,
        "mean_tokens": primary["mean_tokens"],
        "median_tokens": primary["median_tokens"],
        "p90_tokens": primary["p90_tokens"],
        "cost_per_successful_task_tokens": primary["cost_per_successful_task_tokens"],
        "quality_adjusted_token_cost": primary["quality_adjusted_token_cost"],
        "failed_task_token_waste": primary["failed_task_token_waste"],
        "total_retries": sum(r["retries"] for r in parsed),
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
