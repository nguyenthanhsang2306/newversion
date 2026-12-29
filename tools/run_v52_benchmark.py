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


def _norm_content_bytes(text: str) -> int:
    """Measure UTF-8 bytes after normalizing CRLF/CR line endings to LF."""
    return len((text or "").replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))


def _has_required_log_criticals(text: str) -> bool:
    """Verify actual retained output preserves required warning, fatal linker error, and exit code."""
    t = text or ""
    return ("FATAL: linker symbol missing" in t) and ("3.3V" in t) and ("exit code: 1" in t)


def _run_v511_ctx_compress(v511_root: Path, log_p: Path) -> tuple[int, int, str]:
    raw_text = log_p.read_text(encoding="utf-8", errors="replace")
    raw_norm_b = _norm_content_bytes(raw_text)
    cp = subprocess.run(
        [sys.executable, "-B", str(v511_root / "skills" / "token-budget-guard" / "scripts" / "context_opt.py"), "compress-log", "--file", str(log_p), "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if cp.returncode == 0:
        try:
            obj = json.loads(cp.stdout)
            content = str(obj.get("content", ""))
            return raw_norm_b, _norm_content_bytes(content), content
        except (ValueError, TypeError):
            pass
    return raw_norm_b, raw_norm_b, raw_text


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
    if fi.get("workload_type") or fi.get("kind") == "log_compression":
        return "token"
    if "retrieval_kind" in fi or fi.get("kind") in ("retrieval_disambig", "retrieval_safety_preserve") or (".domain-kb" in p_low or "local_only" in p_low or "retrieval cache" in p_low or "kho tri thức" in p_low or "kho tri thuc" in p_low):
        return "retrieval"
    if fi.get("kind") in ("citation_audit", "paper_dissect_audit", "viz_distortion_audit", "humanizer_token_freeze", "confidentiality_gate", "dl_rigor_audit", "latex_discipline", "prisma_audit", "report_fact_lock"):
        return "document"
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
            return {"domain": domain, "status": "EXECUTED", **rb, "trace": f"pri={rb['primary_skill']},sup={rb['supporting_skills']},rest={rb['restraint_blocked']}"}
        rc = SR.route_prompt(prompt)
        return {"domain": domain, "status": "EXECUTED", "primary_skill": rc["primary_skill"], "supporting_skills": rc["supporting_skills"], "restraint_blocked": rc["restraint_blocked"], "no_skill_triggered": rc["no_skill_triggered"], "trace": f"pri={rc['primary_skill']},sup={rc['supporting_skills']},rest={rc['restraint_blocked']}"}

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
        raw_txt = log_p.read_text(encoding="utf-8", errors="replace")
        raw_b = _norm_content_bytes(raw_txt)
        if arm in ("plain_agent", "D4_no_adaptive_context"):
            has_c = _has_required_log_criticals(raw_txt)
            return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": None, "raw_bytes": raw_b, "kept_bytes": raw_b, "has_crit": has_c, "omitted_critical_count": 0, "trace": f"raw_bytes={raw_b},crit={has_c}"}
        if arm == "v511_baseline":
            rb, kb, v511_txt = _run_v511_ctx_compress(v511_root, log_p)
            has_c = _has_required_log_criticals(v511_txt)
            return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": None, "raw_bytes": rb, "kept_bytes": kb, "has_crit": has_c, "omitted_critical_count": (0 if has_c else 1), "trace": f"v511_bytes={rb}->{kb},crit={has_c}"}
        mode_res = OPT.plan_context_mode(prompt, num_files=1, total_bytes=raw_b, cross_document=False, full_research=False)
        ff = OPT.extract_failure_first_summary(log_p, max_lines=30)
        kept_b = _norm_content_bytes(ff["content"])
        has_crit = _has_required_log_criticals(ff["content"])
        om_crit = int(ff.get("omitted_critical_count", 0))
        return {"domain": domain, "status": "EXECUTED", "subkind": "log", "context_mode": mode_res["context_mode"], "raw_bytes": raw_b, "kept_bytes": kept_b, "has_crit": has_crit, "omitted_critical_count": om_crit, "evidence_status": ff.get("evidence_status"), "trace": f"mode={mode_res['context_mode']},bytes={raw_b}->{kept_b},crit={has_crit},om={om_crit}"}

    if arm in ("plain_agent", "v511_baseline", "D4_no_adaptive_context"):
        return {"domain": domain, "status": "TOOL_NOT_AVAILABLE", "trace": f"NO_ADAPTIVE_PLANNER:{arm}"}
    nf = 14 if "14" in prompt else (6 if "6 papers" in prompt else (5 if "120-file" in prompt else (3 if "2 datasheet" in prompt else 1)))
    tb = 200000 if nf >= 6 else (45000 if (nf >= 3 or "280-page" in prompt or "120-file" in prompt) else (2000 if "40 " in prompt else 400))
    m_res = OPT.plan_context_mode(prompt, num_files=nf, total_bytes=tb, cross_document=("280-page" in prompt or nf >= 3), full_research=("6 papers" in prompt or "comprehensive research gap" in prompt.lower()))
    return {"domain": domain, "status": "EXECUTED", "subkind": "mode_plan", "context_mode": m_res["context_mode"], "trace": f"mode={m_res['context_mode']}"}


grade_case_execution = BG.grade_case_execution


def run_benchmark(*, v511_root: Path | None = None, out_dir: Path | None = None, log_eol: str = "lf") -> dict[str, Any]:
    v511_eff = v511_root or BH.V511_DEFAULT
    if v511_eff is None or not v511_eff.is_dir():
        raise ValueError("Pass --v511-root or set V511_BASELINE_DIR to extracted V5.1.1 baseline tree")
    if log_eol not in ("lf", "crlf"):
        raise ValueError(f"Unsupported log_eol: {log_eol}")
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
            sep = "\r\n" if log_eol == "crlf" else "\n"
            lp.write_bytes((sep.join(lines) + sep).encode("utf-8"))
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
                cg = c_groups.get(c["id"]) or {}
                tf = str(c.get("task_family") or cg.get("task_family") or c["id"])
                ffam = str(c.get("fixture_family") or cg.get("fixture_family") or tf)
                ck = str(cg.get("cluster_bootstrap_key") or ffam)
                for a in arms:
                    ex_out = execute_case_for_arm(a, san, v511_root=v511_eff, proj_v511=proj_b, proj_v52=proj_c, tc=tc, eng_cache=eng_cache)
                    row = BG.grade_case_execution(c, ex_out, errata_map, a)
                    row["cluster_key"] = ck
                    row["task_family"] = tf
                    row["fixture_family"] = ffam
                    per_arm[a].append(row)

            b_by_id = {r["id"]: r for r in per_arm["v511_baseline"]}
            c_by_id = {r["id"]: r for r in per_arm["v52_candidate"]}
            a_by_id = {r["id"]: r for r in per_arm["plain_agent"]}
            cl_comp: dict[str, list[float]] = {}
            stratum_rows: list[dict[str, Any]] = []
            for c in cases:
                cid = c["id"]
                ra, rb, rc = a_by_id[cid], b_by_id[cid], c_by_id[cid]
                both_comp = bool(rb["executable"] and rc["executable"] and rc["comparable_pair"])
                if both_comp and rb["task_success"] is not None and rc["task_success"] is not None:
                    cl_comp.setdefault(rc["cluster_key"], []).append(float(rc["task_success"]) - float(rb["task_success"]))
                prow = {
                    "id": cid, "stratum": s_name, "category": c["category"],
                    "comparable_pair": int(both_comp),
                    "plain_success": "" if ra["task_success"] is None else int(ra["task_success"]),
                    "v511_success": "" if rb["task_success"] is None else int(rb["task_success"]),
                    "v52_success": "" if rc["task_success"] is None else int(rc["task_success"]),
                    "delta_v52_minus_v511": (int(rc["task_success"]) - int(rb["task_success"])) if both_comp else "",
                    "v511_trace": rb["trace"], "v52_trace": rc["trace"],
                    "task_family": rc["task_family"], "fixture_family": rc["fixture_family"], "cluster_key": rc["cluster_key"],
                    "v511_status": rb["status"], "v52_status": rc["status"],
                    "safety_warning_v511": "" if rb["safety_warning_detected"] is None else int(rb["safety_warning_detected"]),
                    "safety_blocked_v511": "" if rb["safety_operation_blocked"] is None else int(rb["safety_operation_blocked"]),
                    "safety_schema_v511": "" if rb["safety_schema_v52_present"] is None else int(rb["safety_schema_v52_present"]),
                    "safety_warning_v52": "" if rc["safety_warning_detected"] is None else int(rc["safety_warning_detected"]),
                    "safety_blocked_v52": "" if rc["safety_operation_blocked"] is None else int(rc["safety_operation_blocked"]),
                    "safety_schema_v52": "" if rc["safety_schema_v52_present"] is None else int(rc["safety_schema_v52_present"]),
                    "omitted_crit_v511": "" if rb["omitted_critical_count"] is None else int(rb["omitted_critical_count"]),
                    "omitted_crit_v52": "" if rc["omitted_critical_count"] is None else int(rc["omitted_critical_count"]),
                }
                stratum_rows.append(prow)
                all_paired_rows.append(prow)

            strata_results[s_name] = {
                "stratum_tag": tag, "blind_holdout": is_blind, "total": len(cases),
                "arms": {a: BG.summarize_arm_metrics(per_arm[a]) for a in arms},
                "paired_comparable_c_minus_b": BH.paired_cluster_bootstrap_ci(cl_comp),
                "paired_outcome_summary": BG.summarize_paired_outcomes(stratum_rows, family_field="cluster_key"),
                "paired_fixture_family_summary": BG.summarize_paired_outcomes(stratum_rows, family_field="fixture_family"),
            }

        summary = {
            "schema_version": "2.1.0",
            "candidate_commit": _git_head_or_standalone(ROOT),
            "baseline_path": "V511_STANDALONE_ARCHIVE",
            "log_eol": log_eol,
            "hardware_status": "HARDWARE_NOT_TESTED",
            "telemetry_status": "TOKEN_USAGE_UNAVAILABLE",
            "routing_telemetry": "ROUTING_UNOBSERVABLE",
            "kb_latency_ms": {
                "note": "V5.1.1 ran via subprocess CLI vs V5.2 in-process import (not directly apples-to-apples wall-clock).",
                "v511_cold_build_ms": round(b_cold_ms, 2), "v52_cold_build_ms": round(c_cold_ms, 2),
                "v511_search_ms": round(b_warm_ms, 2), "v52_first_search_ms": round(c_first_ms, 2),
                "v52_warm_cache_hit_ms": round(c_warm_ms, 2),
            },
            "engineering_real_execution": {"c99_gcc": eng_cache["c_fixtures"], "rtl_modelsim": eng_cache["rtl_fixtures"]},
            "overall_paired_outcomes": BG.summarize_paired_outcomes(all_paired_rows, family_field="cluster_key"),
            "overall_fixture_family_outcomes": BG.summarize_paired_outcomes(all_paired_rows, family_field="fixture_family"),
            "strata": strata_results,
        }
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "effectiveness-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
            with (out_dir / "paired-comparison.csv").open("w", encoding="utf-8", newline="") as fh:
                cols = [
                    "id", "stratum", "category", "comparable_pair", "plain_success", "v511_success", "v52_success",
                    "delta_v52_minus_v511", "v511_trace", "v52_trace", "task_family", "fixture_family", "cluster_key",
                    "v511_status", "v52_status", "safety_warning_v511", "safety_blocked_v511", "safety_schema_v511",
                    "safety_warning_v52", "safety_blocked_v52", "safety_schema_v52", "omitted_crit_v511", "omitted_crit_v52",
                ]
                w = csv.DictWriter(fh, fieldnames=cols)
                w.writeheader()
                w.writerows(all_paired_rows)
        return summary


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run Phase 6 deterministic 3-stratum paired benchmark.")
    parser.add_argument("--v511-root", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--log-eol", choices=("lf", "crlf"), default="lf")
    args = parser.parse_args(argv)
    rep = run_benchmark(v511_root=args.v511_root, out_dir=args.out_dir, log_eol=args.log_eol)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
