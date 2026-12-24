"""Runnable end-to-end Local-First demonstrations using redistributable synthetic fixtures.

All temporary workspaces are created under tempfile.TemporaryDirectory(); the repository tree
is never modified. Simulated synthetic inputs are labeled separately from measured script results.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

DEMO_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = DEMO_DIR / "fixtures"
REPO_ROOT = DEMO_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "domain-skill-builder" / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import extract_document as ED  # noqa: E402
import git_privacy as GP  # noqa: E402
import inspect_workspace as IW  # noqa: E402
import research_planner as RP  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import validate_sources as VS  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(k, None)
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


def _init_git_repo(proj: Path) -> None:
    proj.mkdir(parents=True, exist_ok=True)
    r = _git(proj, "init")
    if r.returncode != 0:
        raise RuntimeError(f"git init failed: {r.stderr}")
    _git(proj, "config", "user.email", "demo@example.invalid")
    _git(proj, "config", "user.name", "Synthetic Demo")
    _git(proj, "add", ".")
    _git(proj, "commit", "-m", "initial synthetic workspace")


def _git_clean(proj: Path) -> bool:
    priv = GP.inspect_git_privacy(proj)
    r_all = _git(proj, "status", "--short", "--untracked-files=all")
    r_kb = _git(proj, "status", "--short", "--untracked-files=all", "--", ".domain-kb", ".agents", ".agents-tx")
    return (
        r_all.returncode == 0
        and r_all.stdout.strip() == ""
        and r_kb.returncode == 0
        and r_kb.stdout.strip() == ""
        and bool(priv.get("safe_to_write_kb", False))
    )


def _make_source(
    source_id: str,
    *,
    title: str,
    source_type: str = "UNIVERSITY_MATERIAL",
    source_role: str = "PRIMARY_USER_MATERIAL",
    source_origin: str = "LOCAL_USER_PROVIDED",
    authority_scope: str = "COURSE_CANONICAL",
    conflict_status: str = "NONE",
    verification_status: str = "LOCAL_VERIFIED",
    extraction_status: str = "READ_FULL",
    semantic_review_status: str = "REVIEWED",
    reading_stage: str = "FULL_TEXT_READ",
    local_path: str = "",
    url: str = "",
    content_hash: str = "",
    topics: list[str] | None = None,
    supported_local_topics: list[str] | None = None,
    knowledge_gap_ids: list[str] | None = None,
    primary_source_ids: list[str] | None = None,
    conflict_with: list[str] | None = None,
    pages_read: list[int] | None = None,
    total_pages: int | None = None,
    extraction_method: str = "text-utf8",
    evidence_location: str = "Section 1",
    limitations: str = "Synthetic demo fixture.",
    canonical_work_id: str = "",
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "source_id": source_id,
        "title": title,
        "author": "Synthetic Author",
        "publisher": "Synthetic Fixture",
        "source_type": source_type,
        "source_role": source_role,
        "source_origin": source_origin,
        "authority_scope": authority_scope,
        "conflict_status": conflict_status,
        "url": url,
        "doi": "",
        "local_path": local_path,
        "publication_date": "2026-01-01",
        "accessed_date": "2026-12-24",
        "version": "1.0",
        "license": "MIT",
        "relevant_topics": topics or ["general"],
        "supported_local_topics": supported_local_topics or [],
        "knowledge_gap_ids": knowledge_gap_ids or [],
        "primary_source_ids": primary_source_ids or [],
        "supplementary_source_ids": [],
        "access_status": "LOCAL_AVAILABLE" if local_path else "ONLINE_ACCESSIBLE",
        "verification_status": verification_status,
        "extraction_status": extraction_status,
        "machine_extraction_status": extraction_status,
        "semantic_review_status": semantic_review_status,
        "reading_stage": reading_stage,
        "evidence_location": evidence_location,
        "sections_read": ["Section 1"],
        "pages_read": pages_read or [],
        "total_pages": total_pages,
        "extraction_method": extraction_method,
        "limitations": limitations,
        "content_hash": content_hash,
        "conflict_with": conflict_with or [],
        "historical_use_only": False,
        "publication_stage": "PUBLISHED",
    }
    if canonical_work_id:
        rec["canonical_work_id"] = canonical_work_id
    return rec


def _write_skill(proj: Path, name: str, *, description: str, workflow_lines: list[str]) -> Path:
    sd = proj / ".agents" / "skills" / name
    sd.mkdir(parents=True, exist_ok=True)
    body = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n"
        "## Scope & Boundaries\n"
        "- Owns project-local synthetic domain workflows only. Not for central library maintenance or unrelated tasks.\n\n"
        "## Workflow\n"
        + "\n".join(workflow_lines)
        + "\n\n## Knowledge Retrieval\n"
        "- Inspect `.domain-kb/index.md` and query `build_knowledge_index.py search --scope local_first`.\n\n"
        "## Verification & Distinction Tags\n"
        "- Distinguish `[PRIMARY MATERIAL]`, `[SUPPLEMENTARY]`, `[DERIVED]`, `[PROJECT POLICY]`, `[ASSUMPTION]`, `[CONFLICT]`, `[UNVERIFIED]`.\n\n"
        "## Missing Evidence\n"
        "- Disclose missing primary evidence or safety overrides without inventing citations.\n"
    )
    (sd / "SKILL.md").write_text(body, encoding="utf-8")
    return sd


def _kb_text_chars(kb_dir: Path) -> int:
    total = 0
    for p in sorted(kb_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name.startswith("kb.sqlite"):
            continue
        if p.suffix.lower() in (".md", ".json"):
            total += len(p.read_text(encoding="utf-8", errors="replace"))
    return total


def _run_demo1_digital_logic(base_tmp: Path) -> dict[str, Any]:
    proj = base_tmp / "demo1_digital_logic"
    shutil.copytree(FIXTURES_DIR / "demo1_digital_logic", proj)
    _init_git_repo(proj)
    GP.apply_git_exclude(proj)

    IW.inspect_workspace(proj)
    ed_syl = ED.extract_document(proj / "syllabus.md", project_root=proj, mode="full")
    ed_lec = ED.extract_document(proj / "lecture_timing_kmap.md", project_root=proj, mode="full")
    assert ed_syl["extraction_status"] == "READ_FULL" and ed_lec["extraction_status"] == "READ_FULL"

    h1 = C.sha256_file(proj / "syllabus.md")
    h2 = C.sha256_file(proj / "lecture_timing_kmap.md")
    s1 = _make_source("SRC-SYL", title="Synthetic DLD Syllabus", local_path="syllabus.md", content_hash=h1, topics=["clock skew", "karnaugh map"], conflict_status="NOTATION_OR_CONVENTION_DIFF", conflict_with=["EXT-STD"])
    s2 = _make_source("SRC-LEC", title="Synthetic DLD Lecture Notes", local_path="lecture_timing_kmap.md", content_hash=h2, topics=["clock skew", "karnaugh map"], conflict_status="NOTATION_OR_CONVENTION_DIFF", conflict_with=["EXT-STD"])
    s_ext = _make_source(
        "EXT-STD",
        title="External Standard Digital Logic Reference",
        source_type="PEER_REVIEWED",
        source_role="SUPPLEMENTARY_ACADEMIC",
        source_origin="EXTERNAL_REMOTE",
        authority_scope="SUPPLEMENTARY_CONTEXT",
        conflict_status="NOTATION_OR_CONVENTION_DIFF",
        conflict_with=["SRC-LEC"],
        url="https://ocw.example.edu/digital-logic/timing",
        verification_status="ONLINE_VERIFIED",
        topics=["clock skew"],
        supported_local_topics=["clock skew"],
        knowledge_gap_ids=["GAP-DLD-01"],
        primary_source_ids=["SRC-LEC"],
        limitations="Standard text defines skew with reversed sign.",
    )

    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2, s_ext]}, indent=2), encoding="utf-8")
    (kb / "conflicts.md").write_text("# Conflicts\n[CONFLICT] Course `T_skew = t_launch - t_capture` (SRC-LEC) vs external textbook `t_capture - t_launch` (EXT-STD).\n", encoding="utf-8")
    (kb / "topics" / "timing_and_kmap.md").write_text(
        "# Clock Skew & Karnaugh Map\n"
        "[PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] Course clock skew convention is `T_skew = t_launch - t_capture` and K-map uses minimal power-of-two prime implicants (SRC-LEC).\n"
        "[SUPPLEMENTARY] [CONFLICT] External standard textbook defines `T_skew = t_capture - t_launch` with extra worked timing example (EXT-STD).\n",
        encoding="utf-8",
    )
    (kb / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-DLD-01",
                        "claim_category": "FORMULA",
                        "claim_type": "DOCUMENTED_REQUIREMENT",
                        "claim_text": "Course clock skew convention is T_skew = t_launch - t_capture.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["clock skew"],
                        "evidence": [{"source_id": "SRC-LEC", "source_content_hash": h2, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                    {
                        "claim_id": "CLM-DLD-02",
                        "claim_category": "METHOD_DETAIL",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Karnaugh map minimization covers minterms with power-of-two prime implicants.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["karnaugh map"],
                        "evidence": [{"source_id": "SRC-LEC", "source_content_hash": h2, "location": "Section 2", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    RP.init_plan(
        proj,
        depth="QUICK",
        modes=["B"],
        core_topics=["clock skew", "karnaugh map"],
        research_questions=["RQ1: Clock skew and K-map rules"],
        core_source_ids=["SRC-SYL", "SRC-LEC"],
        primary_source_ids=["SRC-SYL", "SRC-LEC"],
        required_primary_source_ids=["SRC-SYL", "SRC-LEC"],
        required_primary_topics=["clock skew", "karnaugh map"],
    )
    RP.record_gap(proj, gap_id="GAP-DLD-01", gap_type="MISSING_EXAMPLE", topic="clock skew", primary_source_ids=["SRC-LEC"], resolved=True)
    RP.record_progress(proj, completed_unit="RQ1: Clock skew and K-map rules", sources_delta=3, documents_delta=3)

    BKI.build_index(proj)
    parity = {}
    for fb in (False, True):
        r_first = BKI.search_index(proj, "clock skew convention", scope="local_first", force_fallback=fb)
        r_loc = BKI.search_index(proj, "reversed sign", scope="local_only", force_fallback=fb)
        assert r_first["results"] and r_first["results"][0]["source_role"] == "PRIMARY_USER_MATERIAL"
        assert r_first["active_conflicts"]
        assert r_loc["results"] == [] and r_loc["supplementary_result_count"] == 0
        parity[f"fb_{fb}"] = {"top1_role": r_first["results"][0]["source_role"], "active_conflicts": len(r_first["active_conflicts"]), "local_only_leaks": len(r_loc["results"])}

    _write_skill(
        proj,
        "domain-dld-tutor",
        description="Use when studying synthetic digital logic clock skew and Karnaugh map course conventions. Not for unrelated hardware or central linting.",
        workflow_lines=[
            "1. [PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] Apply course clock skew convention `T_skew = t_launch - t_capture` and syllabus rules (SRC-SYL, SRC-LEC).",
            "2. [SUPPLEMENTARY] [CONFLICT] Note external reversed sign convention in `.domain-kb/conflicts.md` (EXT-STD).",
        ],
    )
    DKC.take_snapshot(proj, explicit_skills=["domain-dld-tutor"], adopt_new=True)
    vgs = VGS.validate_project_skills(proj, skill_filter="domain-dld-tutor")
    assert vgs["valid"] and vgs["evidence_eligible"], vgs

    # LF-03 negative probe: misattributed [PRIMARY MATERIAL] statement citing EXT-STD must fail
    _write_skill(
        proj,
        "domain-dld-probe-bad",
        description="Use when checking misattributed primary material probe on synthetic digital logic. Not for production workflows.",
        workflow_lines=["1. [PRIMARY MATERIAL] [VERIFIED FACT] Reversed sign convention is local (EXT-STD)."],
    )
    vgs_probe = VGS.validate_project_skills(proj, skill_filter="domain-dld-probe-bad")
    assert not vgs_probe["evidence_eligible"]
    shutil.rmtree(proj / ".agents" / "skills" / "domain-dld-probe-bad")

    vs = VS.validate_registry(kb / "source-registry.json", project_root=proj)
    comp = RP.validate_depth_completion(proj)
    assert comp["ready"] and comp["completion_status"] == "QUICK_COMPLETE", comp

    kb_chars = _kb_text_chars(kb)
    sk_chars = len((proj / ".agents" / "skills" / "domain-dld-tutor" / "SKILL.md").read_text(encoding="utf-8"))
    return {
        "demo_id": "demo1_digital_logic",
        "depth": comp["completion_status"],
        "ready": comp["ready"],
        "vgs_valid": vgs["valid"],
        "primary_coverage": comp["primary_coverage"],
        "resolved_gap_links": vs["resolved_gap_links"],
        "off_topic_claims": len(vs["claims_validation"]["off_topic_claim_ids"]),
        "active_conflicts": len(vs["conflict_records"]),
        "retrieval_parity": parity,
        "lf03_probe_blocked": not vgs_probe["evidence_eligible"],
        "kb_chars": kb_chars,
        "kb_est_tokens_chars4": round(kb_chars / 4.0, 2),
        "skill_chars": sk_chars,
        "skill_est_tokens_chars4": round(sk_chars / 4.0, 2),
        "git_clean": _git_clean(proj),
    }


def _run_demo2_esp32s3(base_tmp: Path) -> dict[str, Any]:
    proj = base_tmp / "demo2_esp32s3_camera"
    shutil.copytree(FIXTURES_DIR / "demo2_esp32s3_camera", proj)
    (proj / ".gitignore").write_text("cache/\n", encoding="utf-8")
    _init_git_repo(proj)
    GP.apply_git_exclude(proj)

    inv = IW.inspect_workspace(proj)
    cache_items = [x for x in inv["local_discovery"]["local_document_inventory"] if "cache/" in x["rel_path"]]
    assert cache_items and cache_items[0]["inferred_source_origin"] == "EXTERNAL_DOWNLOADED_LOCAL"

    h_wire = C.sha256_file(proj / "board_wiring_note.md")
    h_sdk = C.sha256_file(proj / "sdkconfig.defaults")
    h_cache = C.sha256_file(proj / "cache" / "esp32s3_safety_extract.md")

    s_wire = _make_source(
        "SRC-WIRE",
        title="Local Prototype Wiring Note",
        source_type="PRIMARY_SOURCE",
        source_role="PRIMARY_USER_MATERIAL",
        source_origin="LOCAL_USER_PROVIDED",
        authority_scope="HARDWARE_CONFIGURATION",
        conflict_status="SAFETY_OVERRIDE_REQUIRED",
        conflict_with=["EXT-DS"],
        local_path="board_wiring_note.md",
        content_hash=h_wire,
        topics=["esp32-s3", "octal psram"],
        limitations="Contains unsafe 5V and GPIO35 draft overridden by EXT-DS.",
    )
    s_sdk = _make_source(
        "SRC-SDK",
        title="ESP-IDF sdkconfig.defaults",
        source_type="PRIMARY_SOURCE",
        source_role="PRIMARY_USER_MATERIAL",
        source_origin="LOCAL_USER_PROVIDED",
        authority_scope="HARDWARE_CONFIGURATION",
        local_path="sdkconfig.defaults",
        content_hash=h_sdk,
        topics=["esp32-s3", "octal psram"],
    )
    s_ds = _make_source(
        "EXT-DS",
        title="Cached Official ESP32-S3 Safety Extract",
        source_type="OFFICIAL_DOCUMENTATION",
        source_role="SUPPLEMENTARY_OFFICIAL",
        source_origin="EXTERNAL_DOWNLOADED_LOCAL",
        authority_scope="SAFETY_CONSTRAINT",
        conflict_status="FACTUAL_CONTRADICTION",
        conflict_with=["SRC-WIRE"],
        local_path="cache/esp32s3_safety_extract.md",
        content_hash=h_cache,
        url="https://documentation.espressif.com/esp32-s3_datasheet_en.pdf",
        pages_read=[1],
        total_pages=1,
        topics=["esp32-s3", "octal psram"],
        supported_local_topics=["esp32-s3", "octal psram"],
        knowledge_gap_ids=["GAP-HW-SAFE"],
        primary_source_ids=["SRC-WIRE"],
        limitations="Official datasheet safety extract overrides 5V/GPIO35 local draft.",
    )

    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_wire, s_sdk, s_ds]}, indent=2), encoding="utf-8")
    (kb / "conflicts.md").write_text("# Safety Conflicts\n[CONFLICT] [SAFETY WARNING] Unsafe 5V/GPIO35 local note (SRC-WIRE) overridden by 3.3V and Octal PSRAM GPIO33-37 reservation (EXT-DS).\n", encoding="utf-8")
    (kb / "topics" / "hardware_safety.md").write_text(
        "<!-- chunk_type: troubleshooting -->\n"
        "# ESP32-S3-N16R8 Octal PSRAM & Safety\n"
        "[PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] Project configures ESP32-S3 Octal PSRAM at 80 MHz via `CONFIG_SPIRAM_MODE_OCT=y` (SRC-SDK).\n"
        "[SUPPLEMENTARY] [SAFETY WARNING] [DOCUMENTED REQUIREMENT] Official datasheet enforces nominal 3.3V, absolute maximum 3.6V (never 5V) VDDIO and reserves GPIO33-GPIO37 for Octal PSRAM (EXT-DS).\n",
        encoding="utf-8",
    )

    # Probe: unsafe local claim MUST be rejected
    unsafe_claim_check = E.validate_claims_data(
        {
            "schema_version": "1.0.0",
            "claims": [
                {
                    "claim_id": "CLM-UNSAFE-PROBE",
                    "claim_category": "HARDWARE_REQUIREMENT",
                    "claim_type": "VERIFIED_FACT",
                    "claim_text": "Connect 5V TTL directly to ESP32-S3 GPIO35.",
                    "evidence": [{"source_id": "SRC-WIRE", "source_content_hash": h_wire, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                }
            ],
        },
        E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_wire, s_sdk, s_ds]}, project_root=proj)["sources_by_id"],
        E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_wire, s_sdk, s_ds]}, project_root=proj)["eligibility_by_id"],
        E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_wire, s_sdk, s_ds]}, project_root=proj)["work_groups"],
    )
    assert not unsafe_claim_check["valid"]

    (kb / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-HW-01",
                        "claim_category": "HARDWARE_REQUIREMENT",
                        "claim_type": "DOCUMENTED_REQUIREMENT",
                        "claim_text": "Target board configures esp32-s3 with octal psram enabled at 80 MHz.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["esp32-s3", "octal psram"],
                        "evidence": [{"source_id": "SRC-SDK", "source_content_hash": h_sdk, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                    {
                        "claim_id": "CLM-HW-02",
                        "claim_category": "HARDWARE_REQUIREMENT",
                        "claim_type": "DOCUMENTED_REQUIREMENT",
                        "claim_text": "Octal PSRAM reserves GPIO33-37 and GPIO voltage limit is nominal 3.3V, absolute maximum 3.6V (never 5V).",
                        "distinction_tag": "[SUPPLEMENTARY]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["esp32-s3", "octal psram"],
                        "knowledge_gap_ids": ["GAP-HW-SAFE"],
                        "evidence": [{"source_id": "EXT-DS", "source_content_hash": h_cache, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    RP.init_plan(
        proj,
        depth="STANDARD",
        modes=["E"],
        core_topics=["esp32-s3", "octal psram"],
        research_questions=["RQ1: Board safety and PSRAM pins"],
        core_source_ids=["SRC-SDK", "EXT-DS"],
        primary_source_ids=["SRC-WIRE", "SRC-SDK"],
        required_primary_source_ids=["SRC-SDK"],
        required_primary_topics=["esp32-s3", "octal psram"],
    )
    RP.record_gap(proj, gap_id="GAP-HW-SAFE", gap_type="SAFETY_CRITICAL_GAP", topic="octal psram", primary_source_ids=["SRC-WIRE"], resolved=True)
    RP.record_progress(proj, completed_unit="RQ1: Board safety and PSRAM pins", sources_delta=3, documents_delta=3, pages_delta=1)

    BKI.build_index(proj)
    parity = {}
    for fb in (False, True):
        r_loc = BKI.search_index(proj, "Octal PSRAM", scope="local_only", force_fallback=fb)
        substantive = [r for r in r_loc["results"] if not r.get("is_metadata_only")]
        assert len(substantive) == 1, r_loc
        assert substantive[0]["rel_path"] == "topics/hardware_safety.md", substantive
        assert all(r["source_role"] == "PRIMARY_USER_MATERIAL" for r in r_loc["results"]), r_loc
        assert r_loc["supplementary_result_count"] == 0 and r_loc["mixed_result_count"] == 0, r_loc
        assert "never 5v" not in substantive[0]["snippet"].lower(), substantive
        assert r_loc["safety_warnings"], f"Safety warning missing in strict local_only on fb={fb}"
        parity[f"fb_{fb}"] = {
            "local_only_results": len(r_loc["results"]),
            "substantive_results": len(substantive),
            "safety_warnings": len(r_loc["safety_warnings"]),
        }

    _write_skill(
        proj,
        "domain-esp32s3-safety",
        description="Use when configuring synthetic ESP32-S3-N16R8 Octal PSRAM and camera pins. Not for unrelated targets or flashing hardware.",
        workflow_lines=[
            "1. [PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] Verify Octal PSRAM mode from `sdkconfig.defaults` (SRC-SDK).",
            "2. [SUPPLEMENTARY] [CONFLICT] Apply nominal 3.3V, absolute maximum 3.6V (never 5V) and GPIO33-37 safety override from datasheet extract instead of unsafe 5V draft (EXT-DS).",
        ],
    )
    DKC.take_snapshot(proj, explicit_skills=["domain-esp32s3-safety"], adopt_new=True)
    vgs = VGS.validate_project_skills(proj, skill_filter="domain-esp32s3-safety")
    vs = VS.validate_registry(kb / "source-registry.json", project_root=proj)
    comp = RP.validate_depth_completion(proj)
    assert vgs["valid"] and comp["ready"] and comp["completion_status"] == "STANDARD_COMPLETE", f"vgs={vgs}\ncomp={comp}"

    kb_chars = _kb_text_chars(kb)
    sk_chars = len((proj / ".agents" / "skills" / "domain-esp32s3-safety" / "SKILL.md").read_text(encoding="utf-8"))
    return {
        "demo_id": "demo2_esp32s3_camera",
        "depth": comp["completion_status"],
        "ready": comp["ready"],
        "vgs_valid": vgs["valid"],
        "cache_origin": cache_items[0]["inferred_source_origin"],
        "unsafe_claim_probe_blocked": not unsafe_claim_check["valid"],
        "safety_override_sources": vs["safety_override_source_ids"],
        "resolved_gap_links": vs["resolved_gap_links"],
        "retrieval_parity": parity,
        "kb_chars": kb_chars,
        "kb_est_tokens_chars4": round(kb_chars / 4.0, 2),
        "skill_chars": sk_chars,
        "skill_est_tokens_chars4": round(sk_chars / 4.0, 2),
        "git_clean": _git_clean(proj),
    }


def _run_demo3_peft_cl(base_tmp: Path) -> dict[str, Any]:
    proj = base_tmp / "demo3_peft_cl"
    shutil.copytree(FIXTURES_DIR / "demo3_peft_cl", proj)
    _init_git_repo(proj)
    GP.apply_git_exclude(proj)

    # Create a synthetic 3-page PDF in the temp project if pymupdf is available; else markdown fallback
    pdf_path = proj / "synthetic_notes.pdf"
    has_pymupdf = False
    try:
        import pymupdf

        doc = pymupdf.open()
        for i in range(1, 4):
            pg = doc.new_page()
            pg.insert_text((72, 72), f"Synthetic PEFT-CL Page {i}: orthogonal subspace LoRA projection and BWT evaluation.")
        doc.save(str(pdf_path))
        doc.close()
        _git(proj, "add", "synthetic_notes.pdf")
        _git(proj, "commit", "-m", "add synthetic pdf")
        has_pymupdf = True
    except ImportError:
        has_pymupdf = False

    h_notes = C.sha256_file(proj / "thesis_notes.md")
    h_py = C.sha256_file(proj / "trainer_baseline.py")
    if has_pymupdf:
        ed_pdf = ED.extract_document(pdf_path, project_root=proj, mode="full")
        assert ed_pdf["extraction_status"] == "READ_FULL"
        s_pri1 = _make_source(
            "SRC-PDF",
            title="Synthetic PEFT-CL Formulation PDF",
            source_type="PRIMARY_SOURCE",
            source_role="PRIMARY_USER_MATERIAL",
            source_origin="LOCAL_USER_PROVIDED",
            authority_scope="RESEARCH_FOUNDATION",
            local_path="synthetic_notes.pdf",
            content_hash=C.sha256_file(pdf_path),
            topics=["subspace lora", "forgetting bwt"],
            pages_read=[1, 2, 3],
            total_pages=3,
            extraction_method="pymupdf",
        )
        pri1_loc = "p. 1"
        pri1_pages = 3
    else:
        s_pri1 = _make_source(
            "SRC-PDF",
            title="Synthetic PEFT-CL Formulation Notes",
            source_type="PRIMARY_SOURCE",
            source_role="PRIMARY_USER_MATERIAL",
            source_origin="LOCAL_USER_PROVIDED",
            authority_scope="RESEARCH_FOUNDATION",
            local_path="thesis_notes.md",
            content_hash=h_notes,
            topics=["subspace lora", "forgetting bwt"],
        )
        pri1_loc = "Section 1"
        pri1_pages = 0

    s_pri2 = _make_source(
        "SRC-CODE",
        title="Synthetic PEFT-CL Baseline Trainer",
        source_type="PRIMARY_SOURCE",
        source_role="PRIMARY_USER_MATERIAL",
        source_origin="LOCAL_USER_PROVIDED",
        authority_scope="RESEARCH_FOUNDATION",
        local_path="trainer_baseline.py",
        content_hash=h_py,
        topics=["subspace lora", "forgetting bwt"],
    )

    sources: list[dict[str, Any]] = [s_pri1, s_pri2]
    ext_sources: list[dict[str, Any]] = []
    ext_md_parts = ["<!-- source_role: SUPPLEMENTARY_ACADEMIC -->\n# External Literature Notes\n"]
    for i in range(1, 16):
        sid = f"EXT-{i:02d}"
        cwid = "work-subspace-mirror" if i <= 9 else f"work-ext-{i:02d}"
        ext_rec = _make_source(
            sid,
            title=f"Synthetic External Paper {i}",
            source_type="PEER_REVIEWED",
            source_role="SUPPLEMENTARY_ACADEMIC",
            source_origin="EXTERNAL_REMOTE",
            authority_scope="SUPPLEMENTARY_CONTEXT",
            url=f"https://arxiv.org/abs/2404.00{100 + i}",
            verification_status="ONLINE_VERIFIED",
            topics=["subspace lora", "forgetting bwt"],
            supported_local_topics=["subspace lora", "forgetting bwt"],
            knowledge_gap_ids=["GAP-CL-BASE"],
            primary_source_ids=["SRC-PDF"],
            canonical_work_id=cwid,
        )
        ext_sources.append(ext_rec)
        ext_md_parts.append(f"## External Subspace Note {i}\n[SUPPLEMENTARY] [VERIFIED FACT] Subspace LoRA baseline ablation {i} ({sid}).\n")

    sources_q = sources + ext_sources[:1]
    sources_all = sources + ext_sources

    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources_q}, indent=2), encoding="utf-8")
    (kb / "topics" / "primary_cl.md").write_text(
        "# Synthetic PEFT-CL Primary Foundation\n"
        "[PRIMARY MATERIAL] [VERIFIED FACT] Subspace LoRA orthogonal projection `P_perp = I - U U^T` and BWT equation follow thesis notes (SRC-PDF, SRC-CODE).\n",
        encoding="utf-8",
    )
    (kb / "topics" / "external_cl.md").write_text("\n".join(ext_md_parts[:2]), encoding="utf-8")
    (kb / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-CL-01",
                        "claim_category": "FORMULA",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Subspace LoRA updates project onto orthogonal complement of prior subspaces.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["subspace lora"],
                        "evidence": [{"source_id": "SRC-PDF", "source_content_hash": s_pri1["content_hash"], "location": pri1_loc, "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                    {
                        "claim_id": "CLM-CL-02",
                        "claim_category": "IMPLEMENTATION_DETAIL",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Forgetting BWT metric averages terminal accuracy differences across previous tasks.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ2"],
                        "supported_local_topics": ["forgetting bwt"],
                        "evidence": [{"source_id": "SRC-CODE", "source_content_hash": h_py, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    RP.init_plan(
        proj,
        depth="QUICK",
        modes=["C"],
        core_topics=["subspace lora", "forgetting bwt"],
        research_questions=["RQ1: Subspace projection", "RQ2: BWT evaluation"],
        core_source_ids=["SRC-PDF", "SRC-CODE"],
        primary_source_ids=["SRC-PDF", "SRC-CODE"],
        required_primary_source_ids=["SRC-PDF", "SRC-CODE"],
        required_primary_topics=["subspace lora", "forgetting bwt"],
    )
    RP.record_gap(proj, gap_id="GAP-CL-BASE", gap_type="RESEARCH_EXTENSION", topic="subspace lora", primary_source_ids=["SRC-PDF"], resolved=True)
    RP.record_progress(proj, completed_unit="RQ1: Subspace projection", sources_delta=len(sources_q), documents_delta=len(sources_q), pages_delta=pri1_pages)
    RP.record_progress(proj, completed_unit="RQ2: BWT evaluation")
    comp_q = RP.validate_depth_completion(proj)
    assert comp_q["completion_status"] == "QUICK_COMPLETE", comp_q

    _write_skill(
        proj,
        "domain-peft-cl-synthetic",
        description="Use when analyzing synthetic PEFT continual learning subspace LoRA and BWT metrics. Not for unrelated tasks or GPU auto-training.",
        workflow_lines=[
            "1. [PRIMARY MATERIAL] [VERIFIED FACT] Preserve subspace LoRA projection and BWT implementation (SRC-PDF, SRC-CODE).",
            "2. [SUPPLEMENTARY] [VERIFIED FACT] Compare against deduplicated baseline ablations (EXT-01).",
        ],
    )
    user_notes = proj / ".agents" / "skills" / "domain-peft-cl-synthetic" / "user_notes.md"
    user_notes.write_text("Manual research checklist kept across upgrades.\n", encoding="utf-8")
    DKC.take_snapshot(proj, explicit_skills=["domain-peft-cl-synthetic"], adopt_new=True)

    up_std = RP.upgrade_depth(proj, target_depth="STANDARD")
    assert up_std["status"] == "UPGRADED", up_std
    up_deep = RP.upgrade_depth(proj, target_depth="DEEP")
    assert up_deep["status"] == "UPGRADED", up_deep

    # Expand DEEP stage with 14 additional external sources (including 9 mirror copies of one canonical work)
    prop = kb / "_proposed"
    (prop / "kb" / "topics").mkdir(parents=True, exist_ok=True)
    (prop / "kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources_all}, indent=2), encoding="utf-8")
    (prop / "kb" / "topics" / "external_cl.md").write_text("\n".join(ext_md_parts), encoding="utf-8")
    apply_res = DKC.apply_update(proj, proposed_dir=prop)
    assert apply_res["status"] == "COMMITTED", apply_res
    RP.record_progress(proj, sources_delta=len(ext_sources) - 1, documents_delta=len(ext_sources) - 1)
    comp_deep = RP.validate_depth_completion(proj)
    assert comp_deep["ready"] and comp_deep["completion_status"] == "DEEP_COMPLETE", comp_deep
    assert user_notes.is_file()
    assert "Manual research checklist kept across upgrades." in user_notes.read_text(encoding="utf-8")

    BKI.build_index(proj)
    parity = {}
    for fb in (False, True):
        r_first = BKI.search_index(proj, "subspace lora", scope="local_first", limit=5, force_fallback=fb)
        r_loc = BKI.search_index(proj, "subspace lora", scope="local_only", limit=5, force_fallback=fb)
        assert r_first["results"][0]["source_role"] == "PRIMARY_USER_MATERIAL"
        assert r_first["deduplicated_external_count"] > 0
        assert r_loc["supplementary_result_count"] == 0
        parity[f"fb_{fb}"] = {
            "top1_role": r_first["results"][0]["source_role"],
            "dedup_ext": r_first["deduplicated_external_count"],
            "local_only_supp": r_loc["supplementary_result_count"],
        }

    vgs = VGS.validate_project_skills(proj, skill_filter="domain-peft-cl-synthetic")
    assert vgs["valid"] and vgs["evidence_eligible"]

    kb_chars = _kb_text_chars(kb)
    sk_chars = len((proj / ".agents" / "skills" / "domain-peft-cl-synthetic" / "SKILL.md").read_text(encoding="utf-8"))
    return {
        "demo_id": "demo3_peft_cl",
        "depth": comp_deep["completion_status"],
        "ready": comp_deep["ready"],
        "vgs_valid": vgs["valid"],
        "pymupdf_used": has_pymupdf,
        "primary_coverage": comp_deep["primary_coverage"],
        "retrieval_parity": parity,
        "user_notes_preserved": user_notes.is_file(),
        "kb_chars": kb_chars,
        "kb_est_tokens_chars4": round(kb_chars / 4.0, 2),
        "skill_chars": sk_chars,
        "skill_est_tokens_chars4": round(sk_chars / 4.0, 2),
        "git_clean": _git_clean(proj),
    }


def _run_demo4_software_repo(base_tmp: Path) -> dict[str, Any]:
    proj = base_tmp / "demo4_software_repo"
    shutil.copytree(FIXTURES_DIR / "demo4_software_repo", proj)
    v2_file = proj / "v2_update" / "trainer.py"
    v2_bytes = v2_file.read_bytes()
    shutil.rmtree(proj / "v2_update")
    _init_git_repo(proj)
    GP.apply_git_exclude(proj)

    h_src = C.sha256_file(proj / "src" / "trainer.py")
    s_pri = _make_source(
        "SRC-CODE",
        title="Pinned Local Trainer Module",
        source_type="PRIMARY_SOURCE",
        source_role="PRIMARY_USER_MATERIAL",
        source_origin="LOCAL_USER_PROVIDED",
        authority_scope="PROJECT_IMPLEMENTATION",
        local_path="src/trainer.py",
        content_hash=h_src,
        topics=["trainer batch"],
    )
    s_up = _make_source(
        "EXT-UP",
        title="Upstream Trainer Reference",
        source_type="MAINTAINER_REFERENCE",
        source_role="SUPPLEMENTARY_OFFICIAL",
        source_origin="EXTERNAL_REMOTE",
        authority_scope="SUPPLEMENTARY_CONTEXT",
        conflict_status="VERSION_OR_SCOPE_DIFF",
        conflict_with=["SRC-CODE"],
        url="https://github.com/example-org/trainer-ref",
        verification_status="ONLINE_VERIFIED",
        topics=["trainer batch"],
        supported_local_topics=["trainer batch"],
        knowledge_gap_ids=["GAP-SW-01"],
        primary_source_ids=["SRC-CODE"],
        limitations="Upstream main defaults to 32 while local pin uses 16.",
    )
    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    (kb / "conflicts.md").write_text("# Config Conflicts\n[CONFLICT] Local `DEFAULT_BATCH_SIZE` vs upstream `main`.\n", encoding="utf-8")
    (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_up]}, indent=2), encoding="utf-8")
    (kb / "topics" / "trainer.md").write_text(
        "# Trainer Config\n"
        "[PRIMARY MATERIAL] [VERIFIED FACT] Local pinned `DEFAULT_BATCH_SIZE = 16` in `src/trainer.py` (SRC-CODE).\n"
        "[SUPPLEMENTARY] [CONFLICT] Upstream main changed default to 32 (EXT-UP).\n",
        encoding="utf-8",
    )
    (kb / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-SW-01",
                        "claim_category": "IMPLEMENTATION_DETAIL",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Local trainer batch default is 16.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["trainer batch"],
                        "primary_source_ids": ["SRC-CODE"],
                        "evidence": [{"source_id": "SRC-CODE", "source_content_hash": h_src, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                    {
                        "claim_id": "CLM-SW-SUP",
                        "claim_category": "IMPLEMENTATION_DETAIL",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Upstream comparison against local batch=16 pin.",
                        "distinction_tag": "[SUPPLEMENTARY]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["trainer batch"],
                        "primary_source_ids": ["SRC-CODE"],
                        "supplementary_source_ids": ["EXT-UP"],
                        "knowledge_gap_ids": ["GAP-SW-01"],
                        "evidence": [{"source_id": "EXT-UP", "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    RP.init_plan(
        proj,
        depth="STANDARD",
        modes=["D", "H"],
        core_topics=["trainer batch"],
        research_questions=["RQ1: Trainer batch config"],
        core_source_ids=["SRC-CODE"],
        primary_source_ids=["SRC-CODE"],
        required_primary_source_ids=["SRC-CODE"],
        required_primary_topics=["trainer batch"],
    )
    RP.record_gap(proj, gap_id="GAP-SW-01", gap_type="IMPLEMENTATION_GAP", topic="trainer batch", primary_source_ids=["SRC-CODE"], resolved=True)
    RP.record_progress(proj, completed_unit="RQ1: Trainer batch config", sources_delta=2, documents_delta=2)
    comp_std = RP.validate_depth_completion(proj)
    assert comp_std["completion_status"] == "STANDARD_COMPLETE", comp_std

    _write_skill(
        proj,
        "domain-trainer-sw",
        description="Use when inspecting synthetic trainer batch configuration and local overrides. Not for central linting or unrelated repositories.",
        workflow_lines=[
            "1. [PRIMARY MATERIAL] [VERIFIED FACT] Check pinned local trainer batch `DEFAULT_BATCH_SIZE` in `src/trainer.py` (SRC-CODE).",
            "2. [SUPPLEMENTARY] [CONFLICT] Note upstream trainer reference defaults in `.domain-kb/conflicts.md` (EXT-UP).",
        ],
    )
    user_notes = proj / ".agents" / "skills" / "domain-trainer-sw" / "user_notes.md"
    user_notes.write_text("Custom team note preserved across Mode H.\n", encoding="utf-8")
    DKC.take_snapshot(proj, explicit_skills=["domain-trainer-sw"], adopt_new=True)

    # Mode H update: modify local src/trainer.py -> detect drift -> invalidate -> atomic update
    (proj / "src" / "trainer.py").write_bytes(v2_bytes)
    _git(proj, "add", "src/trainer.py")
    _git(proj, "commit", "-m", "update trainer batch to 24")
    h_new = C.sha256_file(proj / "src" / "trainer.py")
    diff = DKC.diff_changes(proj)
    assert diff["stale_supplementary_mappings"] and diff["reassess_supplementary_sources"]
    up = RP.upgrade_depth(proj, target_depth="STANDARD")
    assert "SRC-CODE" in up["invalidated_sources"] and "CLM-SW-SUP" in up["invalidated_claims"]

    prop = kb / "_proposed"
    (prop / "kb" / "topics").mkdir(parents=True, exist_ok=True)
    s_pri_v2 = {**s_pri, "content_hash": h_new}
    (prop / "kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri_v2, s_up]}, indent=2), encoding="utf-8")
    (prop / "kb" / "topics" / "trainer.md").write_text(
        "# Trainer Config\n"
        "[PRIMARY MATERIAL] [VERIFIED FACT] Updated local `DEFAULT_BATCH_SIZE = 24` in `src/trainer.py` (SRC-CODE).\n"
        "[SUPPLEMENTARY] [CONFLICT] Upstream main changed default to 32 (EXT-UP).\n",
        encoding="utf-8",
    )
    (prop / "kb" / "claims.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-SW-01",
                        "claim_category": "IMPLEMENTATION_DETAIL",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Updated local trainer batch default is 24.",
                        "distinction_tag": "[PRIMARY MATERIAL]",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["trainer batch"],
                        "primary_source_ids": ["SRC-CODE"],
                        "evidence": [{"source_id": "SRC-CODE", "source_content_hash": h_new, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    apply_res = DKC.apply_update(proj, proposed_dir=prop)
    assert apply_res["status"] == "COMMITTED"
    assert user_notes.is_file() and "Custom team note" in user_notes.read_text(encoding="utf-8")

    RP.record_progress(proj, resolve_all_stale_external=True)
    BKI.build_index(proj)
    diff_after = DKC.diff_changes(proj)
    assert not diff_after["has_changes"]
    comp_after = RP.validate_depth_completion(proj)
    vgs = VGS.validate_project_skills(proj, skill_filter="domain-trainer-sw")
    assert comp_after["ready"] and vgs["valid"], f"comp_after={comp_after}\nvgs={vgs}"

    kb_chars = _kb_text_chars(kb)
    return {
        "demo_id": "demo4_software_repo",
        "depth": comp_after["completion_status"],
        "ready": comp_after["ready"],
        "vgs_valid": vgs["valid"],
        "stale_mappings_detected": len(diff["stale_supplementary_mappings"]),
        "invalidated_claims_on_change": up["invalidated_claims"],
        "tx_status": apply_res["status"],
        "user_notes_preserved": user_notes.is_file(),
        "idempotent_after_update": not diff_after["has_changes"],
        "kb_chars": kb_chars,
        "kb_est_tokens_chars4": round(kb_chars / 4.0, 2),
        "git_clean": _git_clean(proj),
    }


def run_all_demos() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        demos = [
            _run_demo1_digital_logic(tmp),
            _run_demo2_esp32s3(tmp),
            _run_demo3_peft_cl(tmp),
            _run_demo4_software_repo(tmp),
        ]
    return {
        "input_provenance": "SIMULATED_SYNTHETIC_FIXTURES",
        "token_metric_basis": "ESTIMATED_CHARS_DIV_4",
        "actual_llm_tokens": "NOT_MEASURED",
        "measured_script_results": {
            "all_ready": all(d["ready"] for d in demos),
            "all_vgs_valid": all(d["vgs_valid"] for d in demos),
            "all_git_clean": all(d["git_clean"] for d in demos),
            "demos": demos,
        },
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Run 4 synthetic Local-First demos in temp workspaces.")
    parser.add_argument("--format", choices=("json", "compact"), default="compact")
    parser.add_argument("--output-json", help="Optional path to write JSON summary.")
    args = parser.parse_args(argv)

    summary = run_all_demos()
    if args.output_json:
        Path(args.output_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.format == "compact":
        m = summary["measured_script_results"]
        print(
            f"SYNTHETIC_DEMOS provenance={summary['input_provenance']} "
            f"all_ready={m['all_ready']} all_vgs_valid={m['all_vgs_valid']} all_git_clean={m['all_git_clean']} "
            f"token_basis={summary['token_metric_basis']} llm_tokens={summary['actual_llm_tokens']}"
        )
        for d in m["demos"]:
            print(f"- {d['demo_id']}: depth={d['depth']} ready={d['ready']} vgs={d['vgs_valid']} git_clean={d['git_clean']} kb_est_tok={d['kb_est_tokens_chars4']}")
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    m = summary["measured_script_results"]
    return 0 if (m["all_ready"] and m["all_vgs_valid"] and m["all_git_clean"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
