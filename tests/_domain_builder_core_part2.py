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

class TestFTS5SecurityInstallerAndEvalLock(unittest.TestCase):
    def test_fts5_adversarial_queries_and_user_notes_preserved(self) -> None:
        if not BKI.fts5_available():
            raise unittest.SkipTest("SQLite FTS5 unavailable in this Python build")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "fts5_proj"
            topics = proj / ".domain-kb" / "topics"
            topics.mkdir(parents=True)
            (topics / "embedded.md").write_text(
                "# Mạch điện tử ESP32-S3\nThiết kế LCD_CAM DVP dùng C++ trên ESP32-S3.\n",
                encoding="utf-8",
            )
            (topics / "pure_c.md").write_text("# Pure C Guide\nOnly bare C programming here.\n", encoding="utf-8")
            idx_md = proj / ".domain-kb" / "index.md"
            idx_md.write_text("<!-- USER-NOTES:START -->\nKeep my manual note!\n<!-- USER-NOTES:END -->\n", encoding="utf-8")

            b = BKI.build_index(proj)
            self.assertEqual(b["backend"], "sqlite-fts5")
            self.assertEqual(b["sqlite_chunks"], b["chunk_count"])
            self.assertEqual(b["fts_integrity"], "OK")
            self.assertIn("Keep my manual note!", idx_md.read_text(encoding="utf-8"))

            r_esp = BKI.search_index(proj, "ESP32-S3")
            self.assertEqual(r_esp["count"], 1)
            self.assertEqual(r_esp["results"][0]["match_mode"], "exact_identifier")

            r_cpp = BKI.search_index(proj, "C++")
            self.assertEqual(r_cpp["count"], 1)
            self.assertIn("embedded.md", r_cpp["results"][0]["rel_path"])

            r_vn = BKI.search_index(proj, "dien tu")
            self.assertEqual(r_vn["count"], 1)
            self.assertIn("embedded.md", r_vn["results"][0]["rel_path"])

    def test_security_containment_and_sensitive_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "sec_proj"
            proj.mkdir()
            (proj / ".env").write_text("API_KEY=SHOULD_NOT_BE_READ\n", encoding="utf-8")
            (proj / "server.pem").write_text("-----BEGIN PRIVATE KEY-----\nSECRET\n", encoding="utf-8")
            (proj / "ok.md").write_text("# Public\nSafe content.\n", encoding="utf-8")
            rep = IW.inspect_workspace(proj)
            self.assertEqual(rep["file_count"], 1)
            self.assertIn(".env", rep["skipped_sensitive_files"])
            self.assertIn("server.pem", rep["skipped_sensitive_files"])
            for bad in ("../escape.txt", "file.txt:stream", "CON", "NUL.txt", "dir/sub.../a.md"):
                with self.subTest(bad_path=bad):
                    with self.assertRaises(ValueError):
                        C.safe_resolve_within(proj, bad, allow_missing=True)

            # Anti-stub check rejects placeholders
            stub = _make_generated_skill(proj, "domain-stub-test", body_extra="Fill {{TOPIC_HERE}} for <SUBJECT>.")
            vrep = VGS.validate_project_skills(proj)
            self.assertFalse(vrep["valid"])
            self.assertTrue(any("placeholder" in e for e in vrep["results"][0]["errors"]))

    def test_standalone_copy_runs_all_scripts_without_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            standalone = root / "standalone_builder"
            shutil.copytree(SKILL_DIR, standalone)
            proj = root / "target_proj"
            (proj / "notes").mkdir(parents=True)
            doc = proj / "notes" / "syllabus.md"
            doc.write_text("# Course Syllabus\nDigital Logic Design Boolean algebra.\n", encoding="utf-8")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "logic.md").write_text("# Logic\n[VERIFIED FACT] SRC-01 Boolean algebra & K-maps.\n", encoding="utf-8")
            reg_p = kb / "source-registry.json"
            reg_p.write_text(
                json.dumps({"schema_version": "1.0.0", "sources": [_make_source("SRC-01", title="Digital Logic Design Syllabus", local_path="notes/syllabus.md", content_hash=C.sha256_file(doc), topics=["logic", "boolean"])]}),
                encoding="utf-8",
            )
            _make_generated_skill(proj, "domain-logic-tutor")

            scripts = standalone / "scripts"
            for cmd in (
                [scripts / "inspect_workspace.py", "--project-root", str(proj), "--format", "compact"],
                [scripts / "validate_sources.py", "--registry", str(reg_p), "--project-root", str(proj), "--format", "compact"],
                [scripts / "build_knowledge_index.py", "build", "--project-root", str(proj)],
                [scripts / "build_knowledge_index.py", "search", "--project-root", str(proj), "--query", "Boolean", "--format", "compact"],
                [scripts / "detect_knowledge_changes.py", "snapshot", "--project-root", str(proj)],
                [scripts / "validate_generated_skills.py", "--project-root", str(proj), "--format", "compact"],
                [scripts / "detect_knowledge_changes.py", "diff", "--project-root", str(proj), "--format", "compact"],
            ):
                proc = _run_py(cmd[0], *[str(x) for x in cmd[1:]])
                self.assertEqual(proc.returncode, 0, f"{cmd[0].name} failed: {proc.stdout}\n{proc.stderr}")

    def test_installer_preset_tiers_mixed_and_remove_safety(self) -> None:
        cases = [
            (["-Skill", "domain-skill-builder"], 1),
            (["-Preset", "domain-builder"], 2),
            (["-Preset", "domain-builder", "-IncludeSupporting"], 6),
            (["-Preset", "domain-builder", "-IncludeOptional"], 6),
            (["-Preset", "domain-builder", "-IncludeSupporting", "-IncludeOptional"], 10),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for idx, (flags, expected_count) in enumerate(cases):
                proj = root / f"tier_{idx}"
                p = _run_ps(["-File", str(LAUNCHER), *flags, "-Target", str(proj), "-SkipGitExclude"])
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                led = json.loads((proj / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
                self.assertEqual(len(led["managed_skills"]), expected_count, flags)
                pv = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj)])
                self.assertEqual(pv.returncode, 0, pv.stdout + pv.stderr)

            # Mixed: -Skill domain-skill-builder first, then -Preset domain-builder + generated skill + -Remove builder
            mix = root / "mix_proj"
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Skill", "domain-skill-builder", "-Target", str(mix), "-SkipGitExclude"]).returncode, 0)
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Preset", "domain-builder", "-Target", str(mix), "-SkipGitExclude"]).returncode, 0)
            gen = _make_generated_skill(mix, "domain-sample-tutor")
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(mix)]).returncode, 0)
            # Remove builder -> unmanaged generated skill MUST remain untouched!
            pr = _run_ps(["-File", str(LAUNCHER), "-Remove", "domain-skill-builder", "-Target", str(mix), "-SkipGitExclude"])
            self.assertEqual(pr.returncode, 0, pr.stdout + pr.stderr)
            self.assertTrue((gen / "SKILL.md").is_file())

    def test_locked_64_prompt_eval_integrity_and_zero_overlap(self) -> None:
        ev_file = EVALS_DIR / "DOMAIN_BUILDER_DISCOVERY_EVALS.json"
        sha_file = EVALS_DIR / "DOMAIN_BUILDER_DISCOVERY_EVALS.sha256"
        self.assertTrue(ev_file.is_file() and sha_file.is_file())
        actual_sha = hashlib.sha256(ev_file.read_bytes()).hexdigest().lower()
        expected_sha = sha_file.read_text(encoding="utf-8").strip().split()[0].lower()
        self.assertEqual(actual_sha, expected_sha)
        data = json.loads(ev_file.read_text(encoding="utf-8"))
        # Check exact 64 prompts, unique IDs, and unique prompt strings (R2 P3).
        self.assertEqual(data["total"], 64)
        self.assertEqual(len(data["items"]), 64)
        self.assertEqual(len({it["id"] for it in data["items"]}), 64)
        self.assertEqual(len({it["prompt"].strip().lower() for it in data["items"]}), 64)
        self.assertEqual(sum(data["breakdown"].values()), 64)

        # Check 0 overlap across ALL 5 historical eval files reading prompt, query, AND input_prompt
        seen: set[str] = set()
        for fn in (
            "eval_91_prompts_unified.json",
            "rc3_holdout_prompts.json",
            "RC3_SUPPLEMENTARY_EVALS.json",
            "RC3_LANGUAGE_POLICY_EVALS.json",
        ):
            d = json.loads((EVALS_DIR / fn).read_text(encoding="utf-8"))
            for row in d.get("items") or d.get("prompts") or []:
                for k in ("prompt", "query", "input_prompt"):
                    if isinstance(row.get(k), str):
                        seen.add(row[k].strip().lower())
        for line in (EVALS_DIR / "V5_48_prompts.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                for k in ("prompt", "query", "input_prompt"):
                    if isinstance(row.get(k), str):
                        seen.add(row[k].strip().lower())
        for it in data["items"]:
            self.assertNotIn(it["prompt"].strip().lower(), seen, it["id"])

        # Check all modes A-J and all languages represented
        modes = {it["mode"] for it in data["items"] if not it["is_negative"]}
        self.assertEqual(modes, set("ABCDEFGHIJ"))
        langs = {it["language"] for it in data["items"]}
        self.assertTrue({"vi", "en", "vi_no_diacritics", "vi_abbrev", "mixed"}.issubset(langs))


class TestCodexRound2Regressions(unittest.TestCase):
    def test_r2_01_kb_write_root_locked_and_disallowed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lock_proj"
            (proj / "src").mkdir(parents=True)
            with self.assertRaises(ValueError):
                BKI.build_index(proj, kb_rel="src")
            with self.assertRaises(ValueError):
                DKC.take_snapshot(proj, kb_rel="src")
            with self.assertRaises(ValueError):
                C.resolve_kb_dir(proj, "outside_kb")
            with self.assertRaises(ValueError):
                C.resolve_kb_dir(proj, ".domain-kb-evil")
            self.assertEqual(C.resolve_kb_dir(proj, ".domain-kb", allow_missing=True), proj / ".domain-kb")

    def test_r2_02_rollback_preflight_protects_post_commit_edits_and_removes_created_skill(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "rb_proj"
            (proj / "notes").mkdir(parents=True)
            doc = proj / "notes" / "ch1.md"
            doc.write_text("# Logic\nBoolean algebra.\n", encoding="utf-8")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "logic.md").write_text("# Logic v1\nSRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(
                json.dumps({"schema_version": "1.0.0", "sources": [_make_source("SRC-01", content_hash=C.sha256_file(doc), topics=["logic"])]}),
                encoding="utf-8",
            )
            _make_generated_skill(proj, "domain-logic-tutor")
            DKC.take_snapshot(proj, explicit_skills=["domain-logic-tutor"], adopt_new=True)

            # Propose a brand-new skill + new KB file + modified KB file
            prop = root / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# Logic v2\nSRC-01 updated.\n", encoding="utf-8")
            (prop / "kb" / "topics" / "new_topic.md").write_text("# New Topic\nSRC-01.\n", encoding="utf-8")
            (prop / "skills" / "domain-logic-lab").mkdir(parents=True)
            (prop / "skills" / "domain-logic-lab" / "SKILL.md").write_text(
                "---\nname: domain-logic-lab\ndescription: Use when doing Digital Logic lab FSM Verilog checks. Not for backend code.\n---\n\n# Lab\n## Workflow\n1. Verify SRC-01.\n",
                encoding="utf-8",
            )
            res = DKC.apply_update(proj, prop)
            tx_id = res["tx_id"]
            self.assertTrue((proj / ".agents" / "skills" / "domain-logic-lab").is_dir())
            self.assertTrue((kb / "topics" / "new_topic.md").is_file())

            # Add unrelated user file under .domain-kb/_proposed/ -> MUST survive rollback!
            keep_p = kb / "_proposed" / "draft.md"
            keep_p.parent.mkdir(parents=True, exist_ok=True)
            keep_p.write_text("KEEP DRAFT", encoding="utf-8")

            # Post-commit user edit blocks destructive rollback
            (kb / "topics" / "logic.md").write_text("# USER POST COMMIT EDIT\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                DKC.rollback_tx(proj, tx_id)
            self.assertIn("POST_COMMIT_MODIFIED", str(ctx.exception))
            self.assertEqual((kb / "topics" / "logic.md").read_text(encoding="utf-8"), "# USER POST COMMIT EDIT\n")

            # Restore live text to after-state -> rollback succeeds, removes ONLY created skill & created KB file, keeps draft.md!
            (kb / "topics" / "logic.md").write_text("# Logic v2\nSRC-01 updated.\n", encoding="utf-8")
            rb = DKC.rollback_tx(proj, tx_id)
            self.assertEqual(rb["status"], "ROLLED_BACK")
            self.assertIn("domain-logic-lab", rb["removed_created_skills"])
            self.assertFalse((proj / ".agents" / "skills" / "domain-logic-lab").exists())
            self.assertFalse((kb / "topics" / "new_topic.md").exists())
            self.assertIn("v1", (kb / "topics" / "logic.md").read_text(encoding="utf-8"))
            self.assertEqual(keep_p.read_text(encoding="utf-8"), "KEEP DRAFT")

    def test_r2_03_to_r2_05_adopt_new_drift_block_kb_three_way_and_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "state_proj"
            (proj / ".domain-kb" / "topics").mkdir(parents=True)
            (proj / ".domain-kb" / "topics" / "a.md").write_text("# A v1\n", encoding="utf-8")
            _make_generated_skill(proj, "domain-my-skill", with_meta=False)

            # R2-03: snapshot refuses claiming unmanaged skill without --adopt-new
            with self.assertRaises(ValueError) as ctx:
                DKC.take_snapshot(proj, explicit_skills=["domain-my-skill"], adopt_new=False)
            self.assertIn("--adopt-new", str(ctx.exception))
            snap = DKC.take_snapshot(proj, explicit_skills=["domain-my-skill"], adopt_new=True)
            self.assertEqual(snap["generated_skills"], ["domain-my-skill"])

            # R2-04: KB three-way preservation preserves user-edited KB note & emits unique conflict diff
            (proj / ".domain-kb" / "topics" / "a.md").write_text("# USER KB EDIT\n", encoding="utf-8")
            d_only_kb = DKC.diff_changes(proj)
            self.assertTrue(d_only_kb["has_changes"])  # R2-15
            self.assertEqual(d_only_kb["kb_files"]["topics/a.md"], "USER_MODIFIED_PRESERVE")
            prop = root / "prop_kb"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "a.md").write_text("# PROP KB v2\n", encoding="utf-8")
            ap = DKC.apply_update(proj, prop)
            self.assertIn(".domain-kb/topics/a.md", ap["conflicts"])
            self.assertEqual((proj / ".domain-kb" / "topics" / "a.md").read_text(encoding="utf-8"), "# USER KB EDIT\n")
            self.assertTrue(list((proj / ".domain-kb" / "conflicts").glob("kb__topics__a.md__*.conflict.diff")))

            # R2-05: pending tx & lockfile block mutations
            lock_p = proj / ".domain-kb" / ".tx.lock"
            lock_p.write_text("busy", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                DKC.create_backup(proj)
            lock_p.unlink()

            # R2-03: generation drift blocks apply_update
            mp = proj / ".agents" / "skills" / "domain-my-skill" / C.BUILDER_META_FILENAME
            m = json.loads(mp.read_text(encoding="utf-8"))
            m["generation_id"] = "20200101T000000-deadbeef"
            mp.write_text(json.dumps(m), encoding="utf-8")
            with self.assertRaises(ValueError) as dctx:
                DKC.apply_update(proj, prop)
            self.assertIn("DRIFT_GENERATION_ID", str(dctx.exception))

    def test_r2_06_r2_07_r2_14_r2_16_fts5_redaction_stale_cleanup_and_maps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "idx_proj"
            topics = proj / ".domain-kb" / "topics"
            topics.mkdir(parents=True)
            (topics / "sec.md").write_text('# Setup\napi_key="sk-proj-TOPSECRETVALUE1234567890"\nSafe ESP32-S3 note.\n', encoding="utf-8")
            idx_md = proj / ".domain-kb" / "index.md"
            idx_md.write_text(
                "<!-- DOMAIN-MAPS:START -->\n## Custom Map\nA -> B\n<!-- DOMAIN-MAPS:END -->\n"
                "<!-- USER-NOTES:START -->\nKeep note!\n<!-- USER-NOTES:END -->\n",
                encoding="utf-8",
            )
            b = BKI.build_index(proj)
            self.assertEqual(b["fts_integrity"], "OK")
            idx_json_raw = (proj / ".domain-kb" / "index.json").read_text(encoding="utf-8")
            self.assertNotIn("TOPSECRETVALUE1234567890", idx_json_raw)
            self.assertNotIn("topsecretvalue1234567890", idx_json_raw)
            idx_after = idx_md.read_text(encoding="utf-8")
            self.assertIn("## Custom Map", idx_after)
            self.assertIn("Keep note!", idx_after)

            # Fallback build removes stale kb.sqlite (R2-14)
            self.assertTrue((proj / ".domain-kb" / "kb.sqlite").is_file())
            BKI.build_index(proj, force_fallback=True)
            self.assertFalse((proj / ".domain-kb" / "kb.sqlite").exists())

    def test_r2_08_r2_09_r2_11_r2_12_r2_13_validators(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "val_proj"
            (proj / "notes").mkdir(parents=True)
            doc = proj / "notes" / "ch1.md"
            doc.write_text("# Logic\n", encoding="utf-8")
            kb = proj / ".domain-kb"
            kb.mkdir()
            reg_p = kb / "source-registry.json"
            reg_p.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "sources": [
                            _make_source("SRC-01", title="Digital Logic Notes", extraction="METADATA_ONLY", content_hash="", topics=["logic"]),
                            _make_source("SRC-02", status="CONFLICTING", source_type="OFFICIAL_DOCUMENTATION", local_path="", url="https://docs.espressif.com/v5", limitations="v4 vs v5", conflict_with=[]),
                        ],
                    }
                ),
                encoding="utf-8",
            )
            # R2-13: CLI works WITHOUT --project-root (no NameError: os)
            proc = _run_py(SCRIPTS_DIR / "validate_sources.py", "--registry", str(reg_p), "--format", "compact")
            self.assertEqual(proc.returncode, 1, proc.stderr)  # validation errors, NOT exit 2 crash!
            self.assertIn("LOCAL_VERIFIED requires 64-hex content_hash", proc.stdout)
            self.assertIn("READ_FULL or READ_PARTIAL", proc.stdout)
            self.assertIn("non-empty conflict_with", proc.stdout)

            # R2-08: missing requested skill fails closed
            v_miss = VGS.validate_project_skills(proj, skill_filter="does-not-exist")
            self.assertFalse(v_miss["valid"])
            self.assertIn("not found", v_miss["results"][0]["errors"][0])

            # R2-11: empty body / missing workflow / missing citation rejected
            sd = proj / ".agents" / "skills" / "domain-empty-test"
            sd.mkdir(parents=True)
            (sd / "SKILL.md").write_text(
                "---\nname: domain-empty-test\ndescription: Use when testing empty Digital Logic skill body. Not for real projects.\n---\n\nShort.\n",
                encoding="utf-8",
            )
            v_emp = VGS.validate_project_skills(proj, skill_filter="domain-empty-test")
            self.assertFalse(v_emp["valid"])
            errs = "\n".join(v_emp["results"][0]["errors"])
            self.assertIn("too short", errs)
            self.assertIn("workflow", errs)
            self.assertIn("Missing verified citation", errs)

            # R2-11: strict YAML rejects unquoted colon-space
            with self.assertRaises(ValueError):
                C.parse_skill_frontmatter("---\nname: bad\ndescription: foo: bar baz\n---\nBody\n")

            # R2-12: reference-style broken link caught
            (sd / "SKILL.md").write_text(
                "---\nname: domain-empty-test\ndescription: Use when testing Digital Logic reference links. Not for backend code.\n---\n\n"
                "# Test\n## Workflow\n1. Inspect Digital Logic notes citing SRC-01 and see [ref][missing_ref].\n"
                + ("x" * 160) + "\n\n[missing_ref]: ./references/nope.md\n",
                encoding="utf-8",
            )
            v_ref = VGS.validate_project_skills(proj, skill_filter="domain-empty-test")
            self.assertFalse(v_ref["valid"])
            self.assertTrue(any("nope.md" in e for e in v_ref["results"][0]["errors"]))

            # R2-17: strict ledger reader rejects missing project_path / malformed rows
            led = proj / ".agents" / "installed-skills.json"
            led.write_text(json.dumps({"schema_version": "5.0.0", "managed_skills": [123]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                C.read_installed_skills_ledger(proj)
