"""Round 2 Codex review regression tests (F-01, F-02, F-03, F-04, F-08, F-09, F-10, F-11, F-12)."""
from __future__ import annotations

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
SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
LAUNCHER = ROOT / "use-skills.ps1"
ENGINE = ROOT / "tools" / "use-skills.ps1"
MENU = ROOT / "tools" / "use-skills-menu.ps1"
MANIFEST = ROOT / "manifests" / "skills-manifest.json"
SKILLS = ROOT / "skills"
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic_repo"

sys.path.insert(0, str(SCRIPTS))
import context_opt as opt  # noqa: E402


def run_ps(cmd_args: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    if sys.platform == "win32":
        ps_exe = "powershell.exe"
    else:
        ps_exe = shutil.which("pwsh")
        if not ps_exe:
            raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable on non-Windows host")
    return subprocess.run(
        [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


class TestContextOptRound2Fixes(unittest.TestCase):
    def test_f01_refuses_foreign_corrupt_and_legacy_ledgers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            src = repo / "app.py"
            src.write_bytes(b"print('hello')\n")

            foreign_py = root / "foreign.py"
            foreign_py.write_bytes(b"x = 42\n")
            foreign_json = root / "handoff.json"
            foreign_json_bytes = (FIXTURE / "handoff_fixture.json").read_bytes()
            foreign_json.write_bytes(foreign_json_bytes)
            corrupt = root / "corrupt.json"
            corrupt.write_bytes(b"{not valid json")
            legacy = root / "legacy.json"
            legacy_bytes = json.dumps({"files": {"a": {"snapshot_lines": ["SECRET_DO_NOT_TOUCH"]}}}).encode("utf-8")
            legacy.write_bytes(legacy_bytes)

            for path, expected in (
                (foreign_py, b"x = 42\n"),
                (foreign_json, foreign_json_bytes),
                (corrupt, b"{not valid json"),
                (legacy, legacy_bytes),
            ):
                with self.subTest(cmd="repo-delta", ledger=path.name):
                    with self.assertRaises(ValueError):
                        opt.repo_delta(repo, ledger_path=path)
                    self.assertEqual(path.read_bytes(), expected)

            for path, expected in (
                (foreign_py, b"x = 42\n"),
                (foreign_json, foreign_json_bytes),
                (corrupt, b"{not valid json"),
            ):
                with self.subTest(cmd="read-guard", ledger=path.name):
                    with self.assertRaises(ValueError):
                        opt.read_guard(src, ledger_path=path)
                    self.assertEqual(path.read_bytes(), expected)

            # repo_delta resets stale baseline when repo_root is missing
            stale = root / "stale_no_root.json"
            stale.write_text(json.dumps({"repo_files": {"ghost.py": {"sha256": "0" * 64, "bytes": 1}}}), encoding="utf-8")
            res = opt.repo_delta(repo, ledger_path=stale)
            self.assertEqual(res["added"], ["app.py"])
            self.assertEqual(res["removed"], [])

    def test_f02_redacts_truncated_pem_unclosed_and_multiline_quotes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cases = [
                ("truncated_pem", "ok=1\n-----BEGIN PRIVATE KEY-----\nCANARY_PEM_TRUNCATED\n"),
                ("unclosed_quote", "ok=1\npassword='CANARY_UNCLOSED_VALUE\nsafe=2\n"),
                ("multiline_quote", "ok=1\npassword='FIRST_LINE\nCANARY_MULTILINE_VALUE'\nsafe=2\n"),
            ]
            for name, body in cases:
                with self.subTest(case=name):
                    src = root / f"{name}.log"
                    raw_out = root / f"{name}_raw.log"
                    src.write_text(body, encoding="utf-8")

                    log_res = opt.compress_log(body, raw_out=raw_out)
                    self.assertNotIn("CANARY_", log_res["content"])
                    self.assertNotIn("CANARY_", raw_out.read_text(encoding="utf-8"))
                    self.assertEqual(len(raw_out.read_text(encoding="utf-8").splitlines()), len(body.splitlines()))

                    rg_res = opt.read_guard(src, redact=True)
                    self.assertNotIn("CANARY_", rg_res["content"])
                    if name == "multiline_quote":
                        self.assertIn("safe=2", rg_res["content"])
                    elif name == "unclosed_quote":
                        # Spec change (RC3 Final Security Patch R3-03):
                        # Default STRICT mode masks ambiguous continuation lines after an unclosed quote.
                        ledger = root / f"{name}_ledger.json"
                        rg_strict = opt.read_guard(src, ledger_path=ledger, redact=True)
                        self.assertNotIn("CANARY_", rg_strict["content"])
                        self.assertNotIn("safe=2", rg_strict["content"])
                        self.assertIn("[REDACTED_AMBIGUOUS_CONTENT]", rg_strict["content"])
                        self.assertIn("ok=1", rg_strict["content"])
                        self.assertEqual(len(rg_strict["content"].splitlines()), len(body.splitlines()))
                        self.assertNotIn("CANARY_", ledger.read_text(encoding="utf-8"))
                        self.assertNotIn("safe=2", ledger.read_text(encoding="utf-8"))

                        # Opt-in DIAGNOSTIC mode preserves subsequent top-level key=value assignment.
                        log_diag = opt.compress_log(body, redaction_mode="diagnostic")
                        self.assertEqual(log_diag["redaction_mode"], "diagnostic")
                        self.assertNotIn("CANARY_", log_diag["content"])
                        self.assertIn("safe=2", log_diag["content"])
                        rg_diag = opt.read_guard(src, redact=True, redaction_mode="diagnostic")
                        self.assertNotIn("CANARY_", rg_diag["content"])
                        self.assertIn("safe=2", rg_diag["content"])

    def test_f03_preserves_espidf_bracket_and_vietnamese_diagnostics(self) -> None:
        patterns = [
            "E (123) uart: buffer overflow {}",
            "W (456) i2c: retry {}",
            "[ERR] lost frame {}",
            "[WRN] voltage drop {}",
            "Lỗi biên dịch số {}",
        ]
        for pat in patterns:
            with self.subTest(pattern=pat):
                lines = [pat.format(i) for i in range(40)]
                res = opt.compress_log("\n".join(lines), head_lines=0, tail_lines=0)
                self.assertEqual(res["dropped_lines"], 0, pat)
                self.assertIn(pat.format(17), res["content"])

    def test_f11_repo_delta_missing_root_walk_error_and_agents_tx_exclude(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "rd.json"
            with self.assertRaises(ValueError):
                opt.repo_delta(root / "does-not-exist", ledger_path=ledger)
            self.assertFalse(ledger.exists())

            repo = root / "proj"
            (repo / ".agents-tx" / "backups").mkdir(parents=True)
            (repo / ".agents-tx" / "backups" / "snap.txt").write_text("backup", encoding="utf-8")
            (repo / "src.py").write_text("a = 1\n", encoding="utf-8")
            res = opt.repo_delta(repo, ledger_path=ledger)
            self.assertEqual(res["added"], ["src.py"])
            self.assertIn(".agents-tx", res["skipped_dirs"])
            before = ledger.read_bytes()

            def failing_walk(_top, topdown=True, followlinks=False, onerror=None):
                if onerror is not None:
                    onerror(PermissionError("denied subdir"))
                return iter([])

            with patch.object(opt.os, "walk", side_effect=failing_walk):
                with self.assertRaises(OSError):
                    opt.repo_delta(repo, ledger_path=ledger)
            self.assertEqual(ledger.read_bytes(), before)

    def test_f12_recommend_mode_avoids_negative_byte_savings(self) -> None:
        self.assertEqual(opt.recommend_mode(task_kind="log", lines=51, bytes_size=102)["mode"], "DIRECT")
        self.assertEqual(opt.recommend_mode(task_kind="symbols", lines=50, bytes_size=201)["mode"], "DIRECT")
        self.assertEqual(
            opt.recommend_mode(task_kind="read", lines=51, bytes_size=102, repeat_count=2, has_ledger=True)["mode"],
            "DIRECT",
        )
        self.assertEqual(opt.recommend_mode(task_kind="repo", repo_files=60, repeat_count=1)["mode"], "DIRECT")
        self.assertEqual(opt.recommend_mode(task_kind="repo", repo_files=60, repeat_count=2)["mode"], "COMPACT")
        self.assertEqual(
            opt.recommend_mode(task_kind="repo", repo_files=60, repeat_count=2, has_ledger=True)["mode"],
            "INCREMENTAL",
        )


class TestInstallerAndMenuRound2Fixes(unittest.TestCase):
    def test_f04_launcher_blocks_menu_with_cli_flags(self) -> None:
        p_glob = run_ps(["-File", str(LAUNCHER), "-Menu", "-Global"])
        self.assertNotEqual(p_glob.returncode, 0)
        self.assertIn("-Global", p_glob.stdout + p_glob.stderr)

        p_prev = run_ps(["-File", str(LAUNCHER), "-Menu", "-Preview"])
        self.assertNotEqual(p_prev.returncode, 0)
        self.assertIn("-Preview", p_prev.stdout + p_prev.stderr)

    def test_f04_menu_aborts_after_failed_preview_and_rejects_relative_target(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            marker = root / "write_called.txt"
            fake_engine = root / "fake_engine.ps1"
            fake_engine.write_text(
                "param([switch]$Preview,[switch]$Backup,[string]$Target,[string]$Preset,[string[]]$Skill,[string]$Agent,[string]$ManifestPath,[string]$SkillsRoot)\n"
                "if ($Preview) { throw 'MOCK preview failure' }\n"
                f"Set-Content -LiteralPath '{marker}' -Value 'MUTATED'\n",
                encoding="utf-8",
            )
            # Option 6 (install preset) -> absolute target -> agent 1 -> preset 1 -> no sup -> no opt -> no legacy -> confirm 'y' if prompted -> 0 exit
            # Option 10 -> 1 (backup) -> absolute target -> confirm 'y' if prompted -> 0 exit
            # Option 5 -> relative target (rejected) -> 0 exit
            script = (
                f"& '{MENU}' -EnginePath '{fake_engine}' -ManifestPath '{MANIFEST}' -SkillsRoot '{SKILLS}' "
                f"-ScriptedInputs @('6','{root / 'proj'}','1','1','n','n','n','y','10','{root / 'proj'}','1','y','5','relative-project','0')"
            )
            proc = run_ps(["-Command", script])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(marker.exists(), "Menu called write action even though preview failed!")
            self.assertIn("MOCK preview failure", proc.stdout)
            self.assertIn("tuyệt đối", proc.stdout)

    def test_f08_installer_rejects_unpinned_or_missing_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for label, val in (("pending", "PENDING_M3"), ("missing", None)):
                with self.subTest(checksum=label):
                    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
                    if val is None:
                        data["skills"][0]["checksum"] = None
                    else:
                        data["skills"][0]["checksum"] = val
                    bad_m = root / f"bad_{label}.json"
                    bad_m.write_text(json.dumps(data), encoding="utf-8")
                    proc = run_ps(["-File", str(ENGINE), "-ManifestPath", str(bad_m), "-SkillsRoot", str(SKILLS), "-List"])
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("checksum", (proc.stdout + proc.stderr).lower())

    def test_f09_f13_verify_checks_preset_safety_dep_and_ledger_impl_version(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj_preset = root / "proj_preset"
            proj_office = root / "proj_office"
            proj_skill = root / "proj_skill"

            p_inst = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                             "-Preset", "software-engineering", "-Target", str(proj_preset), "-SkipGitExclude"])
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)
            ledger = json.loads((proj_preset / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertIn("token-budget-guard", ledger["required_safety_deps"])
            tbg_row = next(r for r in ledger["managed_skills"] if r["skill_name"] == "token-budget-guard")
            self.assertEqual(tbg_row["implementation_version"], "5.0.0-rc3")
            # Version differentiation (Promotion Phase 5): Hardened manifest reports V5.0-RC3-Hardened
            # to distinguish from original V5.0-RC3; historical benchmark evidence stays unchanged.
            self.assertEqual(tbg_row["release_version"], "V5.0-RC3-Hardened")

            # Force-remove safety dep -> -Verify must fail
            p_rem = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                            "-Remove", "token-budget-guard", "-Force", "-Target", str(proj_preset), "-SkipGitExclude"])
            self.assertEqual(p_rem.returncode, 0, p_rem.stdout + p_rem.stderr)
            p_ver_fail = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                                 "-Verify", "-Target", str(proj_preset)])
            self.assertNotEqual(p_ver_fail.returncode, 0)
            self.assertIn("token-budget-guard", p_ver_fail.stdout + p_ver_fail.stderr)

            # Office legacy preset and explicit single-skill install remain valid without token-budget-guard
            for preset_args, tgt in (
                (["-Preset", "office"], proj_office),
                (["-Skill", "first-principles-tutor"], proj_skill),
            ):
                p1 = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                             *preset_args, "-Target", str(tgt), "-SkipGitExclude"])
                self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
                p2 = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                             "-Verify", "-Target", str(tgt)])
                self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)

    def test_f10_recover_interrupted_swapping_transaction(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_swap"
            tx_id = "20261222T120000000Z-" + "a" * 32
            tx_dir = proj / ".agents-tx" / tx_id
            stage_skill = tx_dir / "stage" / "first-principles-tutor"
            live_skill = proj / ".agents" / "skills" / "first-principles-tutor"
            (tx_dir / "backup").mkdir(parents=True)
            stage_skill.mkdir(parents=True)
            live_skill.mkdir(parents=True)
            (stage_skill / "SKILL.md").write_text("pending", encoding="utf-8")
            (live_skill / "SKILL.md").write_text("existing", encoding="utf-8")
            # Simulate a transaction that aborted mid-swapping before moving stage -> live
            journal = {
                "tx_id": tx_id,
                "project_path": str(proj.resolve()),
                "phase": "swapping",
                "had_agents": False,
                "had_skills": False,
                "changes": [{"name": "first-principles-tutor", "before": None, "after": "b" * 64}],
            }
            (tx_dir / "journal.json").write_text(json.dumps(journal), encoding="utf-8")

            p_rec = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                            "-Recover", "-Target", str(proj)])
            self.assertEqual(p_rec.returncode, 0, p_rec.stdout + p_rec.stderr)
            updated = json.loads((tx_dir / "journal.json").read_text(encoding="utf-8"))
            self.assertEqual(updated["phase"], "rolled_back")
            # Pre-existing live file untouched, stage moved aside to aborted-stage
            self.assertEqual((live_skill / "SKILL.md").read_text(encoding="utf-8"), "existing")
            self.assertTrue((tx_dir / "aborted-stage" / "first-principles-tutor" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
