"""Read-only release verifier for V5.1-Hardened with optional isolated ZIP extraction smoke check."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from sync_office_common import _assert_no_reparse_ancestors, _lexical_abs  # noqa: E402
import update_release_metadata as URM  # noqa: E402

ROOT = TOOLS_DIR.parent


def _run_py(script: Path, *args: str, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    merged["PYTHONDONTWRITEBYTECODE"] = "1"
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(cwd),
        env=merged,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )


def _run_ps(ps_exe: str, args: list[str], *, cwd: Path, timeout: int = 120) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            [ps_exe, *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return None


def resolve_powershell_exe() -> str | None:
    if sys.platform == "win32":
        return shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh")
    return shutil.which("pwsh") or shutil.which("powershell.exe")


def _validate_zip_members(zf: zipfile.ZipFile, extract_dir: Path) -> str | None:
    extract_resolved = extract_dir.resolve()
    for info in zf.infolist():
        raw_name = info.filename
        win_p = PureWindowsPath(raw_name)
        norm = raw_name.replace("\\", "/")
        posix = PurePosixPath(norm)
        if (
            win_p.drive
            or win_p.is_absolute()
            or posix.is_absolute()
            or ".." in posix.parts
            or raw_name.startswith(("/", "\\"))
        ):
            return f"UNSAFE_ZIP_MEMBER:{raw_name}"
        if stat.S_ISLNK(info.external_attr >> 16):
            return f"SYMLINK_ZIP_MEMBER:{raw_name}"
        target = (extract_resolved / posix).resolve()
        if target != extract_resolved and not target.is_relative_to(extract_resolved):
            return f"UNSAFE_ZIP_MEMBER:{raw_name}"
    return None


def _verify_smoke_installed_project(extract_dir: Path, proj_dir: Path, packed_files: int) -> dict[str, Any] | None:
    ledger_p = proj_dir / ".agents" / "installed-skills.json"
    if not ledger_p.is_file():
        return {"status": "FAILED_MISSING_LEDGER", "passed": False, "packed_files": packed_files}
    try:
        ledger = json.loads(ledger_p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"status": "FAILED_INVALID_LEDGER", "passed": False, "packed_files": packed_files}
    if ledger.get("schema_version") != "5.0.0" or not isinstance(ledger.get("managed_skills"), list):
        return {"status": "FAILED_INVALID_LEDGER", "passed": False, "packed_files": packed_files}
    managed_map = {
        row.get("skill_name"): row
        for row in ledger["managed_skills"]
        if isinstance(row, dict) and isinstance(row.get("skill_name"), str)
    }
    expected_skills = {"android-adb-device-ops", "token-budget-guard"}
    if set(managed_map) != expected_skills:
        return {
            "status": "FAILED_LEDGER_SKILLS_MISMATCH",
            "passed": False,
            "packed_files": packed_files,
            "found": sorted(managed_map),
        }
    for sk_name in sorted(expected_skills):
        sk_dir = proj_dir / ".agents" / "skills" / sk_name
        if not sk_dir.is_dir():
            return {"status": f"FAILED_MISSING_SKILL_DIR:{sk_name}", "passed": False, "packed_files": packed_files}
        exp_hash, _ = URM.tree_sha256_and_count(extract_dir / "skills" / sk_name)
        inst_hash, _ = URM.tree_sha256_and_count(sk_dir)
        if managed_map[sk_name].get("tree_sha256") != exp_hash or inst_hash != exp_hash:
            return {"status": f"FAILED_SKILL_HASH:{sk_name}", "passed": False, "packed_files": packed_files}
    agents_p = proj_dir / "AGENTS.md"
    if not agents_p.is_file():
        return {"status": "FAILED_MISSING_AGENTS_MD", "passed": False, "packed_files": packed_files}
    agents_txt = agents_p.read_text(encoding="utf-8")
    if (
        "<!-- personal-ai-skills-library:language-policy:start -->" not in agents_txt
        or "<!-- personal-ai-skills-library:skill-routing:start -->" not in agents_txt
    ):
        return {"status": "FAILED_POLICY_MARKERS", "passed": False, "packed_files": packed_files}
    return None


def _package_smoke_test(root: Path) -> dict[str, Any]:
    ps_exe = resolve_powershell_exe()
    if not ps_exe:
        return {"status": "BLOCKED_NO_POWERSHELL", "passed": False}

    with tempfile.TemporaryDirectory(prefix="v51_pkg_smoke_") as td:
        td_path = Path(td)
        zip_path = td_path / "release_smoke.zip"
        extract_dir = td_path / "extracted"
        proj_dir = td_path / "sample_project"
        extract_dir.mkdir(parents=True, exist_ok=True)
        proj_dir.mkdir(parents=True, exist_ok=True)

        # Reuse exact clean file selection as CHECKSUMS.sha256 so packaged set matches checksums 1:1.
        clean_files = URM._iter_clean_files(root, root_for_git=root)
        packed_files = 0
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fp in clean_files:
                rel = fp.relative_to(root).as_posix()
                zf.write(fp, rel)
                packed_files += 1

        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                return {"status": f"CORRUPT_ZIP_ENTRY:{bad}", "passed": False, "packed_files": packed_files}
            member_err = _validate_zip_members(zf, extract_dir)
            if member_err is not None:
                return {"status": member_err, "passed": False, "packed_files": packed_files}
            zf.extractall(extract_dir)

        launcher = extract_dir / "use-skills.ps1"
        if not launcher.is_file() or not (extract_dir / "CHECKSUMS.sha256").is_file():
            return {"status": "MISSING_LAUNCHER_OR_CHECKSUMS", "passed": False, "packed_files": packed_files}

        # Verify ALL extracted checksums + manifest/audit hashes inside isolated extracted copy.
        meta_res = _run_py(extract_dir / "tools" / "update_release_metadata.py", "--check", cwd=extract_dir)
        if meta_res.returncode != 0:
            return {
                "status": "FAILED_EXTRACTED_CHECKSUMS",
                "passed": False,
                "packed_files": packed_files,
                "stderr": (meta_res.stdout + meta_res.stderr)[:500],
            }

        # Verify full standalone test_release_integrity inside extracted copy with explicit standalone scope.
        integ_res = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "tests.test_release_integrity"],
            cwd=str(extract_dir),
            env={
                **os.environ,
                "REQUIRE_INTERNAL_CHECKSUMS": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "RELEASE_INTEGRITY_SCOPE": "standalone_release",
            },
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            check=False,
        )
        if integ_res.returncode != 0:
            return {
                "status": "FAILED_EXTRACTED_INTEGRITY",
                "passed": False,
                "packed_files": packed_files,
                "stderr": (integ_res.stdout + integ_res.stderr)[:500],
            }

        list_res = _run_ps(
            ps_exe,
            ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher), "-List"],
            cwd=extract_dir,
        )
        if list_res is None:
            return {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
        if list_res.returncode != 0 or "android-adb-device-ops" not in list_res.stdout:
            return {
                "status": "FAILED_LIST",
                "passed": False,
                "packed_files": packed_files,
                "returncode": list_res.returncode,
                "stderr": list_res.stderr[:500],
            }

        inst_res = _run_ps(
            ps_exe,
            [
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(launcher),
                "-Preset",
                "android-ops",
                "-Target",
                str(proj_dir),
                "-SkipGitExclude",
            ],
            cwd=extract_dir,
        )
        if inst_res is None:
            return {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
        if inst_res.returncode != 0:
            return {
                "status": "FAILED_INSTALL",
                "passed": False,
                "packed_files": packed_files,
                "returncode": inst_res.returncode,
                "stderr": inst_res.stderr[:500],
            }

        ver_res = _run_ps(
            ps_exe,
            ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher), "-Verify", "-Target", str(proj_dir)],
            cwd=extract_dir,
        )
        if ver_res is None:
            return {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
        if ver_res.returncode != 0 or "[UP-TO-DATE]" not in ver_res.stdout:
            return {
                "status": "FAILED_VERIFY",
                "passed": False,
                "packed_files": packed_files,
                "returncode": ver_res.returncode,
            }
        smoke_err = _verify_smoke_installed_project(extract_dir, proj_dir, packed_files)
        if smoke_err is not None:
            return smoke_err
        return {
            "status": "PASS",
            "passed": True,
            "packed_files": packed_files,
            "returncode": ver_res.returncode,
        }


def verify_release(root: Path, *, package_smoke: bool = False) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    _assert_no_reparse_ancestors(None, root_abs)
    checks: list[dict[str, Any]] = []
    specs = [
        ("office_common", root_abs / "tools" / "sync_office_common.py", ["--check", "--root", str(root_abs)] if False else ["--check"]),
        ("release_metadata", root_abs / "tools" / "update_release_metadata.py", ["--check", "--root", str(root_abs)]),
        ("skill_budget", root_abs / "tools" / "audit_skill_budget.py", ["--check", "--root", str(root_abs)]),
    ]
    all_passed = True
    for name, script, args in specs:
        res = _run_py(script, *args, cwd=root_abs)
        passed = res.returncode == 0
        all_passed = all_passed and passed
        checks.append(
            {
                "name": name,
                "passed": passed,
                "status": "PASS" if passed else "FAIL",
                "returncode": res.returncode,
                "output": (res.stdout + res.stderr).strip()[:600],
            }
        )

    smoke_res = None
    blocked = False
    if package_smoke:
        if all_passed:
            smoke_res = _package_smoke_test(root_abs)
            if str(smoke_res.get("status", "")).startswith("BLOCKED"):
                blocked = True
            all_passed = all_passed and bool(smoke_res.get("passed"))
        else:
            smoke_res = {"status": "SKIPPED_PREFLIGHT_FAILED", "passed": False}

    overall_status = "PASS" if all_passed else ("BLOCKED" if blocked and all(c["passed"] for c in checks) else "FAIL")
    return {
        "schema_version": "1.0.0",
        "root": str(root_abs),
        "status": overall_status,
        "checks": checks,
        "package_smoke": smoke_res,
        "passed": all_passed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify release parity, checksums, skill budgets, and optional package smoke test.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root.")
    parser.add_argument("--package-smoke", action="store_true", help="Build temp clean ZIP, extract, verify checksums/integrity, and test android-ops install.")
    parser.add_argument("--json", action="store_true", help="Emit JSON report.")
    args = parser.parse_args(argv)

    report = verify_release(_lexical_abs(args.root), package_smoke=args.package_smoke)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for row in report["checks"]:
            print(f"[{row['status']}] {row['name']}: {row['output']}")
        if report["package_smoke"] is not None:
            ps = report["package_smoke"]
            tag = "PASS" if ps["passed"] else ("BLOCKED" if str(ps["status"]).startswith("BLOCKED") else "FAIL")
            print(f"[{tag}] package_smoke: {ps['status']} (files={ps.get('packed_files', 0)})")
        print(f"RELEASE_VERIFY status={report['status']} passed={report['passed']}")
    if report["passed"]:
        return 0
    return 2 if report["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
