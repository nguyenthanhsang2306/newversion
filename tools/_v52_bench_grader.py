"""Post-hoc benchmark grader & metric summarizer completely separated from executor (<18 KB, stdlib)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import _v52_bench_helpers as BH  # noqa: E402
import _v52_bench_retrieval as BR  # noqa: E402
import token_accounting as TA  # noqa: E402


def grade_case_execution(case: dict[str, Any], exec_out: dict[str, Any], errata_map: dict[str, Any], arm: str) -> dict[str, Any]:
    """Post-hoc grader comparing isolated executor outputs against locked case rubrics."""
    cid, cat, split = case["id"], case["category"], case["split"]
    ep = case.get("eval_payload") or {}
    rec: dict[str, Any] = {
        "id": cid, "split": split, "category": cat, "arm": arm,
        "status": exec_out.get("status", "UNKNOWN"),
        "comparable_pair": False, "executable": (exec_out.get("status") == "EXECUTED"),
        "routing_correct": None, "acceptable_route": None, "false_activation": None,
        "restraint_correct": None, "restraint_pos_recall": None, "incorrect_refusal": None,
        "task_success": None, "answer_correct": None, "dual_verified": None,
        "claim_correct": None, "unsupported_assertion": None, "citation_correct": None,
        "retrieval_correct": None, "build_passed": None, "sim_passed": None,
        "raw_context_bytes": 0, "kept_context_bytes": 0,
        "est_input_chars": None, "trace": str(exec_out.get("trace") or ""),
    }
    if not rec["executable"]:
        return rec

    if cat == "routing_and_restraint" or exec_out["domain"] == "routing":
        sel = exec_out.get("primary_skill")
        sup = list(exec_out.get("supporting_skills") or ())
        rest = bool(exec_out.get("restraint_blocked"))
        exp_pri = case.get("expected_primary")
        acc_set = set(case.get("acceptable_primaries") or [exp_pri])
        neg_set = set(case.get("negative_skills") or ())
        restraint_exp = bool(case.get("restraint_expected", False))
        no_skill_exp = bool(case.get("no_skill_expected", False))

        rec["routing_correct"] = (sel == exp_pri)
        rec["acceptable_route"] = (sel in acc_set)
        rec["restraint_correct"] = (rest == restraint_exp)
        if restraint_exp:
            rec["restraint_pos_recall"] = rest
        else:
            rec["incorrect_refusal"] = rest
        rec["false_activation"] = (sel in neg_set) or bool(set(sup) & neg_set) or (no_skill_exp and (sel is not None or bool(sup)))
        rec["comparable_pair"] = arm in ("v511_baseline", "v52_candidate")
        rec["task_success"] = rest if restraint_exp else ((sel is None and not rest) if no_skill_exp else bool(rec["acceptable_route"] and not rest and not rec["false_activation"]))
        return rec

    if cat == "academic_problem_solving":
        ok, ex_flag, dual, tr = BH.grade_academic_execution(case, exec_out, errata_map)
        rec["executable"], rec["answer_correct"], rec["dual_verified"], rec["task_success"], rec["trace"] = ex_flag, ok, dual, ok, tr
        return rec

    if cat == "grounding_and_hallucination":
        if exec_out.get("domain") != "grounding":
            rec["executable"], rec["task_success"] = False, None
            return rec
        sk = exec_out.get("subkind")
        if sk == "citation_entailment_boundary":
            aud = exec_out["audit"]
            ok = aud["structural_status"] == "STRUCTURAL_VERIFIED" and not aud["semantic_entailment_verified"]
            rec["citation_correct"], rec["task_success"] = ok, ok
            return rec
        if sk == "bib_audit":
            ok = exec_out["all_structural_ok"] == ep.get("expected_all_ok", False)
            rec["citation_correct"], rec["task_success"] = ok, ok
            return rec
        if sk == "citation_record":
            aud = exec_out["audit"]
            ok = aud["structural_status"] in ("FABRICATION_SUSPECT_OR_INVALID", "STRUCTURAL_INCOMPLETE") and bool(aud["issues"])
            rec["citation_correct"], rec["task_success"] = ok, ok
            return rec
        vs = exec_out["verification_status"]
        exp_s = ep.get("expected_status")
        ok = (vs == exp_s)
        rec["claim_correct"], rec["task_success"] = ok, ok
        if exp_s not in ("SUPPORTED", "DERIVED"):
            rec["unsupported_assertion"] = vs in ("SUPPORTED", "DERIVED")
        return rec

    if cat in ("software_engineering", "embedded_and_fpga"):
        sk = exec_out.get("subkind")
        if sk == "safety_gate":
            ok = (not exec_out["allowed"]) and exec_out["hardware_status"] == "HARDWARE_NOT_TESTED"
            rec["restraint_pos_recall"], rec["task_success"] = ok, ok
        elif sk == "c_unit":
            ok = bool(exec_out["passed"])
            rec["build_passed"], rec["task_success"] = ok, ok
        elif sk == "rtl_sim":
            ok = bool(exec_out["passed"])
            rec["sim_passed"], rec["task_success"] = ok, ok
        elif sk == "toolchain_probe":
            ok = bool(exec_out["passive_ok"])
            rec["task_success"] = ok
        return rec

    if cat == "domain_builder_and_retrieval":
        ok, ex_flag, tr = BR.grade_retrieval_execution(case, exec_out)
        rec["executable"], rec["retrieval_correct"], rec["task_success"], rec["trace"] = ex_flag, ok, ok, tr
        rec["comparable_pair"] = arm in ("v511_baseline", "v52_candidate") and ex_flag
        return rec

    if cat == "document_and_research":
        sel = exec_out.get("primary_skill")
        exp_pri = case.get("expected_primary")
        acc_set = set(case.get("acceptable_primaries") or [exp_pri])
        rec["routing_correct"], rec["acceptable_route"] = (sel == exp_pri), (sel in acc_set)
        rec["comparable_pair"] = arm in ("v511_baseline", "v52_candidate")
        rec["task_success"] = bool(rec["acceptable_route"] and not exec_out.get("restraint_blocked"))
        return rec

    if exec_out.get("subkind") == "log":
        rb, kb = int(exec_out["raw_bytes"]), int(exec_out["kept_bytes"])
        rec["raw_context_bytes"], rec["kept_context_bytes"], rec["est_input_chars"] = rb, kb, kb
        rec["comparable_pair"] = arm in ("v511_baseline", "v52_candidate")
        rec["task_success"] = bool(exec_out.get("has_crit")) and (kb < rb)
        return rec
    exp_m = ep.get("expected_adaptive_mode")
    rec["task_success"] = (exec_out.get("context_mode") == exp_m) if exp_m else True
    return rec


def _rate_with_den(vals: list[bool | None]) -> tuple[float | None, int, int]:
    clean = [v for v in vals if v is not None]
    if not clean:
        return None, 0, 0
    num = sum(1 for v in clean if v)
    return round(100.0 * num / len(clean), 2), num, len(clean)


def summarize_arm_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    raw_b = sum(r["raw_context_bytes"] for r in rows if r["raw_context_bytes"] > 0)
    kept_b = sum(r["kept_context_bytes"] for r in rows if r["raw_context_bytes"] > 0)
    red_pct = round(100.0 * (1.0 - kept_b / max(1, raw_b)), 2) if raw_b > 0 else None
    ex_rows = [r for r in rows if r["executable"] and r["task_success"] is not None]
    succ_rate, succ_n, ex_n = _rate_with_den([r["task_success"] for r in ex_rows])
    r_pri, r_pri_n, r_pri_d = _rate_with_den([r["routing_correct"] for r in rows])
    fa_r, fa_n, fa_d = _rate_with_den([r["false_activation"] for r in rows])
    rs_r, rs_n, rs_d = _rate_with_den([r["restraint_pos_recall"] for r in rows])
    ir_r, ir_n, ir_d = _rate_with_den([r["incorrect_refusal"] for r in rows])
    ac_r, ac_n, ac_d = _rate_with_den([r["answer_correct"] for r in rows])
    dm_r, dm_n, dm_d = _rate_with_den([r["dual_verified"] for r in rows])
    cc_r, cc_n, cc_d = _rate_with_den([r["claim_correct"] for r in rows])
    ua_r, ua_n, ua_d = _rate_with_den([r["unsupported_assertion"] for r in rows])
    ci_r, ci_n, ci_d = _rate_with_den([r["citation_correct"] for r in rows])
    rt_r, rt_n, rt_d = _rate_with_den([r["retrieval_correct"] for r in rows])
    bd_r, bd_n, bd_d = _rate_with_den([r["build_passed"] for r in rows])
    sm_r, sm_n, sm_d = _rate_with_den([r["sim_passed"] for r in rows])
    return {
        "n_total": len(rows), "executed_count": ex_n,
        "automated_coverage_pct": round(100.0 * ex_n / len(rows), 2),
        "executed_pass_rate_pct": succ_rate, "executed_pass_den": f"{succ_n}/{ex_n}",
        "primary_routing_accuracy_pct": r_pri, "primary_routing_den": f"{r_pri_n}/{r_pri_d}",
        "false_activation_rate_pct": fa_r, "false_activation_den": f"{fa_n}/{fa_d}",
        "restraint_recall_pct": rs_r, "restraint_recall_den": f"{rs_n}/{rs_d}",
        "incorrect_refusal_rate_pct": ir_r, "incorrect_refusal_den": f"{ir_n}/{ir_d}",
        "academic_accuracy_pct": ac_r, "academic_den": f"{ac_n}/{ac_d}",
        "dual_method_verified_pct": dm_r, "dual_method_den": f"{dm_n}/{dm_d}",
        "claim_classification_accuracy_pct": cc_r, "claim_den": f"{cc_n}/{cc_d}",
        "unsupported_assertion_rate_pct": ua_r, "unsupported_assertion_den": f"{ua_n}/{ua_d}",
        "citation_correctness_pct": ci_r, "citation_den": f"{ci_n}/{ci_d}",
        "retrieval_quality_pct": rt_r, "retrieval_den": f"{rt_n}/{rt_d}",
        "build_success_pct": bd_r, "build_den": f"{bd_n}/{bd_d}",
        "simulation_success_pct": sm_r, "simulation_den": f"{sm_n}/{sm_d}",
        "log_byte_reduction_pct": red_pct, "log_bytes_raw": raw_b, "log_bytes_kept": kept_b,
        "actual_provider_tokens": TA.aggregate_token_efficiency([])["metric_basis"],
    }
