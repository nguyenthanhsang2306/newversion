"""TDD & regression suite for Research-Modes-db2 Findings 01-05 and the Local-First Knowledge Policy (5.0.0-db3)."""
from __future__ import annotations

import contextlib
import importlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "use-skills.ps1"
SKILL_DIR = ROOT / "skills" / "domain-skill-builder"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EVALS_DIR = ROOT / "evals"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import git_privacy as GP  # noqa: E402
import inspect_workspace as IW  # noqa: E402
import research_planner as RP  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import validate_sources as VS  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        merged_env.pop(k, None)
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=merged_env,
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
    _git(proj, "config", "user.email", "test@example.invalid")
    _git(proj, "config", "user.name", "Test User")


def _resolve_powershell_exe(platform_name: str | None = None, which_fn=None) -> str:
    """On Windows always require powershell.exe; on non-Windows require pwsh or skip explicitly."""
    plat = sys.platform if platform_name is None else platform_name
    if plat == "win32":
        return "powershell.exe"
    resolver = shutil.which if which_fn is None else which_fn
    pwsh = resolver("pwsh")
    if pwsh:
        return pwsh
    raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable on non-Windows host")


def _make_pdf(path: Path, page_texts: list[str]) -> None:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for txt in page_texts:
        pg = doc.new_page()
        if txt:
            pg.insert_text((72, 72), txt)
    doc.save(str(path))
    doc.close()


def _make_source(
    source_id: str = "SRC-01",
    *,
    title: str = "Source Title",
    source_type: str = "OFFICIAL_DOCUMENTATION",
    source_role: str | None = None,
    source_origin: str | None = None,
    authority_scope: str | None = None,
    conflict_status: str | None = None,
    verification_status: str = "LOCAL_VERIFIED",
    extraction_status: str = "READ_FULL",
    machine_extraction_status: str | None = None,
    semantic_review_status: str = "REVIEWED",
    reading_stage: str = "FULL_TEXT_READ",
    url: str = "",
    doi: str = "",
    local_path: str = "docs/ref.md",
    content_hash: str = "",
    pages_read: list[int] | None = None,
    total_pages: int | None = None,
    sections_read: list[str] | None = None,
    topics: list[str] | None = None,
    supported_local_topics: list[str] | None = None,
    knowledge_gap_ids: list[str] | None = None,
    primary_source_ids: list[str] | None = None,
    supplementary_source_ids: list[str] | None = None,
    extraction_method: str = "text-utf8",
    coverage_unit: str | None = None,
    evidence_location: str = "Section 1",
    limitations: str = "Fixture source.",
    conflict_with: list[str] | None = None,
    canonical_work_id: str = "",
    user_designated_primary: bool | None = None,
    generated_by_ai: bool | None = None,
) -> dict:
    rec: dict = {
        "source_id": source_id,
        "title": title,
        "author": "Test Author",
        "publisher": "Test Publisher",
        "source_type": source_type,
        "url": url,
        "doi": doi,
        "local_path": local_path,
        "publication_date": "2026-01-01",
        "accessed_date": "2026-12-24",
        "version": "1.0",
        "license": "Apache-2.0",
        "relevant_topics": topics or ["digital logic"],
        "access_status": "LOCAL_AVAILABLE" if local_path else "ONLINE_ACCESSIBLE",
        "verification_status": verification_status,
        "extraction_status": extraction_status,
        "machine_extraction_status": machine_extraction_status or extraction_status,
        "semantic_review_status": semantic_review_status,
        "reading_stage": reading_stage,
        "evidence_location": evidence_location,
        "sections_read": sections_read if sections_read is not None else ["Section 1"],
        "pages_read": pages_read if pages_read is not None else [],
        "total_pages": total_pages,
        "extraction_method": extraction_method,
        "content_hash": content_hash,
        "limitations": limitations,
        "conflict_with": conflict_with or [],
        "historical_use_only": False,
        "publication_stage": "PUBLISHED",
    }
    if source_role is not None:
        rec["source_role"] = source_role
    if source_origin is not None:
        rec["source_origin"] = source_origin
    if authority_scope is not None:
        rec["authority_scope"] = authority_scope
    if conflict_status is not None:
        rec["conflict_status"] = conflict_status
    if supported_local_topics is not None:
        rec["supported_local_topics"] = supported_local_topics
    if knowledge_gap_ids is not None:
        rec["knowledge_gap_ids"] = knowledge_gap_ids
    if primary_source_ids is not None:
        rec["primary_source_ids"] = primary_source_ids
    if supplementary_source_ids is not None:
        rec["supplementary_source_ids"] = supplementary_source_ids
    if coverage_unit is not None:
        rec["coverage_unit"] = coverage_unit
    if canonical_work_id:
        rec["canonical_work_id"] = canonical_work_id
    if user_designated_primary is not None:
        rec["user_designated_primary"] = user_designated_primary
    if generated_by_ai is not None:
        rec["generated_by_ai"] = generated_by_ai
    return rec


def _make_skill(
    proj: Path,
    name: str = "domain-test-skill",
    *,
    description: str = "Use when querying project domain materials and local constraints. Not for unrelated tasks or central skill linting.",
    body_extra: str = "Cite SRC-01 from .domain-kb/topics/main.md.",
) -> Path:
    sd = proj / ".agents" / "skills" / name
    sd.mkdir(parents=True, exist_ok=True)
    text = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n"
        "## Scope & Boundaries\nOwns project-local materials only. Not for unrelated skills.\n\n"
        "## Workflow\n1. Check local primary materials first.\n2. Retrieve via .domain-kb/index.md.\n"
        f"3. {body_extra}\n\n"
        "## Verification & Evidence\nDistinguish [PRIMARY MATERIAL], [SUPPLEMENTARY], [DERIVED], [CONFLICT], [UNVERIFIED].\n\n"
        "## Missing Evidence\nState missing primary or external evidence honestly.\n"
    )
    (sd / "SKILL.md").write_text(text, encoding="utf-8")
    (sd / C.BUILDER_META_FILENAME).write_text(
        json.dumps(
            {
                "generator": C.GENERATOR_ID,
                "generator_version": C.GENERATOR_VERSION,
                "skill_name": name,
                "kb_dir": ".domain-kb",
                "generation_id": "20261224T000000-00000001",
            }
        ),
        encoding="utf-8",
    )
    return sd


class ClockProjectMixin:
    def _setup_clock_project(
        self,
        proj: Path,
        *,
        sources: list[dict] | None = None,
        topics_files: dict[str, str] | None = None,
        claims: list[dict] | None = None,
        depth: str = "STANDARD",
        core_topics: list[str] | None = None,
        research_questions: list[str] | None = None,
        core_source_ids: list[str] | None = None,
        primary_source_ids: list[str] | None = None,
        required_primary_source_ids: list[str] | None = None,
        required_primary_topics: list[str] | None = None,
        no_primary_disclosed: bool = False,
    ) -> tuple[dict, dict]:
        _init_git_repo(proj)
        GP.apply_git_exclude(proj)
        slides = proj / "slides.md"
        slides.write_text("# Timing\nCourse clock skew convention follows rule A.\n", encoding="utf-8")
        hs = C.sha256_file(slides)
        kb = proj / ".domain-kb"
        (kb / "topics").mkdir(parents=True, exist_ok=True)
        local_src = _make_source(
            "SRC-01",
            source_type="UNIVERSITY_MATERIAL",
            title="Course",
            source_origin="LOCAL_USER_PROVIDED",
            source_role="PRIMARY_USER_MATERIAL",
            local_path="slides.md",
            content_hash=hs,
            topics=["clock skew"],
        )
        ext_src = _make_source(
            "EXT-01",
            title="External notes",
            source_role="SUPPLEMENTARY_OFFICIAL",
            source_origin="EXTERNAL_REMOTE",
            local_path="",
            url="https://docs.example.org/reference",
            verification_status="ONLINE_VERIFIED",
            topics=["clock skew"],
            supported_local_topics=["clock skew"],
            primary_source_ids=["SRC-01"],
        )
        src_list = [local_src, ext_src] if sources is None else sources
        (kb / "source-registry.json").write_text(
            json.dumps({"schema_version": "2.0.0", "sources": src_list}),
            encoding="utf-8",
        )
        files_map = (
            {
                "topics/main.md": "# Course notes\n[PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew convention follows rule A (SRC-01).\n",
                "topics/notes.md": "# Extension\n[SUPPLEMENTARY] [VERIFIED FACT] Externalmarker clock skew example (EXT-01).\n",
            }
            if topics_files is None
            else topics_files
        )
        for rel, content in files_map.items():
            fp = kb / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(content, encoding="utf-8")

        claim_list = (
            [
                {
                    "claim_id": "CLM-01",
                    "claim_category": "GENERAL_CONCEPT",
                    "claim_type": "VERIFIED_FACT",
                    "claim_text": "Course clock skew convention follows rule A.",
                    "research_question_ids": ["RQ1"],
                    "supported_local_topics": ["clock skew"],
                    "evidence": [
                        {
                            "source_id": "SRC-01",
                            "source_content_hash": hs,
                            "location": "Section 1",
                            "support_level": "DIRECTLY_SUPPORTED",
                        }
                    ],
                }
            ]
            if claims is None
            else claims
        )
        (kb / "claims.json").write_text(
            json.dumps({"schema_version": "1.0.0", "claims": claim_list}),
            encoding="utf-8",
        )
        rqs = ["RQ1: Clock skew"] if research_questions is None else research_questions
        RP.init_plan(
            proj,
            depth=depth,
            modes=["B"],
            core_topics=["clock skew"] if core_topics is None else core_topics,
            research_questions=rqs,
            core_source_ids=["SRC-01"] if core_source_ids is None else core_source_ids,
            primary_source_ids=["SRC-01"] if primary_source_ids is None else primary_source_ids,
            required_primary_source_ids=["SRC-01"] if required_primary_source_ids is None else required_primary_source_ids,
            required_primary_topics=["clock skew"] if required_primary_topics is None else required_primary_topics,
            no_primary_materials_disclosed=no_primary_disclosed,
        )
        for idx, rq in enumerate(rqs):
            if idx == 0:
                RP.record_progress(proj, completed_unit=rq, sources_delta=len(src_list), documents_delta=len(src_list))
            else:
                RP.record_progress(proj, completed_unit=rq)
        return {"SRC-01": local_src, "EXT-01": ext_src, "hs": hs}, RP.validate_depth_completion(proj)
