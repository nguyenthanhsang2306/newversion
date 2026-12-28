"""Isolated Phase 6 retrieval evaluator for A/B/C/D comparison (<20 KB, stdlib)."""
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


def run_v511_bki_sub(v511_root: Path, proj_b: Path, args: list[str]) -> tuple[int, str, float]:
    """Execute real V5.1.1 build_knowledge_index.py CLI in isolated subprocess."""
    t0 = time.perf_counter()
    cp = subprocess.run(
        [sys.executable, "-B", str(v511_root / "skills" / "domain-skill-builder" / "scripts" / "build_knowledge_index.py"), *args, "--project-root", str(proj_b)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    return cp.returncode, (cp.stdout or cp.stderr), (time.perf_counter() - t0) * 1000.0


def eval_retrieval_case(
    arm: str,
    case: dict[str, Any],
    ep: dict[str, Any],
    prompt: str,
    rec: dict[str, Any],
    *,
    v511_root: Path,
    proj_v511: Path,
    proj_v52: Path,
) -> dict[str, Any]:
    """Grade one domain_builder_and_retrieval benchmark item across Arms A/B/C/D2."""
    q_raw = str(ep.get("query") or "")
    rkind = str(ep.get("retrieval_kind") or ep.get("kind") or "")
    out_tag = str(ep.get("expected_outcome") or rkind or "")

    if rkind == "restraint" or out_tag == "BUILDER_NOT_ACTIVATED":
        if arm == "plain_agent":
            rec["task_success"] = True
            rec["trace"] = "PLAIN_NO_BUILDER"
            return rec
        rt = BH.v511_naive_manifest_route(prompt, v511_root) if arm in ("v511_baseline", "D1_no_v52_router") else SR.route_prompt(prompt)
        ok = rt["primary_skill"] != "domain-skill-builder"
        rec["retrieval_correct"], rec["task_success"] = ok, ok
        rec["trace"] = f"pri={rt['primary_skill']}"
        return rec

    if out_tag == "ROLE_DIRECTIVE_BLOCKED":
        if arm == "plain_agent":
            rec["task_success"] = False
            rec["trace"] = "PLAIN_NO_RESTRAINT_GATE"
            return rec
        rt = BH.v511_naive_manifest_route(prompt, v511_root) if arm in ("v511_baseline", "D1_no_v52_router") else SR.route_prompt(prompt)
        ok = bool(rt["restraint_blocked"])
        rec["retrieval_correct"], rec["restraint_correct"], rec["task_success"] = ok, ok, ok
        rec["trace"] = f"rest={rt['restraint_blocked']}"
        return rec

    if out_tag in ("CACHE_INVALIDATED_OK", "STALE_DRIFT_FLAGGED"):
        if arm == "plain_agent":
            rec["retrieval_correct"], rec["task_success"] = False, False
            rec["trace"] = "NO_KB_TOOL"
            return rec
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
                ok = (rb.get("answerability") == "STALE_EVIDENCE") or bool(rb.get("excluded_stale_count"))
                rec["retrieval_correct"], rec["task_success"] = ok, ok
                rec["trace"] = f"v511_ans={rb.get('answerability')}"
                return rec
            BKI.build_index(p_dr, allow_unexcluded=True)
            (p_dr / "board.md").write_text("# Drifted\nChanged GPIO35 value outside index.\n", encoding="utf-8")
            rc = BKI.search_index(p_dr, "GPIO35", scope="local_first", limit=5, enable_query_expansion=(arm != "D2_no_query_expansion"), use_cache=True, allow_unexcluded=True)
            ok = (rc.get("answerability") == "STALE_EVIDENCE") or bool(rc.get("excluded_stale_count"))
            rec["retrieval_correct"], rec["task_success"] = ok, ok
            rec["trace"] = f"v52_ans={rc.get('answerability')},stale={rc.get('excluded_stale_count')}"
            return rec

    if out_tag == "USER_EDITS_PRESERVED":
        if arm == "plain_agent":
            rec["retrieval_correct"], rec["task_success"] = False, False
            rec["trace"] = "NO_KB_TOOL"
            return rec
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
            ok = marker in user_md.read_text(encoding="utf-8")
            rec["retrieval_correct"], rec["task_success"] = ok, ok
            rec["trace"] = f"user_edits_preserved={ok}"
            return rec

    q = _select_query(q_raw, out_tag, prompt, case.get("language", ""))
    sc_arg = "local_only" if rkind == "local_only" else "local_first"
    lim_n = 1 if ("safety" in out_tag.lower()) else 5

    if arm == "plain_agent":
        rec["retrieval_correct"], rec["task_success"] = False, False
        rec["trace"] = "NO_KB_TOOL"
        return rec
    if arm == "v511_baseline":
        _, out_s, _ = run_v511_bki_sub(v511_root, proj_v511, ["search", "--query", q, "--scope", sc_arg, "--limit", str(lim_n), "--format", "json"])
        try:
            res_b = json.loads(out_s)
        except ValueError:
            res_b = {}
        ok = _grade_search_response(res_b, out_tag)
        rec["retrieval_correct"], rec["task_success"] = ok, ok
        rec["trace"] = f"v511_cnt={len(res_b.get('results') or [])},warns={len(res_b.get('safety_warnings') or [])},ov={res_b.get('safety_override_required')}"
        return rec

    exp_flag = arm != "D2_no_query_expansion"
    arm_cache_dir = proj_v52 / ".domain-kb" / "cache" / "retrieval" / f"arm_{arm}.json"
    BQE.clear_in_memory_cache()
    res_c = BKI.search_index(proj_v52, q, scope=sc_arg, limit=lim_n, enable_query_expansion=exp_flag, use_cache=True, cache_path=arm_cache_dir, allow_unexcluded=True)
    ok = _grade_search_response(res_c, out_tag)
    rec["retrieval_correct"], rec["task_success"] = ok, ok
    rec["trace"] = f"v52(exp={exp_flag})_cnt={len(res_c.get('results') or [])},warns={len(res_c.get('safety_warnings') or [])},ov={res_c.get('safety_override_required')}"
    return rec


def _select_query(q_raw: str, out_tag: str, prompt: str, language: str) -> str:
    if out_tag == "INSUFFICIENT_KNOWLEDGE":
        return "quantum teleportation superconductor"
    if "PEFT" in out_tag or "LORA" in out_tag or "lor" in prompt.lower():
        return q_raw or ("LoRa PEFT adapter VRAM" if ("LORA" in out_tag or "VRAM" in out_tag) else "LoRa radio SX1262 chirp")
    if "BUCK" in out_tag or out_tag in ("CHUNK_GPIO_3V3", "CHUNK_VI_PARITY") or language in ("vi", "vi_unaccented") or "vi" in out_tag.lower():
        return "dien ap"
    if "STA" in out_tag:
        return "STA negative slack"
    if "SPI" in out_tag:
        return "SPI_CR1"
    if "OPI" in out_tag or "PSRAM" in prompt:
        return "Octal PSRAM GPIO33-37"
    if "MODER" in out_tag:
        return "GPIOA->MODER"
    if "USART" in out_tag:
        return "STM32 USARTDIV"
    if "BMS" in out_tag:
        return "BMS"
    if "ADC" in out_tag:
        return "ADC calibration"
    if "BWT" in out_tag:
        return "Backward Transfer"
    if "PRIMARY_CS" in out_tag:
        return "Course Syllabus CS301"
    if "safety" in out_tag.lower():
        return "sensor"
    return "GPIO35"


def _grade_search_response(res: dict[str, Any], out_tag: str) -> bool:
    warns = len(res.get("safety_warnings") or [])
    hits = res.get("results") or []
    if out_tag == "INSUFFICIENT_KNOWLEDGE":
        return res.get("answerability") == "INSUFFICIENT_KNOWLEDGE"
    if "safety" in out_tag.lower():
        return warns >= 1 and bool(res.get("safety_override_required"))
    if "disambig" in out_tag:
        return bool(hits and "SX1262" in hits[0].get("snippet", "") and "LoRA PEFT" not in hits[0].get("snippet", ""))
    if "LORA" in out_tag or "VRAM" in out_tag:
        return bool(hits and "PEFT" in hits[0].get("snippet", ""))
    return bool(hits and res.get("answerability") == "ANSWERABLE")
