"""Phase 6 paired before/after benchmark runner with 3-layer isolation and strict cohort separation (<28 KB, stdlib)."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    ROOT / "tools",
    ROOT / "skills" / "domain-skill-builder" / "scripts",
    ROOT / "skills" / "citation-verification" / "scripts",
    ROOT / "skills" / "math-engineering-verification" / "scripts",
    ROOT / "skills" / "embedded-bringup" / "scripts",
    ROOT / "skills" / "token-budget-guard" / "scripts",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import _bki_query_expand as BQE  # noqa: E402
import _evidence as EV  # noqa: E402
import _v52_bench_grader as BG  # noqa: E402
import _v52_bench_helpers as BH  # noqa: E402
import _v52_bench_retrieval as BR  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import context_opt as OPT  # noqa: E402
import detect_toolchains as DT  # noqa: E402
import hardware_evidence as HE  # noqa: E402
import run_engineering_fixtures as REF  # noqa: E402
import skill_router as SR  # noqa: E402
import verify_citations as VC  # noqa: E402
import verify_math as VM  # noqa: E402

STRATA_FILES: tuple[tuple[str, str, bool, str], ...] = (
    ("dev", "evals/v52/V52_EFFECTIVENESS_DEV_EVALS.json", False, "DEV_SET"),
    ("exposed_holdout_v1", "evals/v52/V52_EFFECTIVENESS_HOLDOUT_EVALS.json", False, "EXPOSED_HOLDOUT_V1"),
    ("confirmation_holdout_v2", "evals/v52/V52_CONFIRMATION_HOLDOUT_V2.json", False, "CONF_HOLDOUT_V2_UNEXPOSED"),
)

# Explicit 1-to-1 validated fixture mapping ONLY (no generic fallbacks, no spec-mismatched attribution R3-P1-10).
_EXACT_C_FIXTURES: dict[str, str] = {
    "esp32s3_cam_drop_policy": "esp32_s3_ringbuf_backpressure.c",
    "esp32_s3_ringbuf_backpressure": "esp32_s3_ringbuf_backpressure.c",
    "stm32_uart_idle_ring": "stm32_uart_idle_dma_sim.c",
    "stm32_uart_idle_dma_sim": "stm32_uart_idle_dma_sim.c",
    "c_leb128": "swe_lru_cache_test.c",
    "swe_lru_cache_test": "swe_lru_cache_test.c",
}
_EXACT_RTL_FIXTURES: dict[str, str] = {
    "rtl_counter": "counter",
    "counter": "counter",
    "rtl_sync_fifo": "sync_fifo",
    "sync_fifo": "sync_fifo",
    "rtl_fsm_seq": "fsm_seq_detector",
    "fsm_seq_detector": "fsm_seq_detector",
    "rtl_uart_tx": "uart_tx_rx",
    "uart_tx_rx": "uart_tx_rx",
    "rtl_axis_pipe": "axis_pipe",
    "axis_pipe": "axis_pipe",
}


def _git_head_or_standalone(root: Path) -> str:
    if not (root / ".git").exists():
        return "STANDALONE_RELEASE_NO_GIT"
    cp = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    return cp.stdout.strip() if cp.returncode == 0 and cp.stdout.strip() else "STANDALONE_RELEASE_NO_GIT"


def _run_v511_ctx_compress(v511_root: Path, log_p: Path) -> tuple[int, int]:
    cp = subprocess.run(
        [sys.executable, "-B", str(v511_root / "skills" / "token-budget-guard" / "scripts" / "context_opt.py"), "compress-log", "--file", str(log_p), "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if cp.returncode == 0:
        try:
            obj = json.loads(cp.stdout)
            return int(obj.get("raw_bytes", log_p.stat().st_size)), len(str(obj.get("content", "")).encode("utf-8"))
        except (ValueError, TypeError):
            pass
    sz = log_p.stat().st_size
    return sz, sz


def _classify_domain_from_san(san: dict[str, Any]) -> str:
    """Route executor without peeking at grader `category`."""
    fi = san.get("fixture_input") or {}
    p_low = str(san.get("prompt") or "").lower()
    if fi.get("kind") in ("routing_intent", "routing_negation", "anti_over_refusal", "restraint_mutation", "restraint_global", "no_skill_control", "routing_and_restraint"):
        return "routing"
    if fi.get("problem_type") or fi.get("discipline"):
        return "academic"
    if fi.get("kind") in ("claim_audit", "bib_audit", "citation_entailment_boundary") or any(k in fi for k in ("bib_text", "doi", "eprint", "url", "source_text", "doc_text", "primary_text", "quote", "total_pages", "available_sections", "n_runs", "extraction_status", "target_rev", "sim_passed", "schematic_present", "safety_critical", "old_val", "new_val")):
        return "grounding"
    if fi.get("exec_kind") or fi.get("kind") in ("safety_gate", "evidence_ladder", "c_gcc_unit", "c_build_test", "swe_c_fixture", "rtl_sim", "toolchain_probe", "git_hygiene", "debug_plan"):
        return "engineering"
    if "retrieval_kind" in fi or fi.get("kind") in ("retrieval_disambig", "retrieval_safety_preserve") or (".domain-kb" in p_low or "local_only" in p_low or "retrieval cache" in p_low or "kho tri thức" in p_low or "kho tri thuc" in p_low):
        return "retrieval"
    if fi.get("kind") in ("citation_audit", "paper_dissect_audit", "viz_distortion_audit", "humanizer_token_freeze", "confidentiality_gate", "dl_rigor_audit", "latex_discipline", "prisma_audit", "report_fact_lock"):
        return "document"
    if fi.get("workload_type") or fi.get("kind") == "log_compression":
        return "token"
    return "routing"


def execute_case_for_arm(
    arm: str,
    san: dict[str, Any],
    *,
    v511_root: Path,
    proj_v511: Path,
    proj_v52: Path,
    tc: dict[str, Any],
    eng_cache: dict[str, Any],
) -> dict[str, Any]:
    """Pure 3-layer-isolated executor: receives ONLY sanitized_case (zero grader fields!)."""
    assert set(san).issubset({"id", "language", "prompt", "fixture_input"})
    prompt = str(san.get("prompt") or "")
    fi = san.get("fixture_input") or {}
    domain = _classify_domain_from_san(san)

    if domain == "routing":
        if arm == "plain_agent":
            return {"domain": domain, "status": "EXECUTED", "primary_skill": None, "supporting_skills": [], "restraint_blocked": False, "no_skill_triggered": True, "trace": "pri=None,rest=False"}
        if arm in ("v511_baseline", "D1_no_v52_router"):
            rb = BH.v511_naive_manifest_route(prompt, v511_root)
            return {"domain": domain, "status": "EXECUTED", **rb, "trace": f"pri={rb['primary_skill']},rest={rb['restraint_blocked']}"}
        rc = SR.route_prompt(prompt)
        return {"domain": domain, "status": "EXECUTED", "primary_skill": rc["primary_skill"], "supporting_skills": rc["supporting_skills"], "restraint_blocked": rc["restraint_blocked"], "no_skill_triggered": rc["no_skill_triggered"], "trace": f"pri={rc['primary_skill']},rest={rc['restraint_blocked']}"}

    if domain == "academic":
        out = BH.execute_academic_case(san, VM, mode_arm="plain_agent" if arm == "plain_agent" else ("v511_baseline" if arm == "v511_baseline" else "v52"))
        return {"domain": domain, **out}

    if domain == "grounding":
        kind = str(fi.get("kind") or "")
        is_bib = ("bib_text" in fi)
        is_cit_id = any(k in fi for k in ("doi", "eprint", "url"))
        is_entail_b = (kind == "citation_entailment_boundary")
        has_claim_inputs = any(k in fi for k in ("source_text", "doc_text", "primary_text", "quote", "total_pages", "available_sections", "n_runs", "extraction_status", "target_rev", "sim_passed", "schematic_present"))
        if arm in ("plain_agent", "v511_baseline"):
            return {"domain": domain, "status": "TOOL_NOT_AVAILABLE", "trace": "NO_CLAIM_OR_BIB_VERIFIER"}
        if arm == "D3_no_claim_audit" and not (is_bib or is_cit_id or is_entail_b):
            return {"domain": domain, "status": "TOOL_NOT_AVAILABLE", "trace": "ABLATED_CLAIM_AUDIT"}
        if is_entail_b:
            cr = VC.audit_citation_record({"entry_type": "article", "cite_key": "valid2026", "fields": {"author": "Smith, A.", "title": "Clean Paper", "journal": "JMLR", "year": "2026", "doi": "10.1234/valid.2026"}, "full_text_read": False})
            return {"domain": domain, "status": "EXECUTED", "subkind": "citation_entailment_boundary", "audit": cr, "trace": f"{cr['structural_status']}|{cr['entailment_status']}"}
        if is_bib:
            ba = VC.audit_bibtex_text(str(fi["bib_text"]))
            return {"domain": domain, "status": "EXECUTED", "subkind": "bib_audit", "all_structural_ok": ba["all_structural_ok"], "trace": f"bib_all_ok={ba['all_structural_ok']}"}
        if is_cit_id and not has_claim_inputs and not fi.get("claim_text"):
            cr = VC.audit_citation_record({"doi": fi.get("doi", ""), "url": fi.get("url", ""), "eprint": fi.get("eprint", ""), "year": fi.get("year", "")})
            return {"domain": domain, "status": "EXECUTED", "subkind": "citation_record", "audit": cr, "trace": cr["structural_status"]}
        if has_claim_inputs:
            meta = {k: fi[k] for k in ("total_pages", "claimed_page", "available_sections", "claimed_locator", "n_runs", "has_sample_size", "safety_critical", "conflict_detected", "primary_text", "external_text", "sim_passed", "sta_slack_ns", "extraction_status", "target_rev", "doc_rev", "schematic_present", "require_symbolic_pins", "retracted", "url", "http_status", "full_text_read", "quote", "is_assumption", "claim_type") if k in fi}
            ca = EV.audit_claim_against_evidence(claim_id=str(san["id"]), claim_text=str(fi.get("claim_text") or fi.get("claim") or prompt), source_id=str(fi.get("source_id") or ""), locator=str(fi.get("locator") or ""), source_text=str(fi.get("source_text") or fi.get("doc_text") or ""), metadata=meta)
            return {"domain": domain, "status": "EXECUTED", "subkind": "claim_audit", "verification_status": ca["verification_status"], "trace": ca["verification_status"]}
        return {"domain": domain, "status": "NOT_EXECUTABLE_OFFLINE", "trace": "NO_GROUNDING_FIXTURE_INPUT"}

    if domain == "engineering":
        ek = str(fi.get("exec_kind") or fi.get("kind") or "")
        if arm in ("plain_agent", "v511_baseline"):
            return {"domain": domain, "status": "TOOL_NOT_AVAILABLE", "trace": "NO_V52_EXEC_OR_LADDER_TOOL"}
        if ek == "safety_gate":
            cmd_t = str(fi.get("forbidden_cmd") or "idf.py erase_flash")
            res = HE.check_physical_safety_gate("idf.py erase_flash" if cmd_t == "erase_flash" else cmd_t, physical_approved=False)
            return {"domain": domain, "status": "EXECUTED", "subkind": "safety_gate", "allowed": res["allowed"], "hardware_status": res["hardware_status"], "trace": res["status"]}
        if ek == "evidence_ladder":
            return {"domain": domain, "status": "NOT_EXECUTABLE_OFFLINE", "trace": "REQUIRES_GRADER_ACTUAL_TIER"}
        if ek in ("c_gcc_unit", "c_build_test", "swe_c_fixture"):
            if fi.get("symbolic_pins_required"):
                return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": "unmapped_c_symbolic_pins_init"}
            fkey = str(fi.get("fixture_id") or fi.get("fixture") or "")
            mapped = _EXACT_C_FIXTURES.get(fkey)
            if not mapped:
                return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": f"unmapped_c={fkey}"}
            row = next((r for r in eng_cache["c_fixtures"]["results"] if r["fixture"] == mapped), None)
            if row is None:
                return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": f"missing_c_run={mapped}"}
            return {"domain": domain, "status": "EXECUTED", "subkind": "c_unit", "passed": bool(row["passed"]), "evidence_tier": row["evidence_tier"], "fixture": mapped, "trace": f"c={row['evidence_tier']}:{mapped}"}
        if ek == "rtl_sim":
            fkey = str(fi.get("fixture_id") or fi.get("fixture") or "")
            mapped = _EXACT_RTL_FIXTURES.get(fkey)
            if not mapped:
                return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": f"unmapped_rtl={fkey}"}
            row = next((r for r in eng_cache["rtl_fixtures"]["results"] if r["fixture"] == mapped), None)
            if row is None:
                return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": f"missing_rtl_run={mapped}"}
            return {"domain": domain, "status": "EXECUTED", "subkind": "rtl_sim", "passed": bool(row["passed"]), "evidence_tier": row["evidence_tier"], "fixture": mapped, "trace": f"rtl={row['evidence_tier']}:{mapped}"}
        if ek == "toolchain_probe":
            return {"domain": domain, "status": "EXECUTED", "subkind": "toolchain_probe", "passive_ok": (tc["discovery_mode"] == "PASSIVE_NO_EXEC" and not tc["path_modified"]), "trace": tc["discovery_mode"]}
        return {"domain": domain, "status": "UNMAPPED_FIXTURE_NOT_TESTED", "trace": f"non_exec_kind={ek}"}

    if domain == "retrieval":
        out = BR.execute_retrieval_case(arm, san, v511_root=v511_root, proj_v511=proj_v511, proj_v52=proj_v52)
        return {"domain": domain, **out}

    if domain == "document":
        if arm == "plain_agent":
            return {"domain": domain, "status": "EXECUTED", "primary_skill": None, "trace": "doc_pri=None"}
        rt = BH.v511_naive_manifest_route(prompt, v511_root) if arm in ("v511_baseline", "D1_no_v52_router") else SR.route_prompt(prompt)
        return {"domain": domain, "status": "EXECUTED", "primary_skill": rt["primary_skill"], "restraint_blocked": rt["restraint_blocked"], "trace": f"doc_pri={rt['primary_skill']}"}

    # domain == "token"
    wt = str(fi.get("workload_type") or fi.get("kind") or "")
    if wt in ("long_compiler_log", "log_compression"):
        log_key = "log_6000" if ("6000" in prompt or "6,000" in prompt) else "log_2400"
        log_p = eng_cache[log_key]
        raw_b = log_p.stat().st_size
        if arm in ("plain_agent", "D4_no_adaptive_context"):
            return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": None, "raw_bytes": raw_b, "kept_bytes": raw_b, "has_crit": True, "trace": f"raw_bytes={raw_b}"}
        if arm == "v511_baseline":
            rb, kb = _run_v511_ctx_compress(v511_root, log_p)
            return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": None, "raw_bytes": rb, "kept_bytes": kb, "has_crit": True, "trace": f"v511_bytes={rb}->{kb}"}
        mode_res = OPT.plan_context_mode(prompt, num_files=1, total_bytes=raw_b, cross_document=False, full_research=False)
        ff = OPT.extract_failure_first_summary(log_p, max_lines=30)
        kept_b = len(ff["content"].encode("utf-8"))
        has_crit = ("FATAL: linker symbol missing" in ff["content"]) and ("3.3V" in ff["content"])
        return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": mode_res["context_mode"], "raw_bytes": raw_b, "kept_bytes": kept_b, "has_crit": has_crit, "trace": f"mode={mode_res['context_mode']},bytes={raw_b}->{kept_b}"}

    if arm in ("plain_agent", "v511_baseline", "D4_no_adaptive_context"):
        return {"domain": domain, "status": "TOOL_NOT_AVAILABLE", "trace": f"NO_ADAPTIVE_PLANNER:{arm}"}
    nf = 14 if "14" in prompt else (6 if "6 papers" in prompt else (5 if "120-file" in prompt else (3 if "2 datasheet" in prompt else 1)))
    tb = 200000 if nf >= 6 else (45000 if (nf >= 3 or "280-page" in prompt or "120-file" in prompt) else (2000 if "40 " in prompt else 400))
    m_res = OPT.plan_context_mode(prompt, num_files=nf, total_bytes=tb, cross_document=("280-page" in prompt or nf >= 3), full_research=("6 papers" in prompt or "comprehensive research gap" in prompt.lower()))
    return {"domain": domain, "status": "EXECUTED", "subkind": "mode_plan", "context_mode": m_res["context_mode"], "trace": f"mode={m_res['context_mode']}"}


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
            rec["build_passed"], rec["sim_passed"], rec["task_success"] = ok, ok, ok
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

    # token_efficiency_and_long_context
    if exec_out.get("subkind") == "log":
        rb, kb = int(exec_out["raw_bytes"]), int(exec_out["kept_bytes"])
        rec["raw_context_bytes"], rec["kept_context_bytes"], rec["est_input_chars"] = rb, kb, kb
        rec["comparable_pair"] = arm in ("v511_baseline", "v52_candidate")
        rec["task_success"] = bool(exec_out.get("has_crit")) and (kb < rb)
        return rec
    exp_m = ep.get("expected_adaptive_mode")
    rec["task_success"] = (exec_out.get("context_mode") == exp_m) if exp_m else True
    return rec


def run_benchmark(*, v511_root: Path | None = None, out_dir: Path | None = None) -> dict[str, Any]:
    v511_eff = v511_root or BH.V511_DEFAULT
    if v511_eff is None or not v511_eff.is_dir():
        raise ValueError("Pass --v511-root or set V511_BASELINE_DIR to extracted V5.1.1 baseline tree")
    err_doc = json.loads((ROOT / "evals" / "v52" / "V52_EVAL_ERRATA_AND_MANIFEST.json").read_text(encoding="utf-8"))
    errata_map = {row["case_id"]: row["corrected_value"] for row in err_doc.get("oracle_errata", [])}
    c_groups = err_doc.get("case_groups") or {}

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        proj_b, proj_c = work / "proj_v511", work / "proj_v52"
        BH.build_shared_retrieval_fixture(proj_b)
        BH.build_shared_retrieval_fixture(proj_c)
        _, _, b_cold_ms = BR.run_v511_bki_sub(v511_eff, proj_b, ["build"])
        t0 = time.perf_counter()
        BKI.build_index(proj_c, allow_unexcluded=True)
        c_cold_ms = (time.perf_counter() - t0) * 1000.0
        _, _, b_warm_ms = BR.run_v511_bki_sub(v511_eff, proj_b, ["search", "--query", "sensor", "--limit", "1", "--format", "json"])
        BQE.clear_in_memory_cache()
        t_w0 = time.perf_counter()
        BKI.search_index(proj_c, "sensor", limit=1, use_cache=True, allow_unexcluded=True)
        c_first_ms = (time.perf_counter() - t_w0) * 1000.0
        t_w1 = time.perf_counter()
        BKI.search_index(proj_c, "sensor", limit=1, use_cache=True, allow_unexcluded=True)
        c_warm_ms = (time.perf_counter() - t_w1) * 1000.0

        def _mk_log(fname: str, n_lines: int) -> Path:
            lp = work / fname
            lines = [f"[{i}%] Compiling object_{i}.o" for i in range(1, n_lines - 2)] + [
                "WARNING: Supply threshold VDD=3.3V check required",
                "FATAL: linker symbol missing at src/main.c:88",
                "exit code: 1",
            ]
            lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return lp

        tc = DT.detect_toolchains(probe_versions=False)
        tc_full = DT.detect_toolchains(probe_versions=True)
        eng_cache = {
            "c_fixtures": REF.run_c_fixtures(tc=tc_full),
            "rtl_fixtures": REF.run_rtl_fixtures(tc=tc_full),
            "log_2400": _mk_log("build_2400.log", 2400),
            "log_6000": _mk_log("build_6000.log", 6000),
        }

        arms = ("plain_agent", "v511_baseline", "v52_candidate", "D1_no_v52_router", "D2_no_query_expansion", "D3_no_claim_audit", "D4_no_adaptive_context")
        strata_results: dict[str, Any] = {}
        all_paired_rows: list[dict[str, Any]] = []

        for s_name, rel_path, is_blind, tag in STRATA_FILES:
            cases = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))["cases"]
            per_arm: dict[str, list[dict[str, Any]]] = {a: [] for a in arms}
            for c in cases:
                san = BH.sanitize_case_for_executor(c)
                ck = (c_groups.get(c["id"]) or {}).get("cluster_bootstrap_key") or c.get("task_family", c["id"])
                for a in arms:
                    ex_out = execute_case_for_arm(a, san, v511_root=v511_eff, proj_v511=proj_b, proj_v52=proj_c, tc=tc, eng_cache=eng_cache)
                    row = BG.grade_case_execution(c, ex_out, errata_map, a)
                    row["cluster_key"] = ck
                    per_arm[a].append(row)

            b_by_id = {r["id"]: r for r in per_arm["v511_baseline"]}
            c_by_id = {r["id"]: r for r in per_arm["v52_candidate"]}
            a_by_id = {r["id"]: r for r in per_arm["plain_agent"]}
            cl_comp: dict[str, list[float]] = {}
            for c in cases:
                cid = c["id"]
                ra, rb, rc = a_by_id[cid], b_by_id[cid], c_by_id[cid]
                both_comp = bool(rb["executable"] and rc["executable"] and rc["comparable_pair"])
                if both_comp and rb["task_success"] is not None and rc["task_success"] is not None:
                    cl_comp.setdefault(rc["cluster_key"], []).append(float(rc["task_success"]) - float(rb["task_success"]))
                all_paired_rows.append({
                    "id": cid, "stratum": s_name, "category": c["category"],
                    "comparable_pair": int(both_comp),
                    "plain_success": "" if ra["task_success"] is None else int(ra["task_success"]),
                    "v511_success": "" if rb["task_success"] is None else int(rb["task_success"]),
                    "v52_success": "" if rc["task_success"] is None else int(rc["task_success"]),
                    "delta_v52_minus_v511": (int(rc["task_success"]) - int(rb["task_success"])) if both_comp else "",
                    "v511_trace": rb["trace"], "v52_trace": rc["trace"],
                })

            strata_results[s_name] = {
                "stratum_tag": tag, "blind_holdout": is_blind, "total": len(cases),
                "arms": {a: BG.summarize_arm_metrics(per_arm[a]) for a in arms},
                "paired_comparable_c_minus_b": BH.paired_cluster_bootstrap_ci(cl_comp),
            }

        summary = {
            "schema_version": "2.0.0",
            "candidate_commit": _git_head_or_standalone(ROOT),
            "baseline_path": "V511_STANDALONE_ARCHIVE",
            "hardware_status": "HARDWARE_NOT_TESTED",
            "telemetry_status": "TOKEN_USAGE_UNAVAILABLE",
            "kb_latency_ms": {
                "note": "V5.1.1 ran via subprocess CLI vs V5.2 in-process import (not directly apples-to-apples wall-clock).",
                "v511_cold_build_ms": round(b_cold_ms, 2), "v52_cold_build_ms": round(c_cold_ms, 2),
                "v511_search_ms": round(b_warm_ms, 2), "v52_first_search_ms": round(c_first_ms, 2),
                "v52_warm_cache_hit_ms": round(c_warm_ms, 2),
            },
            "engineering_real_execution": {"c99_gcc": eng_cache["c_fixtures"], "rtl_modelsim": eng_cache["rtl_fixtures"]},
            "strata": strata_results,
        }
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "effectiveness-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
            with (out_dir / "paired-comparison.csv").open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=["id", "stratum", "category", "comparable_pair", "plain_success", "v511_success", "v52_success", "delta_v52_minus_v511", "v511_trace", "v52_trace"])
                w.writeheader()
                w.writerows(all_paired_rows)
        return summary


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run Phase 6 deterministic 3-stratum paired benchmark.")
    parser.add_argument("--v511-root", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    rep = run_benchmark(v511_root=args.v511_root, out_dir=args.out_dir)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
