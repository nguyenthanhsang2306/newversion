"""Regression tests for V5.1.1-Hardened maintenance tools and hardening fixes."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"

for p in (TOOLS_DIR, TBG_SCRIPTS, DSB_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import _common as DSB_COMMON  # noqa: E402
import _evidence as EV  # noqa: E402
import audit_skill_budget as ASB  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import context_opt as opt  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import sync_office_common as SOC  # noqa: E402
import update_release_metadata as URM  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import verify_release as VR  # noqa: E402


def _load_unregistered_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestMaintenanceTools(unittest.TestCase):
    def test_audit_skill_budget_passes_repo_and_detects_over_budget(self) -> None:
        rep = ASB.audit_budgets(ROOT)
        self.assertTrue(rep["passed"], rep["violations"])
        self.assertEqual(rep["skills_checked"], 34)
        self.assertEqual(rep["max_module_bytes"], 30000)
        self.assertGreater(rep["modules_checked"], 20)
        self.assertEqual(rep["split_tests_checked"], 26)
        vgs_mod = next(r for r in rep["modules"] if r["path"] == "skills/domain-skill-builder/scripts/validate_generated_skills.py")
        self.assertEqual(vgs_mod["status"], "EXEMPT_LEGACY_SINGLE")
        cmn_mod = next(r for r in rep["modules"] if r["path"] == "skills/domain-skill-builder/scripts/_common.py")
        self.assertEqual(cmn_mod["status"], "EXEMPT_LEGACY_SINGLE")
        pptx_row = next(r for r in rep["skills"] if r["skill"] == "pptx")
        self.assertLessEqual(pptx_row["est_body_tokens"], 1300.0)

        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td)
            sk_dir = fake_root / "skills" / "oversized-skill"
            sk_dir.mkdir(parents=True, exist_ok=True)
            (sk_dir / "SKILL.md").write_text(
                "---\nname: oversized-skill\ndescription: Use when testing oversized prompt body detection logic in unit tests.\n---\n\n"
                + ("x" * 6000),
                encoding="utf-8",
            )
            bad_rep = ASB.audit_budgets(fake_root)
            self.assertFalse(bad_rep["passed"])
            self.assertEqual(bad_rep["skills"][0]["status"], "FAIL_BUDGET")

            res = subprocess.run(
                [sys.executable, "-B", str(TOOLS_DIR / "audit_skill_budget.py"), "--root", str(fake_root), "--check", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res.returncode, 1)
            payload = json.loads(res.stdout)
            self.assertFalse(payload["passed"])

    def test_sync_office_common_check_and_unexpected_file_protection(self) -> None:
        res = subprocess.run(
            [sys.executable, "-B", str(TOOLS_DIR / "sync_office_common.py"), "--check"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            common = tr / "tools" / "office_common"
            common.mkdir(parents=True, exist_ok=True)
            (common / "a.py").write_text("print('ok')\n", encoding="utf-8")
            for sk in ("docx", "pptx", "xlsx"):
                od = tr / "skills" / sk / "scripts" / "office"
                od.mkdir(parents=True, exist_ok=True)
                (od / "a.py").write_text("print('ok')\n", encoding="utf-8")
            (tr / "skills" / "docx" / "scripts" / "office" / "extra.py").write_text("keep", encoding="utf-8")

            rc, msgs = SOC.sync_office(apply=False, common_dir=common, skills_root=tr / "skills")
            self.assertEqual(rc, 1)
            self.assertTrue(any(m.startswith("REFUSE [docx] unexpected unmanaged file") and "extra.py" in m for m in msgs), msgs)
            rc_apply, apply_msgs = SOC.sync_office(apply=True, common_dir=common, skills_root=tr / "skills")
            self.assertEqual(rc_apply, 1)
            self.assertTrue(any("ABORTED" in m for m in apply_msgs), apply_msgs)
            self.assertTrue((tr / "skills" / "docx" / "scripts" / "office" / "extra.py").is_file())

    def test_r1_01_sync_office_rejects_reparse_root_and_ancestor_before_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            common = tr / "tools" / "office_common"
            common.mkdir(parents=True, exist_ok=True)
            (common / "a.py").write_text("x = 1\n", encoding="utf-8")
            for sk in ("docx", "pptx", "xlsx"):
                od = tr / "skills" / sk / "scripts" / "office"
                od.mkdir(parents=True, exist_ok=True)
                (od / "a.py").write_text("x = 1\n", encoding="utf-8")

            bad_ancestor = tr / "skills" / "docx" / "scripts"
            with patch.object(SOC, "_is_reparse_point", side_effect=lambda p: p == common):
                with self.assertRaises(RuntimeError):
                    SOC.sync_office(apply=False, common_dir=common, skills_root=tr / "skills")

            with patch.object(SOC, "_is_reparse_point", side_effect=lambda p: p == bad_ancestor):
                for apply_flag, dry_flag in ((False, False), (True, True), (True, False)):
                    with self.assertRaises(RuntimeError):
                        SOC.sync_office(
                            apply=apply_flag,
                            dry_run=dry_flag,
                            common_dir=common,
                            skills_root=tr / "skills",
                        )

    def test_r1_02_update_release_metadata_refuses_structural_missing_skill_on_apply(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / "manifests").mkdir(parents=True)
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text("# alpha\n", encoding="utf-8")
            manifest_p = tr / "manifests" / "skills-manifest.json"
            audit_p = tr / "manifests" / "third_party_audit.json"
            manifest_data = {
                "skills": [
                    {"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}},
                    {"skill_name": "missing-skill", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}},
                ],
                "presets": [],
            }
            manifest_p.write_text(json.dumps(manifest_data), encoding="utf-8")
            audit_p.write_text(json.dumps({"skills": []}), encoding="utf-8")

            rc_apply, msgs_apply = URM.run(apply=True, root=tr)
            self.assertEqual(rc_apply, 1)
            self.assertTrue(any("Missing skill directory: skills/missing-skill" in m for m in msgs_apply), msgs_apply)
            self.assertFalse((tr / "CHECKSUMS.sha256").exists())

            # Also verify missing verification_evidence object is rejected cleanly under --apply.
            manifest_data["skills"] = [{"skill_name": "alpha", "checksum": "0" * 64}]
            manifest_p.write_text(json.dumps(manifest_data), encoding="utf-8")
            rc_ev, msgs_ev = URM.run(apply=True, root=tr)
            self.assertEqual(rc_ev, 1)
            self.assertTrue(any("Missing verification_evidence" in m for m in msgs_ev), msgs_ev)

    def test_r1_04_r2_07_facade_isolation_and_unregistered_exec_module(self) -> None:
        # 1. ContextVar facade isolation across unregistered alias imports & canonical modules.
        opt_alias = _load_unregistered_module("ctx_unreg_alias", TBG_SCRIPTS / "context_opt.py")
        bki_alias = _load_unregistered_module("bki_unreg_alias", DSB_SCRIPTS / "build_knowledge_index.py")
        dkc_alias_a = _load_unregistered_module("dkc_unreg_a", DSB_SCRIPTS / "detect_knowledge_changes.py")
        dkc_alias_b = _load_unregistered_module("dkc_unreg_b", DSB_SCRIPTS / "detect_knowledge_changes.py")
        ev_alias = _load_unregistered_module("ev_unreg_alias", DSB_SCRIPTS / "_evidence.py")

        counts = {"opt_canon": 0, "opt_alias": 0, "bki_canon": 0, "ev_canon": 0, "dkc_a": 0}

        def fake_opt_canon(text: str, *, redaction_mode: str = "strict"):
            counts["opt_canon"] += 1
            return text, 0

        def fake_opt_alias(text: str, *, redaction_mode: str = "strict"):
            counts["opt_alias"] += 1
            return text, 0

        with patch.object(opt, "redact_secrets", side_effect=fake_opt_canon), patch.object(
            opt_alias, "redact_secrets", side_effect=fake_opt_alias
        ):
            opt.compress_log("line 1\nERROR: boom\n")
            self.assertGreaterEqual(counts["opt_canon"], 1)
            self.assertEqual(counts["opt_alias"], 0)
            opt_alias.compress_log("line 1\nERROR: boom\n")
            self.assertGreaterEqual(counts["opt_alias"], 1)

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            kb = proj / ".domain-kb"
            kb.mkdir()
            (kb / "index.json").write_text(
                json.dumps({"schema_version": "2.2.0", "index_generation_id": "g1", "local_foundation_present": False, "chunks": []}),
                encoding="utf-8",
            )

            def fake_intent(q: str) -> str:
                counts["bki_canon"] += 1
                return "CONCEPT_QUERY"

            with patch.object(BKI, "detect_query_intent", side_effect=fake_intent):
                BKI.search_index(proj, "sample query", force_fallback=True)
                self.assertEqual(counts["bki_canon"], 1)
                # Unregistered alias must not fire canonical BKI's monkeypatch!
                bki_alias.search_index(proj, "sample query", force_fallback=True)
                self.assertEqual(counts["bki_canon"], 1)

            (kb / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.2.0", "sources": []}),
                encoding="utf-8",
            )
            orig_validate_reg = EV.validate_source_registry_data

            def wrapped_validate_reg(*args, **kwargs):
                counts["ev_canon"] += 1
                return orig_validate_reg(*args, **kwargs)

            with patch.object(EV, "validate_source_registry_data", side_effect=wrapped_validate_reg):
                reg_res, _, errs = EV.load_registry_and_claims(kb, project_root=proj)
                self.assertEqual(errs, [])
                self.assertIsNotNone(reg_res)
                self.assertEqual(counts["ev_canon"], 1)
                ev_alias.load_registry_and_claims(kb, project_root=proj)
                self.assertEqual(counts["ev_canon"], 1)

        orig_ci = DKC._is_case_insensitive_fs()

        def flipped_ci() -> bool:
            counts["dkc_a"] += 1
            return not orig_ci

        with patch.object(dkc_alias_a, "_is_case_insensitive_fs", side_effect=flipped_ci):
            res_a = dkc_alias_a._fs_key("MixedCase/File.MD")
            res_b = dkc_alias_b._fs_key("MixedCase/File.MD")
            res_c = DKC._fs_key("MixedCase/File.MD")
        self.assertEqual(counts["dkc_a"], 1)
        expected_flipped = "MixedCase/File.MD" if orig_ci else "mixedcase/file.md"
        expected_orig = "mixedcase/file.md" if orig_ci else "MixedCase/File.MD"
        self.assertEqual(res_a, expected_flipped)
        self.assertEqual(res_b, expected_orig)
        self.assertEqual(res_c, expected_orig)

    def test_r2_04_clean_tree_exclusions_and_skip_smoke_on_preflight_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            # Fixture paths matching ALLOWED_FIXTURE_DIRS remain allowed.
            fix_venv = tr / "tests" / "fixtures" / "synthetic_repo" / ".venv"
            fix_nm = tr / "tests" / "fixtures" / "synthetic_repo" / "node_modules"
            fix_venv.mkdir(parents=True)
            fix_nm.mkdir(parents=True)
            (fix_venv / "mod.py").write_text("x = 1\n", encoding="utf-8")
            (fix_nm / "pkg.js").write_text("var x = 1;\n", encoding="utf-8")
            (tr / "clean.txt").write_text("ok\n", encoding="utf-8")
            rels = {p.relative_to(tr).as_posix() for p in URM._iter_clean_files(tr, root_for_git=tr)}
            self.assertIn("tests/fixtures/synthetic_repo/.venv/mod.py", rels)
            self.assertIn("tests/fixtures/synthetic_repo/node_modules/pkg.js", rels)

            for bad_rel in (
                ".env",
                ".env.local",
                "certs/dev.pem",
                "keys/app.key",
                ".domain-kb/index.json",
                "sub/.venv/bin.py",
                ".agents/installed-skills.json",
                ".agents-tx/tx.json",
            ):
                bad_p = tr / bad_rel
                bad_p.parent.mkdir(parents=True, exist_ok=True)
                bad_p.write_text("secret\n", encoding="utf-8")
                with self.assertRaises(RuntimeError, msg=f"Failed to reject {bad_rel}"):
                    URM._iter_clean_files(tr, root_for_git=tr)
                if bad_p.parent == tr:
                    bad_p.unlink()
                else:
                    shutil.rmtree(tr / bad_rel.split("/", 1)[0])

        fail_cp = subprocess.CompletedProcess(args=["sync"], returncode=1, stdout="", stderr="simulated drift")
        with patch.object(VR, "_run_py", return_value=fail_cp), patch.object(VR, "_package_smoke_test") as smoke_mock:
            rep = VR.verify_release(ROOT, package_smoke=True)
        smoke_mock.assert_not_called()
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["status"], "FAIL")
        self.assertEqual(rep["package_smoke"]["status"], "SKIPPED_PREFLIGHT_FAILED")

    def test_r2_08_metadata_rollback_missing_3p_and_post_write_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / "manifests").mkdir(parents=True)
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Test skill alpha for metadata updater tests.\n---\nBody\n", encoding="utf-8")
            manifest_p = tr / "manifests" / "skills-manifest.json"
            audit_p = tr / "manifests" / "third_party_audit.json"

            # 1. Missing third-party directory fails preflight cleanly.
            manifest_p.write_text(
                json.dumps({"skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}], "presets": []}),
                encoding="utf-8",
            )
            audit_p.write_text(json.dumps({"skills": [{"skill_name": "ghost-3p", "release_tree_sha256": "0" * 64, "release_file_count": 1}]}), encoding="utf-8")
            rc_3p, msgs_3p = URM.run(apply=True, root=tr)
            self.assertEqual(rc_3p, 1)
            self.assertTrue(any("ghost-3p" in m for m in msgs_3p), msgs_3p)

            # 2. Failure on 2nd write rolls back 1st written file atomically.
            orig_audit = json.dumps({"skills": [{"skill_name": "alpha", "release_tree_sha256": "0" * 64, "release_file_count": 0}]})
            orig_manifest = manifest_p.read_text(encoding="utf-8")
            audit_p.write_text(orig_audit, encoding="utf-8")
            orig_write = URM._atomic_write_text
            write_calls = {"n": 0}

            def fail_second_write(path: Path, text: str) -> None:
                write_calls["n"] += 1
                if write_calls["n"] == 2:
                    raise OSError("Simulated disk full on second write")
                orig_write(path, text)

            with patch.object(URM, "_atomic_write_text", side_effect=fail_second_write):
                with self.assertRaises(OSError):
                    URM.run(apply=True, root=tr)
            self.assertEqual(manifest_p.read_text(encoding="utf-8"), orig_manifest)
            self.assertEqual(audit_p.read_text(encoding="utf-8"), orig_audit)
            self.assertFalse((tr / "CHECKSUMS.sha256").exists())

            # 3. Normal apply succeeds, then post-write verification failure surfaces rc=1.
            rc_ok, _ = URM.run(apply=True, root=tr)
            self.assertEqual(rc_ok, 0)
            self.assertTrue((tr / "CHECKSUMS.sha256").is_file())
            orig_run = URM.run

            def fail_verify_pass(*, apply: bool, root: Path = URM.ROOT, scope: str | None = None):
                if not apply:
                    return 1, ["Simulated post-write drift"]
                if scope is None:
                    return orig_run(apply=apply, root=root)
                return orig_run(apply=apply, root=root, scope=scope)

            with patch.object(URM, "run", side_effect=fail_verify_pass):
                rc_post, msgs_post = orig_run(apply=True, root=tr)
            self.assertEqual(rc_post, 1)
            self.assertEqual(msgs_post, ["Simulated post-write drift"])

    def test_r2_09_r2_10_r2_11_windows_ps_blocked_and_budget_exact_boundaries(self) -> None:
        with patch.object(VR.sys, "platform", "linux"), patch.object(shutil, "which", return_value=None):
            rep = VR.verify_release(ROOT, package_smoke=True)
        self.assertFalse(rep["passed"])
        self.assertEqual(rep["status"], "BLOCKED")
        self.assertEqual(rep["package_smoke"]["status"], "BLOCKED_NO_POWERSHELL")
        zip_chk = next(c for c in rep["checks"] if c["name"] == "package_zip_integrity")
        smoke_chk = next(c for c in rep["checks"] if c["name"] == "standalone_install_smoke")
        self.assertTrue(zip_chk["passed"], zip_chk)
        self.assertEqual(zip_chk["status"], "PASS")
        self.assertFalse(smoke_chk["passed"])
        self.assertEqual(smoke_chk["status"], "BLOCKED_NO_POWERSHELL")

        with patch.object(VR.sys, "platform", "win32"), patch.object(shutil, "which", return_value=None):
            rep_win = VR.verify_release(ROOT, package_smoke=True)
        self.assertEqual(rep_win["status"], "BLOCKED")
        self.assertEqual(rep_win["package_smoke"]["status"], "BLOCKED_NO_POWERSHELL")
        self.assertTrue(next(c for c in rep_win["checks"] if c["name"] == "package_zip_integrity")["passed"])

        with patch.object(VR.sys, "platform", "win32"), patch.object(shutil, "which", return_value="powershell.exe"), patch.object(
            VR, "_run_ps", return_value=None
        ):
            rep_fnf = VR.verify_release(ROOT, package_smoke=True)
        self.assertEqual(rep_fnf["status"], "BLOCKED")
        self.assertEqual(rep_fnf["package_smoke"]["status"], "BLOCKED_NO_POWERSHELL")

        # Audit exact 30,000 B module limit + manifest tier2 target warning check.
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            mod_dir = tr / "skills" / "domain-skill-builder" / "scripts"
            mod_dir.mkdir(parents=True)
            sk_dir = tr / "skills" / "sample-sk"
            sk_dir.mkdir(parents=True)
            (tr / "manifests").mkdir(parents=True)
            (sk_dir / "SKILL.md").write_text(
                "---\nname: sample-sk\ndescription: Use when testing exact token target warning vs limit boundary.\n---\n\n"
                + ("a" * 4000),  # 1,000 est tokens <= 1,300
                encoding="utf-8",
            )
            (tr / "manifests" / "skills-manifest.json").write_text(
                json.dumps({"skills": [{"skill_name": "sample-sk", "token_budget": {"tier2_target_max_tokens": 900}}]}),
                encoding="utf-8",
            )
            (mod_dir / "under.py").write_bytes(b"#" * 29999)
            ok_rep = ASB.audit_budgets(tr)
            self.assertTrue(ok_rep["passed"])
            self.assertEqual(len(ok_rep["warnings"]), 1)
            self.assertIn("sample-sk/SKILL.md exceeds manifest tier2_target_max_tokens", ok_rep["warnings"][0])
            (mod_dir / "exact.py").write_bytes(b"#" * 30000)
            bad_rep = ASB.audit_budgets(tr)
            self.assertFalse(bad_rep["passed"])
            self.assertTrue(any("exact.py" in v and "30000" in v for v in bad_rep["violations"]))

    def test_r2_01_r2_02_r2_03_dkc_rolling_back_recovery_and_lock_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            proj.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=str(proj), check=True)
            subprocess.run(
                [sys.executable, "-B", str(DSB_SCRIPTS / "git_privacy.py"), "apply", "--project-root", str(proj)],
                check=True,
                capture_output=True,
                text=True,
            )
            kb = proj / ".domain-kb"
            kb.mkdir(exist_ok=True)

            # R2-03: Fresh empty lock protected within grace; exact token required for release_owned_lock.
            lock_p = kb / ".tx.lock"
            lock_p.write_text("", encoding="utf-8")
            self.assertFalse(DSB_COMMON.try_reclaim_stale_pid_lock(lock_p, corrupt_grace_seconds=2.0))
            self.assertFalse(DKC._try_reclaim_stale_lock(lock_p, corrupt_grace_seconds=2.0))
            old_t = time.time() - 10.0
            os.utime(lock_p, (old_t, old_t))
            self.assertTrue(DKC._try_reclaim_stale_lock(lock_p, corrupt_grace_seconds=2.0))
            lock_p.write_text("999999:tok-owner:2026-01-01\n", encoding="utf-8")
            DSB_COMMON.release_owned_lock(lock_p, "tok")
            self.assertTrue(lock_p.exists())
            DSB_COMMON.release_owned_lock(lock_p, "tok-owner")
            self.assertFalse(lock_p.exists())

            # R2-01: Interrupted rollback (KB + backed_skills + created_skills) recovers idempotently.
            def _seed_tx(tx_id: str) -> tuple[Path, Path]:
                bk_root = kb / "backups" / tx_id
                bk_kb = bk_root / "kb"
                bk_old = bk_root / "skills" / "old-sk"
                bk_kb.mkdir(parents=True)
                bk_old.mkdir(parents=True)
                (bk_kb / "a.txt").write_bytes(b"before-a")
                (bk_kb / "b.txt").write_bytes(b"before-b")
                (bk_old / "SKILL.md").write_bytes(b"old-sk-v1")
                (kb / "a.txt").write_bytes(b"after-a")
                (kb / "b.txt").write_bytes(b"after-b")
                old_live = proj / ".agents" / "skills" / "old-sk"
                new_live = proj / ".agents" / "skills" / "new-sk"
                old_live.mkdir(parents=True, exist_ok=True)
                new_live.mkdir(parents=True, exist_ok=True)
                (old_live / "SKILL.md").write_bytes(b"old-sk-v2")
                (new_live / "SKILL.md").write_bytes(b"new-sk-v1")
                (new_live / DSB_COMMON.BUILDER_META_FILENAME).write_text(
                    json.dumps({"generator": DSB_COMMON.GENERATOR_ID, "skill_name": "new-sk"}), encoding="utf-8"
                )
                journal = {
                    "schema_version": "2.0",
                    "tx_id": tx_id,
                    "project_root_tag": proj.name,
                    "phase": "committed",
                    "kb_tree_sha256": DSB_COMMON.tree_sha256(bk_kb),
                    "kb_before_files": {"a.txt": DSB_COMMON.sha256_bytes(b"before-a"), "b.txt": DSB_COMMON.sha256_bytes(b"before-b")},
                    "kb_after_files": {"a.txt": DSB_COMMON.sha256_bytes(b"after-a"), "b.txt": DSB_COMMON.sha256_bytes(b"after-b")},
                    "kb_created_files": [],
                    "backed_skills": {"old-sk": {"tree_sha256": DSB_COMMON.tree_sha256(bk_old), "files": {"SKILL.md": DSB_COMMON.sha256_bytes(b"old-sk-v1")}}},
                    "after_skills": {"old-sk": {"tree_sha256": DSB_COMMON.tree_sha256(old_live), "files": {"SKILL.md": DSB_COMMON.sha256_bytes(b"old-sk-v2")}}},
                    "created_skills": ["new-sk"],
                    "touched_skills": {
                        "old-sk": {"created": False, "written_files": {"SKILL.md": DSB_COMMON.sha256_bytes(b"old-sk-v2")}, "meta_written": False, "meta_hash": None},
                        "new-sk": {"created": True, "written_files": {"SKILL.md": DSB_COMMON.sha256_bytes(b"new-sk-v1")}, "meta_written": True, "meta_hash": DSB_COMMON.sha256_file(new_live / DSB_COMMON.BUILDER_META_FILENAME)},
                    },
                }
                (bk_root / "journal.json").write_text(json.dumps(journal), encoding="utf-8")
                return bk_root, old_live

            tx_id = "20261225T120001-a1b2c3d4"
            bk_root, old_live = _seed_tx(tx_id)
            orig_wb = DSB_COMMON.atomic_write_bytes
            wb_calls = {"n": 0}

            def fail_second_restore(path: Path, data: bytes, *, project_root: Path | None = None) -> None:
                if path.name != "journal.json":
                    wb_calls["n"] += 1
                    if wb_calls["n"] == 2:
                        raise OSError("Simulated USB/disk interrupt mid-rollback")
                orig_wb(path, data, project_root=project_root)

            with patch.object(DSB_COMMON, "atomic_write_bytes", side_effect=fail_second_restore):
                with self.assertRaises(OSError):
                    DKC.rollback_tx(proj, tx_id)

            self.assertEqual((kb / "a.txt").read_bytes(), b"before-a")
            self.assertEqual((kb / "b.txt").read_bytes(), b"after-b")

            self.assertEqual(json.loads((bk_root / "journal.json").read_text(encoding="utf-8"))["phase"], "rolling_back")
            self.assertEqual(DKC.inspect_pending_tx(proj)["pending"][0]["phase"], "rolling_back")
            rec = DKC.recover_interrupted(proj)
            self.assertEqual(rec["status"], "RECOVERED")
            self.assertEqual((kb / "a.txt").read_bytes(), b"before-a")
            self.assertEqual((kb / "b.txt").read_bytes(), b"before-b")
            self.assertEqual((old_live / "SKILL.md").read_bytes(), b"old-sk-v1")
            self.assertFalse((proj / ".agents" / "skills" / "new-sk").exists())
            self.assertEqual(json.loads((bk_root / "journal.json").read_text(encoding="utf-8"))["phase"], "rolled_back")

            # R2-01/R2-02: Concurrent user edit on old-sk during interrupted rolling_back preserves edit & flags incomplete.
            tx_conc = "20261225T120002-b2c3d4e5"
            bk_conc, old_conc = _seed_tx(tx_conc)
            wb_calls["n"] = 0
            with patch.object(DSB_COMMON, "atomic_write_bytes", side_effect=fail_second_restore):
                with self.assertRaises(OSError):
                    DKC.rollback_tx(proj, tx_conc)
            (old_conc / "SKILL.md").write_bytes(b"user-concurrent-edit")
            rec_conc = DKC.recover_interrupted(proj)
            self.assertEqual(rec_conc["status"], "RECOVERY_INCOMPLETE")
            self.assertTrue(rec_conc["recovery_incomplete"])
            self.assertEqual((old_conc / "SKILL.md").read_bytes(), b"user-concurrent-edit")
            shutil.rmtree(bk_conc)
            (bk_root / "journal.json").unlink()

            # R2-02: Swapping recovery with missing pre-existing skill file must report RECOVERY_INCOMPLETE.
            tx_inc = "20261225T120003-c3d4e5f6"
            bk2 = kb / "backups" / tx_inc
            (bk2 / "kb").mkdir(parents=True)
            (bk2 / "skills" / "demo-sk").mkdir(parents=True)
            (bk2 / "skills" / "demo-sk" / "SKILL.md").write_bytes(b"old-skill")
            (proj / ".agents" / "skills" / "demo-sk").mkdir(parents=True, exist_ok=True)
            j2 = {
                "schema_version": "2.0",
                "tx_id": tx_inc,
                "project_root_tag": proj.name,
                "phase": "swapping",
                "kb_tree_sha256": DSB_COMMON.tree_sha256(bk2 / "kb"),
                "kb_before_files": {},
                "kb_written_hashes": {},
                "kb_created_files": [],
                "kb_touched_files": [],
                "backed_skills": {"demo-sk": {"tree_sha256": DSB_COMMON.tree_sha256(bk2 / "skills" / "demo-sk")}},
                "after_skills": {},
                "created_skills": [],
                "touched_skills": {"demo-sk": {"created": False, "written_files": {"SKILL.md": DSB_COMMON.sha256_bytes(b"written")}}},
            }
            (bk2 / "journal.json").write_text(json.dumps(j2), encoding="utf-8")
            rec2 = DKC.recover_interrupted(proj)
            self.assertEqual(rec2["status"], "RECOVERY_INCOMPLETE")
            self.assertTrue(rec2["recovery_incomplete"])
            self.assertEqual(rec2["incomplete"], [tx_inc])

    def test_verify_release_read_only_passes(self) -> None:
        rep = VR.verify_release(ROOT, package_smoke=False)
        self.assertTrue(rep["passed"], rep)
        self.assertEqual(
            [c["name"] for c in rep["checks"]],
            ["office_common", "release_metadata", "skill_budget", "eval_lock_integrity", "eval_schema_validation"],
        )
        self.assertTrue(all(c["passed"] for c in rep["checks"]))

    def test_eval_tamper_detected_even_after_checksums_regen_and_no_auto_relock(self) -> None:
        import verify_eval_locks as VEL

        with tempfile.TemporaryDirectory() as td:
            syn = Path(td) / "syn_release"
            for rel_dir in ("tools", "manifests", "evals", "policies", "skills/alpha"):
                (syn / rel_dir).mkdir(parents=True, exist_ok=True)
            shutil.copytree(ROOT / "tools" / "office_common", syn / "tools" / "office_common")
            for tname in ("sync_office_common.py", "update_release_metadata.py", "audit_skill_budget.py", "verify_eval_locks.py", "verify_release.py"):
                shutil.copy2(ROOT / "tools" / tname, syn / "tools" / tname)
            for sk in ("docx", "pptx", "xlsx"):
                od = syn / "skills" / sk / "scripts" / "office"
                shutil.copytree(ROOT / "tools" / "office_common", od)
                shutil.copy2(ROOT / "skills" / sk / "SKILL.md", syn / "skills" / sk / "SKILL.md")
                shutil.copy2(ROOT / "skills" / sk / "LICENSE.txt", syn / "skills" / sk / "LICENSE.txt")
            (syn / "skills" / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: Synthetic alpha skill for eval tamper test.\n---\nBody\n",
                encoding="utf-8",
            )
            shutil.copytree(ROOT / "evals", syn / "evals", dirs_exist_ok=True)
            # Minimal valid manifest + audit matching skills in synthetic copy
            m_skills = []
            for sname in ("alpha", "docx", "pptx", "xlsx"):
                m_skills.append(
                    {
                        "skill_name": sname,
                        "license": "MIT-Custom" if sname == "alpha" else "Apache-2.0",
                        "checksum": "0" * 64,
                        "verification_evidence": {"skill_tree_sha256": "0" * 64},
                    }
                )
            (syn / "manifests" / "skills-manifest.json").write_text(
                json.dumps({"schema_version": "5.0.0", "library_version": "V5.1.1-Hardened", "skills": m_skills, "presets": []}),
                encoding="utf-8",
            )
            (syn / "manifests" / "third_party_audit.json").write_text(
                json.dumps({"skills": [{"skill_name": s, "release_tree_sha256": "0" * 64, "release_file_count": 0} for s in ("docx", "pptx", "xlsx")]}),
                encoding="utf-8",
            )
            # Tamper one historical eval dataset AND its sidecar lock, then run update_release_metadata --apply!
            ev_path = syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.json"
            sha_path = syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.sha256"
            orig_lock_bytes = sha_path.read_bytes()
            ev_data = json.loads(ev_path.read_text(encoding="utf-8"))
            ev_data["cases"][0]["prompt"] = "TAMPERED PROMPT"
            ev_path.write_text(json.dumps(ev_data, indent=2), encoding="utf-8")

            rc_apply, _ = URM.run(apply=True, root=syn)
            self.assertEqual(rc_apply, 0)
            # update_release_metadata --apply MUST NOT auto-relock historical eval sidecars
            self.assertEqual(sha_path.read_bytes(), orig_lock_bytes)

            # Even after CHECKSUMS.sha256 was regenerated, verify_release catches eval lock mismatch!
            rep = VR.verify_release(syn, package_smoke=False)
            self.assertFalse(rep["passed"])
            eval_chk = next(c for c in rep["checks"] if c["name"] == "eval_lock_integrity")
            self.assertFalse(eval_chk["passed"])

            # Even if attacker also updated the sidecar lock AND regenerated CHECKSUMS.sha256,
            # baseline pinning catches it!
            import hashlib
            tampered_sha = hashlib.sha256(ev_path.read_bytes()).hexdigest().lower()
            sha_path.write_text(f"{tampered_sha}  {ev_path.name}\n", encoding="utf-8")
            rc_apply2, _ = URM.run(apply=True, root=syn)
            self.assertEqual(rc_apply2, 0)
            lock_rep = VEL.check_eval_locks(syn)
            self.assertFalse(lock_rep["passed"])
            self.assertTrue(any("baseline mismatch" in e for e in lock_rep["errors"]), lock_rep["errors"])

            # Reject orphaned and double-extension locks
            (syn / "evals" / "ORPHAN.sha256").write_text(f"{'a'*64}  MISSING.json\n", encoding="utf-8")
            (syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.json.sha256").write_bytes(orig_lock_bytes)
            lock_rep2 = VEL.check_eval_locks(syn)
            self.assertFalse(lock_rep2["passed"])
            # Reject duplicate dataset stems (.jsonl next to .json), empty JSONL, and invalid eval field types without TypeError.
            (syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.jsonl").write_text("", encoding="utf-8")
            coll_rep = VEL.check_eval_locks(syn)
            self.assertFalse(coll_rep["passed"])
            self.assertTrue(any("Duplicate eval dataset stem" in e for e in coll_rep["errors"]), coll_rep["errors"])

            (syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.jsonl").unlink()
            empty_l = syn / "evals" / "EMPTY_TEST.jsonl"
            empty_l.write_text("\n", encoding="utf-8")
            empty_sha = hashlib.sha256(empty_l.read_bytes()).hexdigest().lower()
            (syn / "evals" / "EMPTY_TEST.sha256").write_text(f"{empty_sha}  EMPTY_TEST.jsonl\n", encoding="utf-8")
            sch_bad = VEL.check_eval_schemas(syn)
            self.assertFalse(sch_bad["passed"])
            self.assertTrue(any("empty JSONL dataset" in e for e in sch_bad["errors"]), sch_bad["errors"])
            empty_l.unlink()
            (syn / "evals" / "EMPTY_TEST.sha256").unlink()

            # Mutate holdout row to test bad schema types (missing id, expected_primary=42, negative_skills=1 and [None]).
            v5_p = syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.json"
            v5_bad = json.loads(v5_p.read_text(encoding="utf-8"))
            v5_bad["cases"][0].pop("id", None)
            v5_bad["cases"][0]["expected_primary"] = 42
            v5_bad["cases"][0]["negative_skills"] = [None]
            v5_bad["cases"][1]["negative_skills"] = 1
            v5_p.write_text(json.dumps(v5_bad), encoding="utf-8")
            sch_types = VEL.check_eval_schemas(syn)
            self.assertFalse(sch_types["passed"])
            joined = "\n".join(sch_types["errors"])
            self.assertIn("missing or non-string id", joined)
            self.assertIn("expected_primary has invalid type", joined)
            self.assertIn("negative_skills item must be non-empty str", joined)
            self.assertIn("negative_skills must be a list", joined)

    def test_r1_13_and_r1_16_zip_only_no_powershell_mutually_exclusive_and_pythonoptimize(self) -> None:
        # Mutually exclusive CLI flags --zip-only and --package-smoke.
        p_both = subprocess.run(
            [sys.executable, "-B", str(TOOLS_DIR / "verify_release.py"), "--zip-only", "--package-smoke"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertNotEqual(p_both.returncode, 0)

        # Real subprocess with empty PATH (no powershell.exe/pwsh) MUST pass --zip-only even with PYTHONOPTIMIZE=1!
        env_no_ps = os.environ.copy()
        env_no_ps["PATH"] = ""
        env_no_ps["PYTHONOPTIMIZE"] = "1"
        p_zip = subprocess.run(
            [sys.executable, "-B", str(TOOLS_DIR / "verify_release.py"), "--zip-only", "--json"],
            cwd=str(ROOT),
            env=env_no_ps,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(p_zip.returncode, 0, p_zip.stdout + p_zip.stderr)
        zrep = json.loads(p_zip.stdout)
        self.assertEqual(zrep["status"], "PASS")
        self.assertEqual(zrep["package_smoke"]["status"], "SKIPPED_ZIP_ONLY")
        zip_chk = next(c for c in zrep["checks"] if c["name"] == "package_zip_integrity")
        self.assertTrue(zip_chk["passed"], zip_chk)

        # Scrubbed env strips PYTHONOPTIMIZE so Python probes cannot disable assertions silently.
        scrubbed = VR._scrubbed_env()
        self.assertNotIn("PYTHONPATH", scrubbed)
        self.assertNotIn("PYTHONOPTIMIZE", scrubbed)


if __name__ == "__main__":
    unittest.main()
