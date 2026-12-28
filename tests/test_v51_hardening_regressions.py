"""Real-filesystem regression suite for Codex Round 3 findings (R3-01..R3-11)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
TESTS_DIR = ROOT / "tests"
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"

for p in (TOOLS_DIR, TESTS_DIR, TBG_SCRIPTS, DSB_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import _common as C  # noqa: E402
import _evidence as EV  # noqa: E402
import audit_skill_budget as ASB  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import context_opt as opt  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import test_release_integrity as TRI  # noqa: E402
import update_release_metadata as URM  # noqa: E402
import verify_release as VR  # noqa: E402


def _load_alias(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _init_protected_project(proj: Path) -> Path:
    proj.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=str(proj), check=True)
    subprocess.run(
        [sys.executable, "-B", str(DSB_SCRIPTS / "git_privacy.py"), "apply", "--project-root", str(proj)],
        check=True,
        capture_output=True,
        text=True,
    )
    kb = proj / ".domain-kb"
    kb.mkdir(exist_ok=True)
    return kb


def _seed_real_apply_update(proj: Path, *, with_created_skill: bool = False) -> tuple[Path, str]:
    kb = _init_protected_project(proj)
    (kb / "guide.md").write_text("# Guide\nv1\n", encoding="utf-8")
    (kb / "second.md").write_text("# Second\nv1\n", encoding="utf-8")
    demo_sk = proj / ".agents" / "skills" / "demo-skill"
    demo_sk.mkdir(parents=True, exist_ok=True)
    (demo_sk / "SKILL.md").write_text("---\nname: demo-skill\ndescription: Synthetic test skill.\n---\nBody v1\n", encoding="utf-8")
    (demo_sk / "notes.txt").write_text("notes v1\n", encoding="utf-8")

    snap = DKC.take_snapshot(proj, explicit_skills=["demo-skill"], adopt_new=True)
    self_gen = snap["generation_id"]
    assert self_gen

    prop = proj / ".domain-kb" / "_proposed"
    (prop / "kb").mkdir(parents=True, exist_ok=True)
    (prop / "kb" / "guide.md").write_text("# Guide\nv2\n", encoding="utf-8")
    (prop / "kb" / "second.md").write_text("# Second\nv2\n", encoding="utf-8")
    (prop / "skills" / "demo-skill").mkdir(parents=True, exist_ok=True)
    (prop / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Synthetic test skill.\n---\nBody v2\n", encoding="utf-8"
    )
    (prop / "skills" / "demo-skill" / "notes.txt").write_text("notes v2\n", encoding="utf-8")
    if with_created_skill:
        (prop / "skills" / "created-skill").mkdir(parents=True, exist_ok=True)
        (prop / "skills" / "created-skill" / "SKILL.md").write_text(
            "---\nname: created-skill\ndescription: Newly created test skill.\n---\nCreated v1\n", encoding="utf-8"
        )

    applied = DKC.apply_update(proj, prop)
    assert applied["status"] == "COMMITTED"
    return kb, applied["tx_id"]


class TestV51Round3HardeningRegressions(unittest.TestCase):
    def test_r3_01_real_tx_retry_recovery_restores_missing_skill_file_before_recovered(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            kb, tx_id = _seed_real_apply_update(proj)
            notes_p = proj / ".agents" / "skills" / "demo-skill" / "notes.txt"
            orig_wb = C.atomic_write_bytes

            def fail_notes_once(path: Path, data: bytes, *, project_root: Path | None = None) -> None:
                if path.name == "notes.txt":
                    raise OSError("Simulated write error on notes.txt")
                orig_wb(path, data, project_root=project_root)

            with patch.object(C, "atomic_write_bytes", side_effect=fail_notes_once):
                with self.assertRaises(OSError):
                    DKC.rollback_tx(proj, tx_id)

            journal_p = kb / "backups" / tx_id / "journal.json"
            self.assertEqual(json.loads(journal_p.read_text(encoding="utf-8"))["phase"], "rolling_back")

            # Simulate missing notes.txt AND a retry error during recover_interrupted #1 -> RECOVERY_INCOMPLETE.
            notes_p.unlink()
            orig_rec_wb = C.atomic_write_bytes

            def keep_missing_on_notes(path: Path, data: bytes, *, project_root: Path | None = None) -> None:
                if path.name == "notes.txt":
                    return  # Simulate silent write miss caught by postcondition check!
                orig_rec_wb(path, data, project_root=project_root)

            with patch.object(C, "atomic_write_bytes", side_effect=keep_missing_on_notes):
                rec1 = DKC.recover_interrupted(proj)
            self.assertEqual(rec1["status"], "RECOVERY_INCOMPLETE")
            self.assertTrue(rec1["recovery_incomplete"])
            self.assertEqual(json.loads(journal_p.read_text(encoding="utf-8"))["phase"], "recovery_incomplete")
            self.assertFalse(notes_p.exists())

            # Retry #2 without fault MUST still restore missing notes.txt completely BEFORE returning RECOVERED.
            rec2 = DKC.recover_interrupted(proj)
            self.assertEqual(rec2["status"], "RECOVERED")
            self.assertFalse(rec2["recovery_incomplete"])
            self.assertTrue(notes_p.is_file())
            self.assertEqual(notes_p.read_text(encoding="utf-8"), "notes v1\n")
            self.assertEqual(DKC.inspect_pending_tx(proj)["status"], "NO_PENDING")

    def test_r3_02_direct_committed_rollback_preserves_mid_flight_user_edits_and_runs_postcondition(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            kb, tx_id = _seed_real_apply_update(proj, with_created_skill=True)
            second_p = kb / "second.md"
            notes_p = proj / ".agents" / "skills" / "demo-skill" / "notes.txt"
            created_dir = proj / ".agents" / "skills" / "created-skill"
            orig_wb = C.atomic_write_bytes
            injected = {"done": False}

            def race_user_edits(path: Path, data: bytes, *, project_root: Path | None = None) -> None:
                orig_wb(path, data, project_root=project_root)
                if path.name == "guide.md" and not injected["done"]:
                    injected["done"] = True
                    second_p.write_text("USER CONCURRENT KB EDIT\n", encoding="utf-8")
                    notes_p.write_text("USER CONCURRENT SKILL EDIT\n", encoding="utf-8")
                    (created_dir / "user_extra.txt").write_text("KEEP ME\n", encoding="utf-8")

            with patch.object(C, "atomic_write_bytes", side_effect=race_user_edits):
                res = DKC.rollback_tx(proj, tx_id)

            self.assertEqual(res["status"], "RECOVERY_INCOMPLETE")
            self.assertTrue(res["recovery_incomplete"])
            self.assertEqual(second_p.read_text(encoding="utf-8"), "USER CONCURRENT KB EDIT\n")
            self.assertEqual(notes_p.read_text(encoding="utf-8"), "USER CONCURRENT SKILL EDIT\n")
            self.assertEqual((created_dir / "user_extra.txt").read_text(encoding="utf-8"), "KEEP ME\n")
            self.assertEqual((kb / "guide.md").read_text(encoding="utf-8"), "# Guide\nv1\n")

    def test_r3_03_rejects_non_bool_rollback_force_and_swapping_force(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            kb, tx_id = _seed_real_apply_update(proj)
            jp = kb / "backups" / tx_id / "journal.json"
            j = json.loads(jp.read_text(encoding="utf-8"))

            j["phase"] = "recovery_incomplete"
            j["recovery_origin"] = "committed_rollback"
            j["rollback_force"] = "false"
            jp.write_text(json.dumps(j), encoding="utf-8")
            with self.assertRaises(ValueError):
                DKC.recover_interrupted(proj)

            j["phase"] = "swapping"
            j["recovery_origin"] = "swapping"
            j["rollback_force"] = True
            jp.write_text(json.dumps(j), encoding="utf-8")
            with self.assertRaises(ValueError):
                DKC.recover_interrupted(proj)

    def test_r3_04_pending_tx_blocks_second_rollback_index_blocks_and_kb_mutex_serializes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            kb, tx1 = _seed_real_apply_update(proj)
            tx2 = "20261225T120009-deadbeef"
            jp1 = kb / "backups" / tx1 / "journal.json"
            j1 = json.loads(jp1.read_text(encoding="utf-8"))
            j1["phase"] = "rolling_back"
            jp1.write_text(json.dumps(j1), encoding="utf-8")

            # Live .tx.lock blocks build_index.
            lock_p = kb / ".tx.lock"
            lock_p.write_text(f"{os.getpid()}:tok123:2026-01-01\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                BKI.build_index(proj)
            lock_p.unlink()

            # Second tx rollback refused while tx1 is pending.
            shutil.copytree(kb / "backups" / tx1, kb / "backups" / tx2)
            j2 = json.loads(jp1.read_text(encoding="utf-8"))
            j2["tx_id"] = tx2
            j2["phase"] = "committed"
            (kb / "backups" / tx2 / "journal.json").write_text(json.dumps(j2), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                DKC.rollback_tx(proj, tx2)

            # C.kb_mutex prevents concurrent thread overlap across critical sections.
            active = {"n": 0, "max": 0}
            errs: list[Exception] = []

            def _worker() -> None:
                try:
                    for _ in range(4):
                        with C.kb_mutex(kb, proj):
                            active["n"] += 1
                            active["max"] = max(active["max"], active["n"])
                            time.sleep(0.01)
                            active["n"] -= 1
                except Exception as exc:  # pragma: no cover
                    errs.append(exc)

            threads = [threading.Thread(target=_worker) for _ in range(3)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errs, [])
            self.assertEqual(active["max"], 1)

    def test_r3_05_release_clean_tree_rejects_backup_scratch_staging_and_stray_logs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            for ok_rel in (
                "tests/fixtures/synthetic_repo/.venv/m.py",
                "tests/fixtures/synthetic_repo/node_modules/p.js",
                "tests/fixtures/synthetic_repo/build/app.elf",
                "tests/fixtures/synthetic_repo/logs/run.log",
            ):
                p = tr / ok_rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("ok\n", encoding="utf-8")
            self.assertEqual(TRI.audit_tree_hygiene(tr, scope="standalone_release"), [])
            self.assertEqual(len(URM._iter_clean_files(tr, root_for_git=tr)), 4)

            for bad_rel in (
                "backup/local.txt",
                "backup-2026/item.sql",
                "scratch/private.txt",
                "staging/local.txt",
                "_" + "v5_workspace.zip",
                "debug.log",
                "local.bak",
            ):
                bp = tr / bad_rel
                bp.parent.mkdir(parents=True, exist_ok=True)
                bp.write_text("bad\n", encoding="utf-8")
                with self.assertRaises(RuntimeError, msg=bad_rel):
                    URM._iter_clean_files(tr, root_for_git=tr)
                self.assertNotEqual(TRI.audit_tree_hygiene(tr, scope="standalone_release"), [], msg=bad_rel)
                if bp.parent == tr:
                    bp.unlink()
                else:
                    shutil.rmtree(tr / bad_rel.split("/", 1)[0])

    def test_r3_06_r3_07_lexical_cli_reparse_preflight_and_rollback_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td) / "alias_root"
            tr.mkdir()
            with patch("sync_office_common._is_reparse_point", side_effect=lambda p: p == Path(os.path.abspath(str(tr)))):
                for fn in (URM.main, ASB.main, VR.main):
                    with self.assertRaises(RuntimeError):
                        fn(["--root", str(tr)])

            (tr / "manifests").mkdir()
            (tr / "skills" / "alpha").mkdir(parents=True)
            mp = tr / "manifests" / "skills-manifest.json"
            ap = tr / "manifests" / "third_party_audit.json"
            # Missing SKILL.md & missing presets & Apache-2.0 missing from audit.
            mp.write_text(
                json.dumps(
                    {
                        "skills": [
                            {"skill_name": "alpha", "license": "Apache-2.0", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            ap.write_text(json.dumps({"skills": []}), encoding="utf-8")
            rc, msgs = URM.run(apply=True, root=tr)
            self.assertEqual(rc, 1)
            joined = "\n".join(msgs)
            self.assertIn("Missing or unsafe SKILL.md", joined)
            self.assertIn("presets", joined)
            self.assertIn("Apache-2.0 skill missing from third_party_audit", joined)

            # Audit rejects reparse skills-manifest.json.
            with patch.object(ASB, "_assert_no_reparse_ancestors", side_effect=lambda s, t: (_ for _ in ()).throw(RuntimeError("reparse")) if t.name == "skills-manifest.json" else None):
                with self.assertRaises(RuntimeError):
                    ASB.audit_budgets(tr)

            # Persistent write+rollback failure raises ROLLBACK_INCOMPLETE cleanly.
            (tr / "skills" / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: Valid alpha skill description.\n---\nBody\n", encoding="utf-8"
            )
            mp.write_text(
                json.dumps({"skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}], "presets": []}),
                encoding="utf-8",
            )
            ap.write_text(json.dumps({"skills": [{"skill_name": "alpha", "release_tree_sha256": "0" * 64, "release_file_count": 0}]}), encoding="utf-8")
            orig_wt = URM._atomic_write_text
            orig_wb = URM._atomic_write_bytes
            calls = {"n": 0}

            def fail_write_and_rollback(path: Path, text: str) -> None:
                calls["n"] += 1
                if calls["n"] >= 2:
                    raise OSError("disk error")
                orig_wt(path, text)

            def fail_rollback_bytes(path: Path, data: bytes) -> None:
                if calls["n"] >= 2:
                    raise OSError("rollback disk error")
                orig_wb(path, data)

            with patch.object(URM, "_atomic_write_text", side_effect=fail_write_and_rollback), patch.object(
                URM, "_atomic_write_bytes", side_effect=fail_rollback_bytes
            ):
                with self.assertRaisesRegex(RuntimeError, "ROLLBACK_INCOMPLETE"):
                    URM.run(apply=True, root=tr)

    def test_r3_09_private_helper_hooks_isolated(self) -> None:
        opt_alias = _load_alias("ctx_priv_alias", TBG_SCRIPTS / "context_opt.py")
        ev_alias = _load_alias("ev_priv_alias", DSB_SCRIPTS / "_evidence.py")
        dkc_alias = _load_alias("dkc_priv_alias", DSB_SCRIPTS / "detect_knowledge_changes.py")
        calls = {"ctx": 0, "ev": 0, "dkc": 0}

        def _fake_redact(txt: str, *, redaction_mode: str = "strict"):
            calls["ctx"] += 1
            return txt, 0

        with patch.object(opt, "redact_secrets", side_effect=_fake_redact):
            opt._sanitize_display_path("dir/file.txt")
            self.assertEqual(calls["ctx"], 1)
            opt_alias._sanitize_display_path("dir/file.txt")
            self.assertEqual(calls["ctx"], 1)

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            kb = proj / ".domain-kb"
            kb.mkdir()
            with patch.object(EV, "_load_plan_state_optional", side_effect=lambda *a, **kw: calls.__setitem__("ev", calls["ev"] + 1) or None):
                EV.validate_source_registry_data({"schema_version": "2.2.0", "sources": []}, project_root=proj)
                self.assertEqual(calls["ev"], 1)
                ev_alias.validate_source_registry_data({"schema_version": "2.2.0", "sources": []}, project_root=proj)
                self.assertEqual(calls["ev"], 1)

            (kb / "notes.MD").write_text("hi\n", encoding="utf-8")
            orig_ci = DKC._is_case_insensitive_fs()

            def _flipped() -> bool:
                calls["dkc"] += 1
                return not orig_ci

            canon_calls = {"n": 0}
            with patch.object(DKC, "_is_case_insensitive_fs", side_effect=lambda: canon_calls.__setitem__("n", canon_calls["n"] + 1) or orig_ci), patch.object(
                dkc_alias, "_is_case_insensitive_fs", side_effect=_flipped
            ):
                dkc_alias._scan_kb_files(kb)
            self.assertGreater(calls["dkc"], 0)
            self.assertEqual(canon_calls["n"], 0)

    def test_r3_10_r3_11_smoke_ledger_pwsh_resolution_and_zip_drive_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            ex = tr / "extract"
            proj = tr / "proj"
            (ex / "skills" / "domain-skill-builder").mkdir(parents=True)
            (ex / "skills" / "domain-skill-builder" / "SKILL.md").write_text("a\n", encoding="utf-8")
            (ex / "policies").mkdir(parents=True)
            (ex / "policies" / "skill-routing.md").write_text("## Skill Routing\n", encoding="utf-8")
            (proj / ".agents" / "skills" / "domain-skill-builder").mkdir(parents=True)
            (proj / ".agents" / "skills" / "domain-skill-builder" / "SKILL.md").write_text("a\n", encoding="utf-8")
            h, _ = URM.tree_sha256_and_count(ex / "skills" / "domain-skill-builder")
            (proj / ".agents" / "installed-skills.json").write_text(
                json.dumps({"schema_version": "5.0.0", "managed_skills": [{"skill_name": "domain-skill-builder", "tree_sha256": h}]}),
                encoding="utf-8",
            )
            (proj / "AGENTS.md").write_text(
                "<!-- personal-ai-skills-library:language-policy:start -->\n<!-- personal-ai-skills-library:skill-routing:start -->\n.agents/policies/skill-routing.md\n",
                encoding="utf-8",
            )
            err = VR._verify_smoke_installed_project(ex, proj, 521, expected_skills={"domain-skill-builder", "token-budget-guard"})
            self.assertIsNotNone(err)
            self.assertEqual(err["status"], "FAILED_LEDGER_SKILLS_MISMATCH")

            zpath = tr / "evil.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("C:\\evil.txt", "boom")
            with zipfile.ZipFile(zpath, "r") as zf:
                self.assertEqual(VR._validate_zip_members(zf, ex), "UNSAFE_ZIP_MEMBER:C:/evil.txt")

        with patch.object(sys, "platform", "win32"), patch.object(
            shutil, "which", side_effect=lambda name: "C:\\pwsh\\pwsh.exe" if name == "pwsh" else None
        ):
            self.assertEqual(VR.resolve_powershell_exe(), "C:\\pwsh\\pwsh.exe")
            self.assertEqual(TRI._resolve_powershell_exe(), "C:\\pwsh\\pwsh.exe")


if __name__ == "__main__":
    unittest.main()
