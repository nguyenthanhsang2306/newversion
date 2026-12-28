"""Synthetic Local-First demos (PEFT/CL research + software repo)."""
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
