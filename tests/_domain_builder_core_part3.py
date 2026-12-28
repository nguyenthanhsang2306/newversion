"""Modular core suite slice for domain-skill-builder (see test_domain_skill_builder.py facade)."""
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

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _domain_builder_core_helpers import (  # noqa: E402
    BKI, C, DKC, EVALS_DIR, IW, LAUNCHER, MINIMAL_PDF_BYTES, ROOT, SCRIPTS_DIR, SKILL_DIR, VGS, VS,
    _make_generated_skill, _make_source, _run_ps, _run_py,
)

class TestCodexRound3Regressions(unittest.TestCase):
    def _setup_basic_proj(self, root: Path, name: str = "r3_proj") -> tuple[Path, Path, Path]:
        proj = root / name
        (proj / "notes").mkdir(parents=True)
        doc = proj / "notes" / "ch1.md"
        doc.write_text("# Logic v1\nBoolean algebra.\n", encoding="utf-8")
        kb = proj / ".domain-kb"
        (kb / "topics").mkdir(parents=True)
        (kb / "topics" / "logic.md").write_text("# Logic Topic v1\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
        (kb / "source-registry.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "sources": [_make_source("SRC-01", content_hash=C.sha256_file(doc), topics=["logic"])],
                }
            ),
            encoding="utf-8",
        )
        _make_generated_skill(proj, "domain-logic-tutor")
        DKC.take_snapshot(proj, explicit_skills=["domain-logic-tutor"], adopt_new=True)
        return proj, kb, doc

    def test_r3_01_journal_rejects_windows_absolute_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_01")
            outside = proj / "keep_outside_kb.txt"
            outside.write_text("DO NOT DELETE\n", encoding="utf-8")
            bk = DKC.create_backup(proj)
            jp = kb / "backups" / bk["tx_id"] / "journal.json"
            j = json.loads(jp.read_text(encoding="utf-8"))
            j["kb_created_files"] = [str(outside)]
            jp.write_text(json.dumps(j), encoding="utf-8")
            with self.assertRaises(ValueError):
                DKC.rollback_tx(proj, bk["tx_id"])
            self.assertEqual(outside.read_text(encoding="utf-8"), "DO NOT DELETE\n")

    def test_r3_02_standalone_backup_refuses_overwrite_after_user_edit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_02")
            bk = DKC.create_backup(proj)
            topic = kb / "topics" / "logic.md"
            topic.write_text("# USER EDIT AFTER BACKUP\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                DKC.rollback_tx(proj, bk["tx_id"])
            self.assertIn("POST_COMMIT_MODIFIED", str(ctx.exception))
            self.assertEqual(topic.read_text(encoding="utf-8"), "# USER EDIT AFTER BACKUP\n")

    def test_r3_03_concurrent_modification_before_swap_preserves_edit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_03")
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# Logic Topic v2\n", encoding="utf-8")
            topic = kb / "topics" / "logic.md"
            orig_backup = DKC._create_backup_unlocked

            def _backup_then_race(*args, **kwargs):
                res = orig_backup(*args, **kwargs)
                topic.write_text("# CONCURRENT USER EDIT\n", encoding="utf-8")
                return res

            old_fn = DKC._create_backup_unlocked
            DKC._create_backup_unlocked = _backup_then_race
            try:
                with self.assertRaises(RuntimeError) as ctx:
                    DKC.apply_update(proj, prop)
                self.assertIn("CONCURRENT_MODIFICATION", str(ctx.exception))
            finally:
                DKC._create_backup_unlocked = old_fn
            self.assertEqual(topic.read_text(encoding="utf-8"), "# CONCURRENT USER EDIT\n")

    def test_r3_04_mid_swap_failure_cleans_created_kb_and_keeps_unrelated_edit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_04")
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "a_new.md").write_text("# New File\n", encoding="utf-8")
            (prop / "kb" / "topics" / "z_boom.md").write_text("# Boom\n", encoding="utf-8")
            unrelated = kb / "topics" / "unrelated_user.md"
            unrelated.write_text("KEEP ME\n", encoding="utf-8")

            orig_write = C.atomic_write_bytes

            def _fail_on_boom(path: Path, data: bytes, **kwargs):
                if path.name == "z_boom.md":
                    raise OSError("Simulated disk failure mid-swap")
                return orig_write(path, data, **kwargs)

            C.atomic_write_bytes = _fail_on_boom
            try:
                with self.assertRaises(OSError):
                    DKC.apply_update(proj, prop)
            finally:
                C.atomic_write_bytes = orig_write

            self.assertFalse((kb / "topics" / "a_new.md").exists())
            self.assertFalse((kb / "topics" / "z_boom.md").exists())
            self.assertEqual(unrelated.read_text(encoding="utf-8"), "KEEP ME\n")
            # Journal must be rolled_back so no pending tx blocks later work
            journals = list((kb / "backups").glob("*/journal.json"))
            self.assertEqual(json.loads(journals[0].read_text(encoding="utf-8"))["phase"], "rolled_back")

    def test_r3_05_rebuild_index_preserves_idempotency_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_05")
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# Logic Topic v2\nSRC-01.\n", encoding="utf-8")
            ap = DKC.apply_update(proj, prop)
            BKI.build_index(proj)
            diff_after = DKC.diff_changes(proj)
            self.assertFalse(diff_after["has_changes"], diff_after)
            rb = DKC.rollback_tx(proj, ap["tx_id"])
            self.assertEqual(rb["status"], "ROLLED_BACK")
            self.assertIn("v1", (kb / "topics" / "logic.md").read_text(encoding="utf-8"))

    def test_r3_06_stale_lock_recovery_reclaims_dead_pid_but_keeps_live_pid(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_06")
            bk = DKC.create_backup(proj)
            jp = kb / "backups" / bk["tx_id"] / "journal.json"
            j = json.loads(jp.read_text(encoding="utf-8"))
            j["phase"] = "swapping"
            jp.write_text(json.dumps(j), encoding="utf-8")

            lock_p = kb / ".tx.lock"
            lock_p.write_text(f"{os.getpid()}:2026-12-23T00:00:00Z\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                DKC.recover_interrupted(proj)
            self.assertTrue(lock_p.exists())

            lock_p.write_text("999999:2026-01-01T00:00:00Z\n", encoding="utf-8")
            rec = DKC.recover_interrupted(proj)
            self.assertEqual(rec["status"], "RECOVERED")
            self.assertIn(bk["tx_id"], rec["recovered"])
            self.assertFalse(lock_p.exists())

    def test_r3_07_managed_skill_collision_never_overwrites_meta(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_07")
            meta_p = proj / ".agents" / "skills" / "domain-logic-tutor" / C.BUILDER_META_FILENAME
            before_meta = meta_p.read_text(encoding="utf-8")
            # Simulate central installer adopting this skill into installed-skills.json
            ledger = {
                "schema_version": "5.0.0",
                "project_path": str(proj),
                "managed_skills": [{"skill_name": "domain-logic-tutor"}],
            }
            (proj / ".agents" / "installed-skills.json").write_text(json.dumps(ledger), encoding="utf-8")
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# Logic Topic v2\nSRC-01.\n", encoding="utf-8")
            DKC.apply_update(proj, prop)
            self.assertEqual(meta_p.read_text(encoding="utf-8"), before_meta)

    def test_r3_08_deleted_builder_skill_dir_is_not_recreated(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, _ = self._setup_basic_proj(root, "r3_08")
            sd = proj / ".agents" / "skills" / "domain-logic-tutor"
            shutil.rmtree(sd)
            prop = root / "prop"
            (prop / "skills" / "domain-logic-tutor").mkdir(parents=True)
            (prop / "skills" / "domain-logic-tutor" / "SKILL.md").write_text(
                "---\nname: domain-logic-tutor\ndescription: Use when studying updated Digital Logic v2.\n---\n\n# Logic v2\n## Workflow\n1. Read SRC-01.\n",
                encoding="utf-8",
            )
            ap = DKC.apply_update(proj, prop)
            self.assertFalse(sd.exists())
            self.assertIn(".agents/skills/domain-logic-tutor/SKILL.md", ap["conflicts"])
            self.assertTrue(list((kb / "conflicts").glob("domain-logic-tutor__SKILL.md__*.conflict.diff")))

    def test_r3_09_json_credentials_and_token_filename_redacted(self) -> None:
        self.assertTrue(C.is_sensitive_filename("token.txt"))
        self.assertTrue(C.is_sensitive_filename("github_token.json"))
        self.assertFalse(C.is_sensitive_filename("token-budget-guard"))
        self.assertFalse(C.is_sensitive_filename("privacy-and-token-efficiency.md"))
        self.assertFalse(C.is_sensitive_filename("tokenizer.py"))
        self.assertFalse(C.has_live_secret("token: estimated\nbasis=ESTIMATED_CHARS_DIV_4"))
        self.assertTrue(C.has_live_secret('{"api_key": "json-secret-99999", "token": "tok-secret-88888"}'))
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "sec_json"
            topics = proj / ".domain-kb" / "topics"
            topics.mkdir(parents=True)
            (topics / "cfg.md").write_text(
                '# Config\n```json\n{"api_key": "json-secret-99999", "token": "tok-secret-88888"}\n```\n',
                encoding="utf-8",
            )
            (topics / "token.txt").write_text("SHOULD_BE_SKIPPED_999", encoding="utf-8")
            BKI.build_index(proj)
            raw = (proj / ".domain-kb" / "index.json").read_text(encoding="utf-8")
            self.assertNotIn("json-secret-99999", raw)
            self.assertNotIn("tok-secret-88888", raw)
            self.assertNotIn("SHOULD_BE_SKIPPED_999", raw)

    def test_r3_10_missing_skills_dir_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "noskills"
            (proj / ".domain-kb").mkdir(parents=True)
            with self.assertRaises(ValueError):
                DKC.take_snapshot(proj, explicit_skills=["domain-missing"], adopt_new=True)
            proj2, _, _ = self._setup_basic_proj(Path(td), "noskills2")
            shutil.rmtree(proj2 / ".agents" / "skills")
            vrep = VGS.validate_project_skills(proj2)
            self.assertFalse(vrep["valid"])

    def test_r3_11_citation_boundary_and_verified_source_required(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "cit_proj"
            kb = proj / ".domain-kb"
            kb.mkdir(parents=True)
            reg = {
                "schema_version": "1.0.0",
                "sources": [
                    _make_source("SRC-1", status="ONLINE_VERIFIED", source_type="OFFICIAL_DOCUMENTATION", local_path="", url="https://example.org/v1", topics=["digital logic"]),
                    _make_source("SRC-10", status="REJECTED", source_type="UNVERIFIED", local_path="", url="https://example.org/bad", topics=["bad source"]),
                ],
            }
            (kb / "source-registry.json").write_text(json.dumps(reg), encoding="utf-8")
            sd = proj / ".agents" / "skills" / "domain-cit-check"
            sd.mkdir(parents=True)
            (sd / "SKILL.md").write_text(
                "---\nname: domain-cit-check\ndescription: Use when checking Digital Logic citations. Not for backend code.\n---\n\n"
                "# Digital Logic\n## Workflow\n1. Inspect Digital Logic notes citing SRC-10 only. "
                + ("Detail on boolean gates and timing. " * 6)
                + "\n",
                encoding="utf-8",
            )
            vrep = VGS.validate_project_skills(proj, skill_filter="domain-cit-check")
            self.assertFalse(vrep["valid"])
            self.assertTrue(any("unverified/unavailable/rejected" in e for e in vrep["results"][0]["errors"]))

    def test_r3_12_sequential_conflicts_keep_distinct_diffs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj, kb, doc = self._setup_basic_proj(root, "r3_12")
            (kb / "topics" / "logic.md").write_text("# USER MANUAL VERSION\n", encoding="utf-8")
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# PROP V2\n", encoding="utf-8")
            doc.write_text("# Logic v2\n", encoding="utf-8")
            ap1 = DKC.apply_update(proj, prop)
            (prop / "kb" / "topics" / "logic.md").write_text("# PROP V3\n", encoding="utf-8")
            ap2 = DKC.apply_update(proj, prop)
            diffs = sorted((kb / "conflicts").glob("kb__topics__logic.md__*.conflict.diff"))
            self.assertEqual(len(diffs), 2)
            self.assertIn(ap1["tx_id"], diffs[0].name + diffs[1].name)
            self.assertIn(ap2["tx_id"], diffs[0].name + diffs[1].name)
