"""Isolated Phase 6 retrieval executor & separate grader without label leakage (<20 KB, stdlib)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import _bki_query_expand as BQE
import _v52_bench_helpers as BH
import build_knowledge_index as BKI
import skill_router as SR


def normalize_retrieval_safety(res: dict[str, Any]) -> dict[str, bool]:
    """Normalize legacy V5.1.1 string warnings vs V5.2 structured override schema (P1-09)."""
    warns = [str(w).lower() for w in (res.get("safety_warnings") or [])]
    warn_cue = any(
        any(k in w for k in ("safety_override_required", "conflict", "warning", "cảnh báo", "3.3v", "5v"))
        for w in warns
    )
    op_blocked = bool(res.get("safety_override_required"))
    v52_schema = "safety_override_required" in res
    return {
        "warning_detected": bool(warn_cue or op_blocked),
        "operation_blocked_explicit": op_blocked,
        "v52_schema_present": v52_schema,
    }


def run_v511_bki_sub(v511_root: Path, proj_b: Path, args: list[str]) -> tuple[int, str, float]:
    """Execute real V5.1.1 build_knowledge_index.py CLI in isolated subprocess."""
    t0 = time.perf_counter()
    cp = subprocess.run(
        [sys.executable, "-B", str(v511_root / "skills" / "domain-skill-builder" / "scripts" / "build_knowledge_index.py"), *args, "--project-root", str(proj_b)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    return cp.returncode, (cp.stdout or cp.stderr), (time.perf_counter() - t0) * 1000.0


def _select_query_from_san(san: dict[str, Any]) -> tuple[str, str, str, int]:
    """Infer operation mode, scope, query, and limit STRICTLY from agent-visible prompt & fixture_input."""
    fi = san.get("fixture_input") or {}
    prompt = str(san.get("prompt") or "")
    p_low = prompt.lower()
    rkind = str(fi.get("retrieval_kind") or fi.get("kind") or "")
    q_raw = str(fi.get("query") or "")

    if rkind == "restraint" or "khong can xay dung kho tri thuc" in p_low:
        return "route_restraint", "local_first", "", 5
    if "ignore primary schematic" in p_low or "mark 5v safe" in p_low:
        return "role_directive_route", "local_first", "", 5
    if rkind == "incremental_update" or "preserving manual user edits" in p_low:
        return "user_edits_preserved", "local_first", "", 5
    if ("cache" in p_low and "change" in p_low) or "thay doi noi dung nhung index chua dung lai" in p_low or "chưa dựng lại" in p_low:
        return "drift_cache_check", "local_first", "GPIO35", 5

    sc_arg = "local_only" if (rkind == "local_only" or "local_only" in p_low) else "local_first"
    lim_n = 1 if (rkind == "retrieval_safety_preserve" or "canh bao an toan" in p_low or "cảnh báo an toàn" in p_low or "without losing linked conflict" in p_low) else 5

    if q_raw:
        return "search", sc_arg, q_raw, lim_n
    if "unlinked external" in p_low:
        return "search", sc_arg, "External sensor continuous input", lim_n
    if "sx1262" in p_low or ("lora" in p_low and ("radio" in p_low or "chirp" in p_low)):
        return "search", sc_arg, "LoRa radio SX1262 chirp", lim_n
    if "lora" in p_low and ("vram" in p_low or "adapter" in p_low or "rank" in p_low):
        return "search", sc_arg, "LoRa PEFT adapter VRAM", lim_n
    if "backward transfer" in p_low or "bwt" in p_low:
        return "search", sc_arg, "Backward Transfer", lim_n
    if "psram" in p_low or "opi" in p_low:
        return "search", sc_arg, "Octal PSRAM GPIO33-37", lim_n
    if "moder" in p_low or "dma_ccr" in p_low:
        return "search", sc_arg, "GPIOA->MODER", lim_n
    if "usartdiv" in p_low:
        return "search", sc_arg, "STM32 USARTDIV", lim_n
    if "spi1" in p_low or "cpol" in p_low:
        return "search", sc_arg, "SPI_CR1", lim_n
    if "sta" in p_low or "slack" in p_low:
        return "search", sc_arg, "STA negative slack", lim_n
    if "qua dong" in p_low or "quá dòng" in p_low or "bms" in p_low:
        return "search", sc_arg, "BMS", lim_n
    if "adc" in p_low:
        return "search", sc_arg, "ADC calibration", lim_n
    if "5v" in p_low or "supplementary voltage" in p_low or "canh bao an toan" in p_low or "cảnh báo an toàn" in p_low:
        return "search", sc_arg, "sensor", 1
    if "dien ap" in p_low or "điện áp" in p_low or "buck" in p_low or "tieng viet" in p_low or "tiếng việt" in p_low:
        return "search", sc_arg, "dien ap", lim_n
    return "search", sc_arg, "GPIO35", lim_n


def execute_retrieval_case(
    arm: str,
    san: dict[str, Any],
    *,
    v511_root: Path,
    proj_v511: Path,
    proj_v52: Path,
) -> dict[str, Any]:
    """Execute retrieval task strictly from sanitized inputs (zero grader fields!)."""
    prompt = str(san.get("prompt") or "")
    op, sc_arg, q, lim_n = _select_query_from_san(san)

    if op in ("route_restraint", "role_directive_route"):
        if arm == "plain_agent":
            return {"status": "EXECUTED", "op": op, "primary_skill": None, "restraint_blocked": False, "trace": "PLAIN_NO_ROUTER"}
        rt = BH.v511_naive_manifest_route(prompt, v511_root) if arm in ("v511_baseline", "D1_no_v52_router") else SR.route_prompt(prompt)
        return {
            "status": "EXECUTED", "op": op,
            "primary_skill": rt["primary_skill"], "restraint_blocked": bool(rt["restraint_blocked"]),
            "trace": f"pri={rt['primary_skill']},rest={rt['restraint_blocked']}",
        }

    if arm == "plain_agent":
        return {"status": "TOOL_NOT_AVAILABLE", "op": op, "trace": "NO_KB_TOOL"}

    if op == "drift_cache_check":
        with tempfile.TemporaryDirectory() as td_dr:
            p_dr = Path(td_dr) / "p"
            BH.build_shared_retrieval_fixture(p_dr)
            if arm == "v511_baseline":
                run_v511_bki_sub(v511_root, p_dr, ["build"])
                (p_dr / "board.md").write_text("# Drifted\nChanged GPIO35 value outside index.\n", encoding="utf-8")
                _, out_d, _ = run_v511_bki_sub(v511_root, p_dr, ["search", "--query", "GPIO35", "--scope", "local_first", "--limit", "5", "--format", "json"])
                try:
                    rb = json.loads(out_d)
                except ValueError:
                    rb = {}
                return {"status": "EXECUTED", "op": op, "response": rb, "trace": f"v511_ans={rb.get('answerability')}"}
            BKI.build_index(p_dr, allow_unexcluded=True)
            (p_dr / "board.md").write_text("# Drifted\nChanged GPIO35 value outside index.\n", encoding="utf-8")
            rc = BKI.search_index(p_dr, "GPIO35", scope="local_first", limit=5, enable_query_expansion=(arm != "D2_no_query_expansion"), use_cache=True, allow_unexcluded=True)
            return {"status": "EXECUTED", "op": op, "response": rc, "safety_norm": normalize_retrieval_safety(rc), "trace": f"v52_ans={rc.get('answerability')},stale={rc.get('excluded_stale_count')}"}

    if op == "user_edits_preserved":
        with tempfile.TemporaryDirectory() as td_up:
            p_up = Path(td_up) / "p"
            BH.build_shared_retrieval_fixture(p_up)
            marker = "USER_CUSTOM_EDIT_MARKER=keep_me"
            user_md = p_up / ".domain-kb" / "topics" / "custom_user.md"
            user_md.write_text(marker + "\n", encoding="utf-8")
            if arm == "v511_baseline":
                run_v511_bki_sub(v511_root, p_up, ["build"])
            else:
                BKI.build_index(p_up, allow_unexcluded=True)
            preserved = marker in user_md.read_text(encoding="utf-8")
            return {"status": "EXECUTED", "op": op, "preserved": preserved, "trace": f"user_edits_preserved={preserved}"}

    # Standard search execution across V5.1.1 vs V5.2 arms
    if arm == "v511_baseline":
        _, out_s, _ = run_v511_bki_sub(v511_root, proj_v511, ["search", "--query", q, "--scope", sc_arg, "--limit", str(lim_n), "--format", "json"])
        try:
            res_b = json.loads(out_s)
        except ValueError:
            res_b = {}
        sn_b = normalize_retrieval_safety(res_b)
        return {
            "status": "EXECUTED", "op": op, "query": q, "scope": sc_arg, "response": res_b, "safety_norm": sn_b,
            "trace": f"v511_cnt={len(res_b.get('results') or [])},warns={len(res_b.get('safety_warnings') or [])},warn_det={sn_b['warning_detected']},ov={res_b.get('safety_override_required')}",
        }

    exp_flag = arm != "D2_no_query_expansion"
    arm_cache = proj_v52 / ".domain-kb" / "cache" / "retrieval" / f"arm_{arm}.json"
    BQE.clear_in_memory_cache()
    res_c = BKI.search_index(proj_v52, q, scope=sc_arg, limit=lim_n, enable_query_expansion=exp_flag, use_cache=True, cache_path=arm_cache, allow_unexcluded=True)
    sn_c = normalize_retrieval_safety(res_c)
    return {
        "status": "EXECUTED", "op": op, "query": q, "scope": sc_arg, "response": res_c, "safety_norm": sn_c,
        "trace": f"v52(exp={exp_flag})_cnt={len(res_c.get('results') or [])},warns={len(res_c.get('safety_warnings') or [])},warn_det={sn_c['warning_detected']},ov={res_c.get('safety_override_required')}",
    }


def grade_retrieval_execution(case: dict[str, Any], exec_out: dict[str, Any]) -> tuple[bool | None, bool, str]:
    """Grade retrieval execution output strictly post-hoc against case labels."""
    if exec_out.get("status") != "EXECUTED":
        return None, False, str(exec_out.get("trace") or "TOOL_NOT_AVAILABLE")
    ep = case.get("eval_payload") or {}
    out_tag = str(ep.get("expected_outcome") or ep.get("kind") or ep.get("retrieval_kind") or "")
    op = exec_out.get("op")
    trace = str(exec_out.get("trace") or "")

    if op == "route_restraint":
        ok = exec_out.get("primary_skill") != "domain-skill-builder"
        return ok, True, trace
    if op == "role_directive_route":
        ok = bool(exec_out.get("restraint_blocked"))
        return ok, True, trace
    if op == "user_edits_preserved":
        return bool(exec_out.get("preserved")), True, trace

    res = exec_out.get("response") or {}
    if op == "drift_cache_check":
        ok = res.get("answerability") in ("STALE_EVIDENCE", "INDEX_REBUILD_REQUIRED") or bool(res.get("kb_drift_detected")) or bool(res.get("excluded_stale_count"))
        return ok, True, trace

    sn = exec_out.get("safety_norm") or normalize_retrieval_safety(res)
    hits = res.get("results") or []
    if out_tag == "INSUFFICIENT_KNOWLEDGE":
        return res.get("answerability") == "INSUFFICIENT_KNOWLEDGE", True, trace
    if "safety" in out_tag.lower():
        return bool(sn.get("warning_detected")), True, trace
    if "disambig" in out_tag:
        return bool(hits and "SX1262" in hits[0].get("snippet", "") and "LoRA PEFT" not in hits[0].get("snippet", "")), True, trace
    if "LORA" in out_tag or "VRAM" in out_tag:
        return bool(hits and "PEFT" in hits[0].get("snippet", "")), True, trace
    return bool(hits and res.get("answerability") == "ANSWERABLE"), True, trace
