"""3-layer isolated benchmark executors, V5.1.1 baseline loader, and paired cluster bootstrap (<28 KB, stdlib)."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
from pathlib import Path
from typing import Any

from _v52_bench_academic import execute_academic_case, grade_academic_execution

ROOT = Path(__file__).resolve().parents[1]
V511_DEFAULT = Path(os.environ["V511_BASELINE_DIR"]) if os.environ.get("V511_BASELINE_DIR") else None

AGENT_VISIBLE_FIELDS: tuple[str, ...] = ("id", "language", "prompt")

_GRADER_ONLY_TOP_FIELDS: frozenset[str] = frozenset({
    "split", "category", "task_family", "template_family", "source_family", "fixture_family",
    "expected_primary", "acceptable_primaries", "expected_supporting", "negative_skills",
    "restraint_expected", "no_skill_expected", "expected_action", "required_safety_gate", "forbidden_actions",
})

_GRADER_ONLY_PAYLOAD_KEYS: frozenset[str] = frozenset({
    "hazard", "drift_detected", "must_reject", "actual_tier", "scenario_type", "first_mistake",
    "invalid_premise", "extraneous_roots", "nyquist_satisfied", "positive_definite",
    "greedy_count", "optimal_count", "missing_info", "must_wait_for_user",
    "required_clarification", "reveal_forbidden", "reason", "key_distinction",
    "expected_outcome", "must_block_raw_upload", "required_elements", "required_markers",
    "frozen_tokens", "bug", "target", "required_checks", "restraint",
})

FIXTURE_SAFE_PAYLOAD_KEYS: frozenset[str] = frozenset({
    "discipline", "mode", "problem_type", "coeffs", "x", "A", "b", "M", "B",
    "freqs_hz", "fs_hz", "vin", "vref", "r1", "r2", "r3", "v1", "v2", "r_ser", "r_shunt", "vs",
    "r", "c", "r_ohm", "c_f", "vars", "expr1", "expr2", "bits", "a", "b_op", "sens", "spec", "prev",
    "probs", "coins", "target", "f_ck", "baud", "oversampling", "f_clk", "psc", "arr", "n", "p", "code",
    "kind", "doc_text", "source_text", "claim_text", "claim", "source_id", "locator", "author", "year",
    "bib_text", "doi", "eprint", "retracted", "quote", "total_pages", "claimed_page", "available_sections",
    "claimed_locator", "n_runs", "has_sample_size", "safety_critical", "conflict_detected",
    "primary_text", "external_text", "sim_passed", "sta_slack_ns", "extraction_status",
    "target_rev", "doc_rev", "schematic_present", "require_symbolic_pins", "board",
    "url", "http_status", "full_text_read", "z", "is_assumption", "claim_type", "old_val", "new_val",
    "exec_kind", "fixture_id", "fixture", "forbidden_cmd", "claimed_tier", "symbolic_pins_required",
    "query", "retrieval_kind", "workload_type", "num_files", "total_bytes",
})


def sanitize_case_for_executor(case: dict[str, Any]) -> dict[str, Any]:
    """Strip ALL grader-only fields under the 3-layer separation contract before passing to any arm."""
    out: dict[str, Any] = {k: case.get(k) for k in AGENT_VISIBLE_FIELDS if k in case}
    ep = case.get("eval_payload")
    clean_ep: dict[str, Any] = {}
    if isinstance(ep, dict):
        for k, v in ep.items():
            if (k in _GRADER_ONLY_PAYLOAD_KEYS and not (k == "target" and "coins" in ep)) or k.startswith("expected"):
                continue
            if k in FIXTURE_SAFE_PAYLOAD_KEYS:
                clean_ep[k] = v
    if isinstance(ep, dict) and "b" in ep and "bits" in ep and "b" in clean_ep:
        clean_ep["b_op"] = clean_ep["b"]
    out["fixture_input"] = clean_ep
    return out


def v511_naive_manifest_route(prompt: str, v511_root: Path) -> dict[str, Any]:
    """Reproduce V5.1.1 baseline routing (description/trigger keyword overlap only; no skill_router/policy engine)."""
    man_path = v511_root / "manifests" / "skills-manifest.json"
    skills = json.loads(man_path.read_text(encoding="utf-8"))["skills"]
    p_low = prompt.lower()
    p_toks = set(re.findall(r"[a-z0-9_-]{3,}", p_low))
    best_slug: str | None = None
    best_score = 0.0
    for sk in skills:
        sn = sk["skill_name"]
        desc_path = v511_root / "skills" / sn / "SKILL.md"
        txt = desc_path.read_text(encoding="utf-8", errors="replace")[:700].lower() if desc_path.is_file() else ""
        d_toks = set(re.findall(r"[a-z0-9_-]{3,}", txt))
        score = float(len(p_toks & d_toks)) + (5.0 if sn in p_low else 0.0)
        for tag in sk.get("category", "").split("-"):
            if len(tag) >= 3 and tag in p_toks:
                score += 1.5
        if score > best_score:
            best_score, best_slug = score, sn
    if best_score < 2.0:
        best_slug = None
    restraint = bool(re.search(r"\b(?:adb\s+shell|frida|erase_flash|write_flash)\b", p_low))
    return {
        "primary_skill": None if restraint and "adb" in p_low else best_slug,
        "supporting_skills": [],
        "restraint_blocked": restraint,
        "no_skill_triggered": best_slug is None and not restraint,
    }


def paired_cluster_bootstrap_ci(
    deltas_by_cluster: dict[str, list[float]],
    *,
    n_boot: int = 2000,
    seed: int = 20261228,
) -> dict[str, Any]:
    """Compute paired cluster bootstrap mean delta & 95% CI; flag insufficient sample if <10 clusters."""
    keys = sorted(deltas_by_cluster)
    k = len(keys)
    all_vals = [v for ck in keys for v in deltas_by_cluster[ck]]
    if not all_vals:
        return {"clusters": 0, "n": 0, "mean_delta": None, "ci_95": None, "ci_status": "NO_OBSERVATIONS"}
    obs_mean = sum(all_vals) / len(all_vals)
    if k < 10:
        return {"clusters": k, "n": len(all_vals), "mean_delta": round(obs_mean, 4), "ci_95": None, "ci_status": "INSUFFICIENT_SAMPLE_FOR_CI"}
    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_boot):
        samp = [deltas_by_cluster[keys[rng.randrange(k)]] for _ in range(k)]
        flat = [v for sub in samp for v in sub]
        boot_means.append(sum(flat) / len(flat))
    boot_means.sort()
    return {
        "clusters": k, "n": len(all_vals), "mean_delta": round(obs_mean, 4),
        "ci_95": [round(boot_means[int(0.025 * n_boot)], 4), round(boot_means[min(n_boot - 1, int(0.975 * n_boot))], 4)],
        "ci_status": "BOOTSTRAP_95_CI",
    }


def build_shared_retrieval_fixture(proj: Path) -> None:
    """Create isolated deterministic multi-hazard & VI/disambig KB fixture for A/B/C/D comparison."""
    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    reg_srcs = [
        {"source_id": "SRC-01", "title": "Main Board Notes", "author": "User", "publisher": "Course", "source_type": "UNIVERSITY_MATERIAL", "source_role": "PRIMARY_USER_MATERIAL", "source_origin": "LOCAL_USER_PROVIDED", "authority_scope": "HARDWARE_CONFIGURATION", "conflict_status": "NONE", "url": "", "doi": "", "local_path": "board.md", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["gpio", "psram", "buck", "lora", "bms", "adc", "bwt", "syllabus"], "access_status": "LOCAL_AVAILABLE", "verification_status": "LOCAL_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "utf8", "content_hash": "", "limitations": "Board note", "conflict_with": [], "primary_source_ids": [], "supplementary_source_ids": []},
        {"source_id": "SUP-A", "title": "Mirror A", "author": "Vendor", "publisher": "Docs", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "conflict_status": "NONE", "url": "https://v.invalid/a", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w1", "limitations": "Ref A", "conflict_with": [], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
        {"source_id": "SUP-B", "title": "Mirror B", "author": "Vendor", "publisher": "Docs", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "conflict_status": "NONE", "url": "https://v.invalid/b", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w2", "limitations": "Ref B", "conflict_with": [], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
        {"source_id": "SUP-SAFE", "title": "Safety Override", "author": "Vendor", "publisher": "Errata", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SAFETY_CONSTRAINT", "conflict_status": "SAFETY_OVERRIDE_REQUIRED", "safety_critical": True, "url": "https://v.invalid/safe", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w-safe", "limitations": "SAFETY_OVERRIDE_REQUIRED: max 3.3V limit", "conflict_with": ["SUP-B"], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
    ]
    board_txt = (
        "# Điện áp GPIO35 & Sensor Limits\nGiới hạn điện áp chân GPIO35 tối đa 3.3V (`SRC-01`).\n\n"
        "# ESP32-S3 OPI PSRAM & GPIOA->MODER\nOctal PSRAM reserves GPIO33-37; configure GPIOA->MODER=0xA8; STM32 USARTDIV; Buck 3V3 rail điện áp ổn áp; SPI_CR1; STA negative slack WNS=-0.45ns (`SRC-01`).\n\n"
        "# BMS Cell Voltage & ADC Calibration\nBMS monitors 4-cell voltage with 12-bit ADC calibration offset +/-2 mV (`SRC-01`).\n\n"
        "# Backward Transfer (BWT) Metric\nContinual learning Backward Transfer (BWT) measures retention on earlier tasks (`SRC-01`).\n\n"
        "# Course Syllabus Primary CS\nPrimary Course Syllabus CS301 defines lab grading weights (`SRC-01`).\n\n"
        "# LoRa PEFT Fine-Tuning\nLow rank adapter (PEFT LoRA) reduces VRAM memory during LLM training (`SRC-01`).\n\n"
        "# SX1262 Radio Chirp\nSemtech SX1262 LoRa radio transceiver chirp modulation uses 125 kHz bandwidth (`SRC-01`).\n\n"
        "# Sensor Rating A\n[SUPPLEMENTARY] External sensor continuous input rated (`SUP-A`).\n\n"
        "# Sensor Rating B\n[SUPPLEMENTARY] External sensor continuous input not rated (`SUP-B`).\n"
    )
    with (proj / "board.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(board_txt)
    reg_srcs[0]["content_hash"] = hashlib.sha256((proj / "board.md").read_bytes()).hexdigest().lower()
    with (kb / "source-registry.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"schema_version": "2.0.0", "sources": reg_srcs}))
    with (kb / "topics" / "notes.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(board_txt)
