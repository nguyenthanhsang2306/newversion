"""TDD & regression suite for CG-01..CG-04, QUICK/STANDARD/DEEP research modes, and Codex R1 fixes."""
from __future__ import annotations

import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "domain-skill-builder"
SCRIPTS_DIR = SKILL_DIR / "scripts"
LAUNCHER = ROOT / "use-skills.ps1"
EVALS_DIR = ROOT / "evals"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _common as C  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import inspect_workspace as IW  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import validate_sources as VS  # noqa: E402


def _imp(name: str):
    return importlib.import_module(name)


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        merged_env.pop(k, None)
    if env:
        merged_env.update(env)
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


def _run_ps(cmd_args: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
    if sys.platform == "win32":
        ps_exe = "powershell.exe"
    else:
        ps_exe = shutil.which("pwsh")
        if not ps_exe:
            raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable")
    return subprocess.run(
        [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _make_v2_source(
    source_id: str = "SRC-01",
    *,
    title: str = "Official Reference",
    source_type: str = "OFFICIAL_DOCUMENTATION",
    verification_status: str = "LOCAL_VERIFIED",
    extraction_status: str = "READ_FULL",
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
    evidence_location: str = "Section 1",
    limitations: str = "Fixture source.",
    conflict_with: list[str] | None = None,
    historical_use_only: bool = False,
    canonical_work_id: str = "",
    publication_stage: str = "PUBLISHED",
) -> dict:
    rec = {
        "source_id": source_id,
        "title": title,
        "author": "Test Author",
        "publisher": "Test Org",
        "source_type": source_type,
        "url": url,
        "doi": doi,
        "local_path": local_path,
        "publication_date": "2025-05-01",
        "accessed_date": "2026-12-23",
        "version": "v1.0",
        "license": "Apache-2.0",
        "relevant_topics": topics or ["digital logic"],
        "access_status": "LOCAL_AVAILABLE" if local_path else "ONLINE_ACCESSIBLE",
        "verification_status": verification_status,
        "extraction_status": extraction_status,
        "machine_extraction_status": extraction_status,
        "semantic_review_status": semantic_review_status,
        "reading_stage": reading_stage,
        "evidence_location": evidence_location,
        "sections_read": sections_read or ["Section 1"],
        "pages_read": pages_read if pages_read is not None else [],
        "total_pages": total_pages,
        "extraction_method": "text-utf8",
        "content_hash": content_hash,
        "limitations": limitations,
        "conflict_with": conflict_with or [],
        "historical_use_only": historical_use_only,
        "publication_stage": publication_stage,
    }
    if canonical_work_id:
        rec["canonical_work_id"] = canonical_work_id
    return rec


def _make_skill(
    proj: Path,
    name: str = "domain-logic-tutor",
    *,
    description: str = "Use when working on Digital Logic Boolean algebra, K-maps, and FSM labs. Not for computer vision or backend code.",
    body_extra: str = "Follow Digital Logic rules citing SRC-01 from .domain-kb/topics/logic.md.",
    gen_id: str = "20261223T000000-00000001",
) -> Path:
    sd = proj / ".agents" / "skills" / name
    sd.mkdir(parents=True, exist_ok=True)
    text = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n"
        "## Scope & Boundaries\nOwns Digital Logic tutoring only. Not for backend code.\n\n"
        "## Workflow\n1. Inspect workspace constraints.\n2. Retrieve from .domain-kb/index.md.\n"
        f"3. {body_extra}\n\n"
        "## Verification & Evidence\nLabel claims with [VERIFIED FACT] and check evidence.\n\n"
        "## Missing Evidence\nIf UNAVAILABLE or offline, state gaps without guessing.\n"
    )
    (sd / "SKILL.md").write_text(text, encoding="utf-8")
    (sd / C.BUILDER_META_FILENAME).write_text(
        json.dumps(
            {
                "generator": C.GENERATOR_ID,
                "generator_version": C.GENERATOR_VERSION,
                "skill_name": name,
                "kb_dir": ".domain-kb",
                "generation_id": gen_id,
            }
        ),
        encoding="utf-8",
    )
    return sd


def _make_mixed_pdf(path: Path, page_texts: list[str]) -> None:
    import pymupdf

    doc = pymupdf.open()
    for txt in page_texts:
        page = doc.new_page()
        if txt:
            page.insert_text((72, 72), txt)
    doc.save(str(path))
    doc.close()
