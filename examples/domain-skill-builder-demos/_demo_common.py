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
