"""Read-only release verifier for V5.1.1-Hardened with separated eval, ZIP, and standalone smoke checks."""
from __future__ import annotations

import argparse
import json
import os
import re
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


def _scrubbed_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    merged = os.environ.copy()
    for var in ("PYTHONPATH", "PYTHONOPTIMIZE", "PYTHONSTARTUP"):
        merged.pop(var, None)
    merged["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra:
        merged.update(extra)
    return merged


def _run_py(script: Path, *args: str, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(cwd),
        env=_scrubbed_env(env),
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
        norm = raw_name.replace("\\", "/")
        if "\x00" in raw_name:
            return f"UNSAFE_ZIP_MEMBER:{norm}"
        win_p = PureWindowsPath(raw_name)
        posix = PurePosixPath(norm)
        if (
            win_p.drive
            or win_p.is_absolute()
            or posix.is_absolute()
            or ".." in posix.parts
            or raw_name.startswith(("/", "\\"))
        ):
            return f"UNSAFE_ZIP_MEMBER:{norm}"
        if stat.S_ISLNK(info.external_attr >> 16):
            return f"SYMLINK_ZIP_MEMBER:{norm}"
        target = (extract_resolved / posix).resolve()
        if target != extract_resolved and not target.is_relative_to(extract_resolved):
            return f"UNSAFE_ZIP_MEMBER:{norm}"
    return None


def _verify_smoke_installed_project(
    extract_dir: Path,
    proj_dir: Path,
    packed_files: int,
    *,
    expected_skills: set[str] | None = None,
) -> dict[str, Any] | None:
    target_skills = expected_skills if expected_skills is not None else {"domain-skill-builder", "token-budget-guard"}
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
    if set(managed_map) != target_skills:
        return {
            "status": "FAILED_LEDGER_SKILLS_MISMATCH",
            "passed": False,
            "packed_files": packed_files,
            "found": sorted(managed_map),
        }
    for sk_name in sorted(target_skills):
        sk_dir = proj_dir / ".agents" / "skills" / sk_name
        if not sk_dir.is_dir():
            return {"status": f"FAILED_MISSING_SKILL_DIR:{sk_name}", "passed": False, "packed_files": packed_files}
        exp_hash, _ = URM.tree_sha256_and_count(extract_dir / "skills" / sk_name)
        inst_hash, _ = URM.tree_sha256_and_count(sk_dir)
        if managed_map[sk_name].get("tree_sha256") != exp_hash or inst_hash != exp_hash:
            return {"status": f"FAILED_SKILL_HASH:{sk_name}", "passed": False, "packed_files": packed_files}
    agents_p = proj_dir / "AGENTS.md"
    rule_p = proj_dir / ".agents" / "rules" / "language-policy.md"
    route_p = proj_dir / ".agents" / "policies" / "skill-routing.md"
    src_route_p = extract_dir / "policies" / "skill-routing.md"
    if not agents_p.is_file() or not rule_p.is_file() or not route_p.is_file():
        return {"status": "FAILED_MISSING_POLICY_FILES", "passed": False, "packed_files": packed_files}
    if route_p.read_text(encoding="utf-8").replace("\r\n", "\n") != src_route_p.read_text(encoding="utf-8").replace("\r\n", "\n"):
        return {"status": "FAILED_ROUTING_POLICY_MISMATCH", "passed": False, "packed_files": packed_files}
    agents_txt = agents_p.read_text(encoding="utf-8")
    if (
        "<!-- personal-ai-skills-library:language-policy:start -->" not in agents_txt
        or "<!-- personal-ai-skills-library:skill-routing:start -->" not in agents_txt
        or ".agents/policies/skill-routing.md" not in agents_txt
        or agents_p.stat().st_size > 1600
    ):
        return {"status": "FAILED_POLICY_MARKERS", "passed": False, "packed_files": packed_files}
    return None


def _parse_and_validate_planner_compact(out_txt: str, planner_json_obj: dict[str, Any] | None = None) -> str | None:
    text = out_txt.strip()
    if not text or "\n" in text or "\r" in text:
        return "empty_or_multiline_compact"
    tokens = text.split()
    if len(tokens) < 2 or tokens[0] != "ROUTE":
        return "missing_ROUTE_header"
    fields: dict[str, str] = {}
    for tok in tokens[1:]:
        if "=" not in tok:
            return f"malformed_token:{tok}"
        k, _, v = tok.partition("=")
        if not k:
            return f"empty_key:{tok}"
        if k in fields:
            return f"duplicate_field:{k}"
        fields[k] = v
    if not {"activate", "blocked", "depth", "modes"}.issubset(fields):
        return "missing_required_fields"
    if fields["activate"] != "True" or fields["blocked"] != "False":
        return "invalid_activate_or_blocked"
    if fields["depth"] not in ("QUICK", "STANDARD", "DEEP"):
        return f"invalid_depth:{fields['depth']}"
    raw_modes = fields["modes"]
    if not raw_modes:
        return "empty_modes"
    mode_items = raw_modes.split(",")
    if any(not re.fullmatch(r"[A-J]", item) for item in mode_items):
        return f"invalid_mode_item:{raw_modes}"
    if len(set(mode_items)) != len(mode_items):
        return f"duplicate_mode_item:{raw_modes}"
    if "E" not in mode_items:
        return f"missing_mode_E:{raw_modes}"
    if planner_json_obj is not None:
        if (
            fields["activate"] != str(planner_json_obj["should_activate_builder"])
            or fields["blocked"] != str(planner_json_obj["restraint_blocked"])
            or fields["depth"] != str(planner_json_obj["depth"])
            or mode_items != list(planner_json_obj["modes"])
        ):
            return "json_compact_mismatch"
    return None


def _verify_standalone_helper_imports_and_cli(proj_domain: Path) -> dict[str, Any] | None:
    """Import modular helper groups & run representative CLIs purely from installed project (scrubbed PYTHONPATH)."""
    dsb_scripts = (proj_domain / ".agents" / "skills" / "domain-skill-builder" / "scripts").resolve()
    tbg_scripts = (proj_domain / ".agents" / "skills" / "token-budget-guard" / "scripts").resolve()
    helper_prefixes = ("_bki_", "_rp_", "_evidence_", "_dkc_")
    dsb_mods = sorted(
        p.stem for p in dsb_scripts.glob("*.py")
        if p.stem.startswith(helper_prefixes) or p.stem in ("_common", "_evidence", "inspect_workspace", "research_planner", "validate_generated_skills", "build_knowledge_index", "detect_knowledge_changes")
    )
    tbg_mods = sorted(
        p.stem for p in tbg_scripts.glob("*.py")
        if p.stem.startswith("_ctx_") or p.stem == "context_opt"
    )

    probe_code = (
        "import importlib, json, sys\n"
        "from pathlib import Path\n"
        "proj = Path(sys.argv[1]).resolve()\n"
        "dsb_dir = Path(sys.argv[2]).resolve()\n"
        "tbg_dir = Path(sys.argv[3]).resolve()\n"
        "dsb_mods = json.loads(sys.argv[4])\n"
        "tbg_mods = json.loads(sys.argv[5])\n"
        "sys.path.insert(0, str(dsb_dir))\n"
        "for m in dsb_mods:\n"
        "    mod = importlib.import_module(m)\n"
        "    fp = Path(mod.__file__).resolve()\n"
        "    if not fp.is_relative_to(dsb_dir):\n"
        "        print(f'Leak outside installed dsb: {m} -> {fp}', file=sys.stderr)\n"
        "        sys.exit(1)\n"
        "sys.path.insert(0, str(tbg_dir))\n"
        "for m in tbg_mods:\n"
        "    mod = importlib.import_module(m)\n"
        "    fp = Path(mod.__file__).resolve()\n"
        "    if not fp.is_relative_to(tbg_dir):\n"
        "        print(f'Leak outside installed tbg: {m} -> {fp}', file=sys.stderr)\n"
        "        sys.exit(1)\n"
        "print(f'IMPORTED_OK dsb={len(dsb_mods)} tbg={len(tbg_mods)}')\n"
    )
    imp_res = subprocess.run(
        [sys.executable, "-B", "-c", probe_code, str(proj_domain), str(dsb_scripts), str(tbg_scripts), json.dumps(dsb_mods), json.dumps(tbg_mods)],
        cwd=str(proj_domain),
        env=_scrubbed_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if imp_res.returncode != 0:
        return {"status": "FAILED_STANDALONE_HELPER_IMPORTS", "passed": False, "stderr": (imp_res.stdout + imp_res.stderr)[:500]}

    cli_calls = [
        ("inspect_json", [sys.executable, "-B", str(dsb_scripts / "inspect_workspace.py"), "--project-root", str(proj_domain), "--format", "json"], 0),
        ("planner_json", [sys.executable, "-B", str(dsb_scripts / "research_planner.py"), "select-depth", "--prompt", "Build FPGA Verilog UART FIFO skill", "--format", "json"], 0),
        ("planner_compact", [sys.executable, "-B", str(dsb_scripts / "research_planner.py"), "select-depth", "--prompt", "Build FPGA Verilog UART FIFO skill", "--format", "compact"], 0),
        ("validate_help", [sys.executable, "-B", str(dsb_scripts / "validate_generated_skills.py"), "--help"], 0),
        ("context_opt_json", [sys.executable, "-B", str(tbg_scripts / "context_opt.py"), "recommend", "--lines", "100", "--task", "symbols", "--format", "json"], 0),
    ]
    planner_json_obj: dict[str, Any] | None = None
    for tag, cmd, exp_rc in cli_calls:
        res = subprocess.run(
            cmd,
            cwd=str(proj_domain),
            env=_scrubbed_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        if res.returncode != exp_rc:
            return {"status": f"FAILED_STANDALONE_CLI:{Path(cmd[2]).name}", "passed": False, "stderr": (res.stdout + res.stderr)[:500]}
        out_txt = res.stdout.strip()
        if tag == "inspect_json":
            try:
                obj = json.loads(out_txt)
            except json.JSONDecodeError as exc:
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:inspect_workspace", "passed": False, "stderr": str(exc)}
            if not isinstance(obj, dict) or not {"schema_version", "primary_domain", "local_discovery"}.issubset(obj):
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:inspect_workspace", "passed": False, "stderr": out_txt[:400]}
        elif tag == "planner_json":
            try:
                obj = json.loads(out_txt)
            except json.JSONDecodeError as exc:
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:research_planner_json", "passed": False, "stderr": str(exc)}
            modes_val = obj.get("modes") if isinstance(obj, dict) else None
            if (
                not isinstance(obj, dict)
                or obj.get("should_activate_builder") is not True
                or obj.get("restraint_blocked") is not False
                or not isinstance(modes_val, list)
                or not modes_val
                or any(not isinstance(m, str) or not re.fullmatch(r"[A-J]", m) for m in modes_val)
                or len(set(modes_val)) != len(modes_val)
                or "E" not in modes_val
                or obj.get("depth") not in ("QUICK", "STANDARD", "DEEP")
            ):
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:research_planner_json", "passed": False, "stderr": out_txt[:400]}
            planner_json_obj = obj
        elif tag == "planner_compact":
            compact_err = _parse_and_validate_planner_compact(out_txt, planner_json_obj)
            if compact_err is not None:
                return {
                    "status": "FAILED_STANDALONE_CLI_SEMANTIC:research_planner_compact",
                    "passed": False,
                    "stderr": f"{compact_err}: {out_txt[:350]}",
                }
        elif tag == "context_opt_json":
            try:
                obj = json.loads(out_txt)
            except json.JSONDecodeError as exc:
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:context_opt", "passed": False, "stderr": str(exc)}
            if not isinstance(obj, dict) or obj.get("mode") not in ("COMPACT", "FULL") or not isinstance(obj.get("use_context_opt"), bool):
                return {"status": "FAILED_STANDALONE_CLI_SEMANTIC:context_opt", "passed": False, "stderr": out_txt[:400]}
    return None


def _run_package_zip_and_smoke(root: Path, *, run_smoke: bool) -> tuple[dict[str, Any], dict[str, Any] | None]:
    with tempfile.TemporaryDirectory(prefix="v511_pkg_smoke_") as td:
        td_path = Path(td)
        zip_path = td_path / "release_smoke.zip"
        extract_dir = td_path / "extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)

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
                err = {"status": f"CORRUPT_ZIP_ENTRY:{bad}", "passed": False, "packed_files": packed_files}
                return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)
            member_err = _validate_zip_members(zf, extract_dir)
            if member_err is not None:
                err = {"status": member_err, "passed": False, "packed_files": packed_files}
                return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)
            if any(
                PurePosixPath(info.filename.replace("\\", "/")).parts[:1] == (".github",)
                or info.filename.replace("\\", "/").lower().startswith(".github/")
                for info in zf.infolist()
            ):
                err = {"status": "FORBIDDEN_CI_IN_RELEASE_ZIP", "passed": False, "packed_files": packed_files}
                return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)
            zf.extractall(extract_dir)

        launcher = extract_dir / "use-skills.ps1"
        if not launcher.is_file() or not (extract_dir / "CHECKSUMS.sha256").is_file():
            err = {"status": "MISSING_LAUNCHER_OR_CHECKSUMS", "passed": False, "packed_files": packed_files}
            return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)

        meta_res = _run_py(extract_dir / "tools" / "update_release_metadata.py", "--check", "--scope", "standalone_release", cwd=extract_dir)
        if meta_res.returncode != 0:
            err = {"status": "FAILED_EXTRACTED_CHECKSUMS", "passed": False, "packed_files": packed_files, "stderr": (meta_res.stdout + meta_res.stderr)[:500]}
            return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)

        eval_res = _run_py(extract_dir / "tools" / "verify_eval_locks.py", "--check-locks", "--check-schemas", cwd=extract_dir)
        if eval_res.returncode != 0:
            err = {"status": "FAILED_EXTRACTED_EVAL_LOCKS", "passed": False, "packed_files": packed_files, "stderr": (eval_res.stdout + eval_res.stderr)[:500]}
            return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)

        python_integ_code = (
            "import sys, unittest\n"
            "import tests.test_release_integrity as tri\n"
            "import tests.test_ci_and_scopes as tci\n"
            "import tests.test_routing_and_android_evals as tre\n"
            "suite = unittest.TestSuite()\n"
            "loader = unittest.TestLoader()\n"
            "for name in loader.getTestCaseNames(tri.TestReleaseIntegrity):\n"
            "    if name == 'test_powershell_syntax_clean':\n"
            "        continue\n"
            "    suite.addTest(tri.TestReleaseIntegrity(name))\n"
            "suite.addTests(loader.loadTestsFromModule(tci))\n"
            "suite.addTests(loader.loadTestsFromModule(tre))\n"
            "res = unittest.TextTestRunner(verbosity=1).run(suite)\n"
            "if not res.wasSuccessful():\n"
            "    sys.exit(1)\n"
        )
        integ_res = subprocess.run(
            [sys.executable, "-B", "-c", python_integ_code],
            cwd=str(extract_dir),
            env=_scrubbed_env({"REQUIRE_INTERNAL_CHECKSUMS": "1", "RELEASE_INTEGRITY_SCOPE": "standalone_release"}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            check=False,
        )
        if integ_res.returncode != 0:
            err = {"status": "FAILED_EXTRACTED_INTEGRITY", "passed": False, "packed_files": packed_files, "stderr": (integ_res.stdout + integ_res.stderr)[:500]}
            return err, ({"status": "SKIPPED_ZIP_FAILED", "passed": False, "packed_files": packed_files} if run_smoke else None)

        zip_rep = {"status": "PASS", "passed": True, "packed_files": packed_files}
        if not run_smoke:
            return zip_rep, None

        ps_exe = resolve_powershell_exe()
        if not ps_exe:
            return zip_rep, {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}

        ps_syntax_res = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "tests.test_release_integrity.TestReleaseIntegrity.test_powershell_syntax_clean"],
            cwd=str(extract_dir),
            env=_scrubbed_env({"REQUIRE_INTERNAL_CHECKSUMS": "1", "RELEASE_INTEGRITY_SCOPE": "standalone_release"}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        if ps_syntax_res.returncode != 0:
            return zip_rep, {"status": "FAILED_POWERSHELL_SYNTAX", "passed": False, "packed_files": packed_files, "stderr": (ps_syntax_res.stdout + ps_syntax_res.stderr)[:500]}

        list_res = _run_ps(ps_exe, ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher), "-List"], cwd=extract_dir)
        if list_res is None:
            return zip_rep, {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
        if (
            list_res.returncode != 0
            or "domain-skill-builder" not in list_res.stdout
            or "token-budget-guard" not in list_res.stdout
            or "android-adb-device-ops" in list_res.stdout
        ):
            return zip_rep, {"status": "FAILED_LIST", "passed": False, "packed_files": packed_files, "returncode": list_res.returncode, "stderr": list_res.stderr[:500]}

        for preset_name, exp_skills in (
            ("domain-builder", {"domain-skill-builder", "token-budget-guard"}),
            ("software-engineering", {"software-engineering-workflow", "token-budget-guard"}),
        ):
            proj_dir = td_path / f"sample_{preset_name}"
            proj_dir.mkdir(parents=True, exist_ok=True)
            inst_res = _run_ps(
                ps_exe,
                ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher), "-Preset", preset_name, "-Target", str(proj_dir), "-SkipGitExclude"],
                cwd=extract_dir,
            )
            if inst_res is None:
                return zip_rep, {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
            if inst_res.returncode != 0:
                return zip_rep, {"status": f"FAILED_INSTALL:{preset_name}", "passed": False, "packed_files": packed_files, "returncode": inst_res.returncode, "stderr": inst_res.stderr[:500]}

            ver_res = _run_ps(ps_exe, ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher), "-Verify", "-Target", str(proj_dir)], cwd=extract_dir)
            if ver_res is None:
                return zip_rep, {"status": "BLOCKED_NO_POWERSHELL", "passed": False, "packed_files": packed_files}
            if ver_res.returncode != 0 or "[UP-TO-DATE]" not in ver_res.stdout:
                return zip_rep, {"status": f"FAILED_VERIFY:{preset_name}", "passed": False, "packed_files": packed_files, "returncode": ver_res.returncode}

            smoke_err = _verify_smoke_installed_project(extract_dir, proj_dir, packed_files, expected_skills=exp_skills)
            if smoke_err is not None:
                return zip_rep, smoke_err

            audit_res = subprocess.run(
                [sys.executable, "-B", "-c", "import sys; from pathlib import Path; sys.path.insert(0, str(Path(sys.argv[1])/'tests')); import test_release_integrity as tri; iss = tri.audit_installed_project(Path(sys.argv[2])); \nif iss:\n print(iss, file=sys.stderr); sys.exit(1)", str(extract_dir), str(proj_dir)],
                cwd=str(extract_dir),
                env=_scrubbed_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                check=False,
            )
            if audit_res.returncode != 0:
                return zip_rep, {"status": f"FAILED_AUDIT_INSTALLED:{preset_name}", "passed": False, "packed_files": packed_files, "stderr": (audit_res.stdout + audit_res.stderr)[:500]}

        helper_err = _verify_standalone_helper_imports_and_cli(td_path / "sample_domain-builder")
        if helper_err is not None:
            helper_err["packed_files"] = packed_files
            return zip_rep, helper_err

        return zip_rep, {"status": "PASS", "passed": True, "packed_files": packed_files, "presets_verified": ["domain-builder", "software-engineering"]}


def _package_smoke_test(root: Path) -> dict[str, Any]:
    zip_rep, smoke_rep = _run_package_zip_and_smoke(root, run_smoke=True)
    assert smoke_rep is not None
    out = dict(smoke_rep)
    out["zip_integrity"] = zip_rep
    return out


def verify_release(root: Path, *, package_smoke: bool = False, zip_only: bool = False) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    _assert_no_reparse_ancestors(None, root_abs)
    checks: list[dict[str, Any]] = []
    specs = [
        ("office_common", root_abs / "tools" / "sync_office_common.py", ["--check", "--common-dir", str(root_abs / "tools" / "office_common"), "--skills-root", str(root_abs / "skills")]),
        ("release_metadata", root_abs / "tools" / "update_release_metadata.py", ["--check", "--root", str(root_abs)]),
        ("skill_budget", root_abs / "tools" / "audit_skill_budget.py", ["--check", "--root", str(root_abs)]),
        ("eval_lock_integrity", root_abs / "tools" / "verify_eval_locks.py", ["--check-locks", "--root", str(root_abs)]),
        ("eval_schema_validation", root_abs / "tools" / "verify_eval_locks.py", ["--check-schemas", "--root", str(root_abs)]),
    ]
    preflight_passed = True
    for name, script, args in specs:
        res = _run_py(script, *args, cwd=root_abs)
        passed = res.returncode == 0
        preflight_passed = preflight_passed and passed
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
    all_passed = preflight_passed
    if package_smoke or zip_only:
        if preflight_passed:
            if package_smoke:
                smoke_res = _package_smoke_test(root_abs)
                zip_rep = smoke_res.get("zip_integrity")
                if isinstance(zip_rep, dict):
                    checks.append({"name": "package_zip_integrity", "passed": bool(zip_rep["passed"]), "status": zip_rep["status"], "returncode": 0 if zip_rep["passed"] else 1, "output": f"files={zip_rep.get('packed_files', 0)}"})
                checks.append({"name": "standalone_install_smoke", "passed": bool(smoke_res["passed"]), "status": smoke_res["status"], "returncode": 0 if smoke_res["passed"] else 1, "output": f"files={smoke_res.get('packed_files', 0)}"})
                if str(smoke_res.get("status", "")).startswith("BLOCKED"):
                    blocked = True
                all_passed = all_passed and bool(smoke_res.get("passed"))
            else:
                zip_rep, _ = _run_package_zip_and_smoke(root_abs, run_smoke=False)
                checks.append({"name": "package_zip_integrity", "passed": bool(zip_rep["passed"]), "status": zip_rep["status"], "returncode": 0 if zip_rep["passed"] else 1, "output": f"files={zip_rep.get('packed_files', 0)}"})
                all_passed = all_passed and bool(zip_rep.get("passed"))
                smoke_res = {"status": "SKIPPED_ZIP_ONLY", "passed": False, "zip_integrity": zip_rep}
        else:
            smoke_res = {"status": "SKIPPED_PREFLIGHT_FAILED", "passed": False}

    overall_status = "PASS" if all_passed else ("BLOCKED" if blocked and all(c["passed"] for c in checks if c["name"] != "standalone_install_smoke") else "FAIL")
    return {
        "schema_version": "2.0.0",
        "root": str(root_abs),
        "status": overall_status,
        "checks": checks,
        "package_smoke": smoke_res,
        "passed": all_passed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify release parity, checksums, eval locks, budgets, ZIP integrity, and standalone smoke.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root.")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--zip-only", action="store_true", help="Run pure-Python package_zip_integrity without PowerShell smoke.")
    mode_group.add_argument("--package-smoke", action="store_true", help="Build temp clean ZIP, extract, verify checksums/evals/integrity, and test domain-builder & software-engineering installs.")
    parser.add_argument("--json", action="store_true", help="Emit JSON report.")
    args = parser.parse_args(argv)

    report = verify_release(_lexical_abs(args.root), package_smoke=args.package_smoke, zip_only=args.zip_only)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for row in report["checks"]:
            print(f"[{row['status']}] {row['name']}: {row['output']}")
        print(f"RELEASE_VERIFY status={report['status']} passed={report['passed']}")
    if report["passed"]:
        return 0
    return 2 if report["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
