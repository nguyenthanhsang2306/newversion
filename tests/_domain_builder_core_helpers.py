"""Offline test suite for domain-skill-builder (skill #34): 16 synthetic workspaces, FTS5, security, installer & eval lock."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "domain-skill-builder"
SCRIPTS_DIR = SKILL_DIR / "scripts"
LAUNCHER = ROOT / "use-skills.ps1"
EVALS_DIR = ROOT / "evals"

sys.path.insert(0, str(SCRIPTS_DIR))
import _common as C  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import inspect_workspace as IW  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import validate_sources as VS  # noqa: E402


def _run_py(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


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


def _make_source(
    source_id: str = "SRC-01",
    *,
    title: str = "Sample Reference",
    source_type: str = "UNIVERSITY_MATERIAL",
    status: str = "LOCAL_VERIFIED",
    extraction: str = "READ_FULL",
    url: str = "",
    doi: str = "",
    local_path: str = "notes/ch1.md",
    content_hash: str = "",
    topics: list[str] | None = None,
    evidence: str = "Section 1",
    limitations: str = "Fixture source.",
    conflict_with: list[str] | None = None,
) -> dict:
    return {
        "source_id": source_id,
        "title": title,
        "author": "Test Author",
        "publisher": "Test Org",
        "source_type": source_type,
        "url": url,
        "doi": doi,
        "local_path": local_path,
        "publication_date": "2026-01-01",
        "accessed_date": "2026-12-23",
        "version": "1.0",
        "license": "CC-BY-4.0",
        "relevant_topics": topics or ["fundamentals"],
        "verification_status": status,
        "extraction_status": extraction,
        "evidence_location": evidence,
        "limitations": limitations,
        "content_hash": content_hash,
        "conflict_with": conflict_with or [],
    }


def _make_generated_skill(
    proj: Path,
    name: str,
    *,
    description: str = "Use when working on digital logic Boolean algebra, K-maps, and FSM lab synthesis grounded in local course notes. Not for central library maintenance or general coding.",
    body_extra: str = "Apply Boolean simplification and synchronous FSM checks citing SRC-01 from .domain-kb/topics/logic.md.",
    gen_id: str = "20261223T000000-00000001",
    with_meta: bool = True,
) -> Path:
    sd = proj / ".agents" / "skills" / name
    sd.mkdir(parents=True, exist_ok=True)
    text = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n"
        "## Scope & Boundaries\nOwns this domain workflow. Not for unrelated tasks.\n\n"
        "## Workflow\n1. Inspect active project files.\n2. Retrieve facts via .domain-kb/index.md.\n3. "
        f"{body_extra}\n\n"
        "## Verification & Evidence\nTag claims with [VERIFIED FACT] or [ASSUMPTION] and check evidence.\n\n"
        "## Missing Evidence\nIf offline or UNAVAILABLE, state gaps clearly without guessing.\n"
    )
    (sd / "SKILL.md").write_text(text, encoding="utf-8")
    if with_meta:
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


MINIMAL_PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
    b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >> endobj\n"
    b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
    b"trailer << /Size 4 /Root 1 0 R >>\nstartxref\n183\n%%EOF\n"
)
