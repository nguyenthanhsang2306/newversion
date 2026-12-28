"""Read-only budget auditor for SKILL.md progressive disclosure and modular Python scripts."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from sync_office_common import _assert_no_reparse_ancestors, _is_reparse_point, _lexical_abs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Unchanged Apache-2.0 upstream skills exceeding 1,300 body tokens retain upstream parity.
UPSTREAM_BODY_EXEMPTIONS: frozenset[str] = frozenset(
    {
        "analytics-data-analysis",
        "docx",
        "pdf",
        "xlsx",
    }
)

MODULARIZED_PYTHON_DIRS: tuple[Path, ...] = (
    Path("skills/domain-skill-builder/scripts"),
    Path("skills/token-budget-guard/scripts"),
    Path("skills/citation-verification/scripts"),
    Path("skills/first-principles-tutor/scripts"),
    Path("skills/math-engineering-verification/scripts"),
    Path("skills/embedded-bringup/scripts"),
    Path("examples/domain-skill-builder-demos"),
    Path("tools"),
)

# Shared core / monolithic utilities kept whole where splitting raises regression risk > benefit
# (e.g., _common.py is a 44.7 KB security-critical leaf imported directly by 30+ scripts and tests).
LEGACY_UNSPLIT_SCRIPTS: frozenset[str] = frozenset(
    {
        "skills/domain-skill-builder/scripts/_common.py",
        "skills/domain-skill-builder/scripts/extract_document.py",
        "skills/domain-skill-builder/scripts/git_privacy.py",
        "skills/domain-skill-builder/scripts/inspect_workspace.py",
        "skills/domain-skill-builder/scripts/validate_generated_skills.py",
        "tools/update_release_metadata.py",
    }
)


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    stripped = text.lstrip("\ufeff")
    lines = stripped.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, stripped.strip()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, stripped.strip()
    meta: dict[str, str] = {}
    current_key: str | None = None
    block_lines: list[str] = []

    def _flush_block() -> None:
        nonlocal current_key, block_lines
        if current_key is not None:
            meta[current_key] = " ".join(part for part in block_lines if part).strip()
        current_key = None
        block_lines = []

    for raw in lines[1:end_idx]:
        if current_key is not None and (not raw.strip() or raw.startswith((" ", "\t"))):
            block_lines.append(raw.strip())
            continue
        _flush_block()
        if ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        key = k.strip()
        val = v.strip()
        if key and val in (">", ">-", "|", "|-"):
            current_key = key
            block_lines = []
        elif key:
            meta[key] = val.strip('"').strip("'")
    _flush_block()
    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def audit_budgets(
    root: Path,
    *,
    max_body_tokens: float = 1300.0,
    max_module_bytes: int = 30000,
    strict_all: bool = False,
) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    _assert_no_reparse_ancestors(None, root_abs)
    skills_dir = root_abs / "skills"
    if skills_dir.exists():
        _assert_no_reparse_ancestors(root_abs, skills_dir)
    manifest_targets: dict[str, float] = {}
    manifest_path = root_abs / "manifests" / "skills-manifest.json"
    if os.path.lexists(manifest_path):
        _assert_no_reparse_ancestors(root_abs, manifest_path)
    if manifest_path.is_file():
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item in manifest_data.get("skills", []):
                if not isinstance(item, dict):
                    continue
                sn = item.get("skill_name")
                tb = item.get("token_budget")
                if isinstance(sn, str) and isinstance(tb, dict) and isinstance(tb.get("tier2_target_max_tokens"), (int, float)):
                    manifest_targets[sn] = float(tb["tier2_target_max_tokens"])
        except (OSError, json.JSONDecodeError):
            pass

    skill_rows: list[dict[str, Any]] = []
    module_rows: list[dict[str, Any]] = []
    split_test_rows: list[dict[str, Any]] = []
    violations: list[str] = []
    warnings: list[str] = []

    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        if _is_reparse_point(skill_md.parent) or _is_reparse_point(skill_md):
            raise RuntimeError(f"Reparse point refused: {skill_md}")
        slug = skill_md.parent.name
        raw = skill_md.read_text(encoding="utf-8")
        meta, body = _split_frontmatter(raw)
        est_tokens = round(len(body) / 4.0, 2)
        total_bytes = skill_md.stat().st_size
        exempt = (slug in UPSTREAM_BODY_EXEMPTIONS) and not strict_all
        name_ok = meta.get("name") == slug
        desc_ok = len(meta.get("description", "")) >= 20
        within_budget = est_tokens <= max_body_tokens
        status = "PASS"
        if not name_ok or not desc_ok:
            status = "FAIL_FRONTMATTER"
            violations.append(f"SKILL.md frontmatter invalid for {slug}")
        elif not within_budget:
            if exempt:
                status = "EXEMPT_UPSTREAM_3P"
            else:
                status = "FAIL_BUDGET"
                violations.append(
                    f"{slug}/SKILL.md exceeds body token budget: {est_tokens} > {max_body_tokens}"
                )
        target_tokens = manifest_targets.get(slug)
        if status == "PASS" and target_tokens is not None and est_tokens > target_tokens:
            warnings.append(
                f"{slug}/SKILL.md exceeds manifest tier2_target_max_tokens: {est_tokens} > {target_tokens}"
            )
        row: dict[str, Any] = {
            "skill": slug,
            "bytes": total_bytes,
            "body_chars": len(body),
            "est_body_tokens": est_tokens,
            "status": status,
        }
        if target_tokens is not None:
            row["manifest_target_tokens"] = target_tokens
        skill_rows.append(row)

    for rel_dir in MODULARIZED_PYTHON_DIRS:
        target = root_abs / rel_dir
        if not target.is_dir():
            continue
        _assert_no_reparse_ancestors(root_abs, target)
        for py in sorted(target.glob("*.py")):
            if _is_reparse_point(py):
                raise RuntimeError(f"Reparse point refused: {py}")
            rel = py.relative_to(root_abs).as_posix()
            size = py.stat().st_size
            exempt = (rel in LEGACY_UNSPLIT_SCRIPTS) and not strict_all
            ok = size < max_module_bytes
            status = "PASS" if ok else ("EXEMPT_LEGACY_SINGLE" if exempt else "FAIL_SIZE")
            if status == "FAIL_SIZE":
                violations.append(f"{rel} exceeds module limit: {size} B >= {max_module_bytes} B")
            module_rows.append({"path": rel, "bytes": size, "status": status})

    tests_dir = root_abs / "tests"
    if tests_dir.exists():
        _assert_no_reparse_ancestors(root_abs, tests_dir)
    split_patterns = (
        "_domain_builder_test_helpers.py",
        "test_domain_builder_findings_*.py",
        "test_domain_builder_local_first_*.py",
        "test_domain_builder_db3_*.py",
        "test_domain_builder_db4_*.py",
        "_domain_builder_core_*.py",
        "test_domain_skill_builder.py",
        "_domain_builder_upgrade_*.py",
        "test_domain_builder_research_upgrade.py",
    )
    seen_tests: set[Path] = set()
    for pat in split_patterns:
        for tp in sorted(tests_dir.glob(pat)):
            if tp in seen_tests:
                continue
            if _is_reparse_point(tp):
                raise RuntimeError(f"Reparse point refused: {tp}")
            seen_tests.add(tp)
            rel = tp.relative_to(root_abs).as_posix()
            size = tp.stat().st_size
            ok = size < max_module_bytes
            status = "PASS" if ok else "FAIL_SIZE"
            if not ok:
                violations.append(f"{rel} exceeds split test limit: {size} B >= {max_module_bytes} B")
            split_test_rows.append({"path": rel, "bytes": size, "status": status})

    v52_test_rows: list[dict[str, Any]] = []
    if tests_dir.exists():
        for tp in sorted(tests_dir.glob("test_v52_*.py")):
            if _is_reparse_point(tp):
                raise RuntimeError(f"Reparse point refused: {tp}")
            rel = tp.relative_to(root_abs).as_posix()
            size = tp.stat().st_size
            ok = size < max_module_bytes
            status = "PASS" if ok else "FAIL_SIZE"
            if not ok:
                violations.append(f"{rel} exceeds V5.2 test size limit: {size} B >= {max_module_bytes} B")
            v52_test_rows.append({"path": rel, "bytes": size, "status": status})

    return {
        "schema_version": "1.0.0",
        "root": str(root_abs),
        "max_body_tokens": max_body_tokens,
        "max_module_bytes": max_module_bytes,
        "skills_checked": len(skill_rows),
        "modules_checked": len(module_rows),
        "split_tests_checked": len(split_test_rows),
        "v52_tests_checked": len(v52_test_rows),
        "warnings": warnings,
        "violations": violations,
        "passed": len(violations) == 0,
        "skills": skill_rows,
        "modules": module_rows,
        "split_tests": split_test_rows,
        "v52_tests": v52_test_rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit SKILL.md token budgets and Python module byte sizes.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to inspect.")
    parser.add_argument("--max-body-tokens", type=float, default=1300.0)
    parser.add_argument("--max-module-bytes", type=int, default=30000)
    parser.add_argument("--strict-all", action="store_true", help="Fail even on legacy exempt files.")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if any violation exists.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)

    report = audit_budgets(
        _lexical_abs(args.root),
        max_body_tokens=args.max_body_tokens,
        max_module_bytes=args.max_module_bytes,
        strict_all=args.strict_all,
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"AUDIT skills={report['skills_checked']} modules={report['modules_checked']} "
            f"split_tests={report['split_tests_checked']} warnings={len(report['warnings'])} "
            f"violations={len(report['violations'])} passed={report['passed']}"
        )
        for w in report["warnings"]:
            print(f"WARNING: {w}")
        for v in report["violations"]:
            print(f"VIOLATION: {v}")
    return 0 if (not args.check or report["passed"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
