"""Synthetic Local-First demos (academic course + ESP32-S3 hardware)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_DEMO_DIR = str(Path(__file__).resolve().parent)
if _DEMO_DIR not in sys.path:
    sys.path.insert(0, _DEMO_DIR)

from _demo_common import (  # noqa: E402
    BKI, C, DEMO_DIR, DKC, E, ED, FIXTURES_DIR, GP, IW, REPO_ROOT, RP, SCRIPTS_DIR, VGS, VS,
    _git, _git_clean, _init_git_repo, _kb_text_chars, _make_source, _write_skill,
)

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
