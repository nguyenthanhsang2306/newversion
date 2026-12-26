"""Modular research-upgrade suite slice (see test_domain_builder_research_upgrade.py facade)."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _domain_builder_upgrade_helpers import (  # noqa: E402
    BKI, C, DKC, EVALS_DIR, IW, LAUNCHER, ROOT, SCRIPTS_DIR, SKILL_DIR, VGS, VS,
    _git, _imp, _init_git_repo, _make_mixed_pdf, _make_skill, _make_v2_source, _run_ps,
)

class _R2GateMethodsPart1Mixin:
    def test_r2_gate01_reparse_ancestor_refuses_exclude_and_lock(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "reparse_gate"
            _init_git_repo(proj)
            with patch.object(C, "has_reparse_ancestor", return_value=True):
                ins = GP.inspect_git_privacy(proj)
                self.assertEqual(ins["status"], "GIT_ERROR")
                self.assertFalse(ins["safe_to_write_kb"])
                app = GP.apply_git_exclude(proj)
                self.assertEqual(app["status"], "GIT_ERROR")
                self.assertFalse(app["modified"])
                with self.assertRaises(RuntimeError):
                    GP.assert_kb_write_allowed(proj)

    def test_r2_gate02_descendant_negation_nonzero_check_ignore_and_ps_negation(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "neg_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / ".gitignore").write_text("!.domain-kb/\n!.domain-kb/state.json\n", encoding="utf-8")
            ins = GP.inspect_git_privacy(proj)
            self.assertEqual(ins["status"], "NEGATED_BY_GITIGNORE")
            self.assertFalse(ins["safe_to_write_kb"])

            # Mock git check-ignore returning error rc=128 -> must fail closed as GIT_ERROR
            real_run = subprocess.run
            def fake_run(cmd, *a, **kw):
                if isinstance(cmd, list) and "check-ignore" in cmd:
                    return subprocess.CompletedProcess(cmd, 128, b"", b"fatal: check-ignore failure")
                return real_run(cmd, *a, **kw)
            with patch.object(subprocess, "run", side_effect=fake_run):
                ins_err = GP.inspect_git_privacy(proj)
                self.assertEqual(ins_err["status"], "GIT_ERROR")
                self.assertFalse(ins_err["safe_to_write_kb"])

            ps_res = _run_ps(["-File", str(LAUNCHER), "-Skill", "domain-skill-builder", "-Target", str(proj), "-Force", "-SkipLanguagePolicy", "-WarningAction", "Continue"])
            self.assertEqual(ps_res.returncode, 0, ps_res.stderr)
            self.assertIn("NEGATED_BY_GITIGNORE", ps_res.stdout + ps_res.stderr)

    def test_r2_gate03_tracked_or_staged_kb_blocks_all_write_paths(self) -> None:
        RP = _imp("research_planner")
        ED = _imp("extract_document")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "tracked_gate"
            _init_git_repo(proj)
            (proj / "seed.md").write_text("seed\n", encoding="utf-8")
            _git(proj, "add", "seed.md")
            _git(proj, "commit", "-m", "seed")

            (proj / ".domain-kb" / "topics").mkdir(parents=True)
            (proj / ".domain-kb" / "topics" / "secret.md").write_text("secret\n", encoding="utf-8")
            _git(proj, "add", ".domain-kb/topics/secret.md")  # Staged private KB!

            with self.assertRaises(RuntimeError) as ctx_rb:
                DKC.rollback_tx(proj, "20261223T000000-deadbeef")
            self.assertIn("TRACKED_PRIVATE_KNOWLEDGE", str(ctx_rb.exception))
            with self.assertRaises(RuntimeError) as ctx_rec:
                DKC.recover_interrupted(proj)
            self.assertIn("TRACKED_PRIVATE_KNOWLEDGE", str(ctx_rec.exception))
            with self.assertRaises(RuntimeError) as ctx_rp:
                RP.init_plan(proj, depth="QUICK", modes=["A"], core_topics=["logic"])
            self.assertIn("TRACKED_PRIVATE_KNOWLEDGE", str(ctx_rp.exception))
            doc = proj / "doc.md"
            doc.write_text("# Doc\nHello\n", encoding="utf-8")
            rc = ED.main(["--file", str(doc), "--project-root", str(proj), "--output", ".domain-kb/extracts/doc.json"])
            self.assertEqual(rc, 2)
            self.assertFalse((proj / ".domain-kb" / "extracts" / "doc.json").exists())

    def test_r2_gate04_secret_redaction_across_index_sqlite_extract_and_git_diag(self) -> None:
        ED = _imp("extract_document")
        GP = _imp("git_privacy")
        import sqlite3
        sentinel = "sk-proj-TestSentinel1234567890abcdef"
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "redact_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            topics = proj / ".domain-kb" / "topics"
            topics.mkdir(parents=True)
            md = topics / "leak.md"
            md.write_text(f"# Intro token={sentinel}\nBody uses OpenAI key {sentinel} safely.\n", encoding="utf-8")
            ex = ED.extract_document(md, project_root=proj)
            self.assertNotIn(sentinel, json.dumps(ex))

            # PDF heading + TOC redaction
            import fitz
            pdf = proj / "sec.pdf"
            pdoc = fitz.open()
            pg = pdoc.new_page()
            pg.insert_text((72, 72), ("Engineering note referencing token " + sentinel + " inside text body. ") * 3)
            pdoc.set_toc([[1, f"Chapter {sentinel}", 1]])
            pdoc.save(str(pdf))
            pdoc.close()
            ex_pdf = ED.extract_document(pdf, project_root=proj)
            self.assertNotIn(sentinel, json.dumps(ex_pdf))

            BKI.build_index(proj)
            idx_txt = (proj / ".domain-kb" / "index.json").read_text(encoding="utf-8")
            self.assertNotIn(sentinel, idx_txt)
            conn = sqlite3.connect(str(proj / ".domain-kb" / "kb.sqlite"))
            try:
                rows_txt = str(conn.execute("SELECT section_title, body, body_ascii, identifiers, source_ids FROM chunks").fetchall())
                self.assertNotIn(sentinel, rows_txt)
            finally:
                conn.close()

            real_run = subprocess.run
            def fake_run_err(cmd, *a, **kw):
                if isinstance(cmd, list) and "check-ignore" in cmd:
                    return subprocess.CompletedProcess(cmd, 128, b"", f"fatal: Authorization: Bearer {sentinel}".encode("utf-8"))
                return real_run(cmd, *a, **kw)
            with patch.object(subprocess, "run", side_effect=fake_run_err):
                ins = GP.inspect_git_privacy(proj)
                self.assertNotIn(sentinel, json.dumps(ins))

    def test_r2_gate05_contradictory_source_records_and_unsupported_schema_fail(self) -> None:
        E = _imp("_evidence")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            doc = proj / "ref.md"
            doc.write_text("# Ref\nDetails.\n", encoding="utf-8")
            h = C.sha256_file(doc)
            base_s = _make_v2_source("SRC-01", local_path="ref.md", content_hash=h)

            cases = [
                {**base_s, "machine_extraction_status": "NOT_READ", "extraction_status": "READ_FULL"},
                {**base_s, "extraction_status": "ABSTRACT_READ", "semantic_review_status": "REVIEWED", "machine_extraction_status": "ABSTRACT_READ"},
                {**base_s, "pages_read": [], "total_pages": 34},
                {**base_s, "semantic_review_status": "LEGACY_UNSPECIFIED"},
                {**base_s, "access_status": "FULL_TEXT_UNAVAILABLE", "extraction_status": "READ_FULL"},
            ]
            for idx, bad_src in enumerate(cases):
                res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [bad_src]}, project_root=proj)
                elig = res["eligibility_by_id"].get("SRC-01", {})
                self.assertTrue(
                    not res["valid"] or not elig.get("substantive_eligible", False),
                    f"Contradictory case {idx} unexpectedly passed as substantive: res={res}",
                )
            bad_schema = E.validate_source_registry_data({"schema_version": "3.0.0", "sources": [base_s]}, project_root=proj)
            self.assertFalse(bad_schema["valid"])

    def test_r2_gate06_claim_evidence_locations_ungrounded_nonfact_and_enum(self) -> None:
        E = _imp("_evidence")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            pdf_f = proj / "ref.pdf"
            pdf_f.write_bytes(b"%PDF-1.4 mock")
            h = C.sha256_file(pdf_f)
            src = _make_v2_source("SRC-01", local_path="ref.pdf", content_hash=h, pages_read=[1, 2], total_pages=10)
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [src]}, project_root=proj)

            bad_fact_claims = [
                {"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "No loc.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "support_level": "DIRECTLY_SUPPORTED"}]},
                {"claim_id": "CLM-2", "claim_category": "METHOD_DETAIL", "claim_text": "Null loc.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": None, "support_level": "DIRECTLY_SUPPORTED"}]},
                {"claim_id": "CLM-3", "claim_category": "METHOD_DETAIL", "claim_text": "OOB page.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": {"page": 99999}, "support_level": "DIRECTLY_SUPPORTED"}]},
                {"claim_id": "CLM-4", "claim_category": "METHOD_DETAIL", "claim_text": "Unread page.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": {"page": 5}, "support_level": "DIRECTLY_SUPPORTED"}]},
                {"claim_id": "CLM-5", "claim_category": "METHOD_DETAIL", "claim_text": "Bad enum.", "claim_type": "VERIFIED_FACTZ", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": {"page": 1}, "support_level": "DIRECTLY_SUPPORTED"}]},
            ]
            for clm in bad_fact_claims:
                cr = E.validate_claims_data({"schema_version": "1.0.0", "claims": [clm]}, reg_res["sources_by_id"], reg_res["eligibility_by_id"], reg_res["work_groups"], kb_dir=proj)
                self.assertFalse(cr["valid"], f"Expected claim rejection for {clm['claim_id']}: {cr}")

            # HYPOTHESIS with 0 evidence sets UNGROUNDED_NONFACT -> readiness capped (NOT READY)
            hyp_cr = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-H", "claim_category": "METHOD_DETAIL", "claim_text": "Unchecked guess.", "claim_type": "HYPOTHESIS", "evidence": []}]},
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
                kb_dir=proj,
            )
            dims, readiness = E.evaluate_dimensions_and_readiness(reg_res, hyp_cr)
            self.assertEqual(hyp_cr["claims_summary"][0]["claim_status"], "UNGROUNDED_NONFACT")
            self.assertEqual(dims["claim_grounding"], "INSUFFICIENT")
            self.assertNotEqual(readiness, "READY")

    def test_r2_gate07_tx_write_ahead_journal_crash_and_live_edit_conflict(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "tx_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            tpath = kb / "topics" / "logic.md"
            tpath.write_text("# Logic v1\nOriginal verified note.\n", encoding="utf-8")
            DKC.take_snapshot(proj)
            prop = proj / "proposed"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "logic.md").write_text("# Logic v2\nUpdated verified note.\n", encoding="utf-8")

            res1 = DKC.apply_update(proj, prop)
            tx1 = res1["tx_id"]
            jp1 = kb / "backups" / tx1 / "journal.json"
            j1 = json.loads(jp1.read_text(encoding="utf-8"))
            self.assertIn("topics/logic.md", j1.get("kb_written_hashes", {}))
            # Simulate crash during swapping phase while live content matches intended post-write hash
            j1["phase"] = "swapping"
            jp1.write_text(json.dumps(j1), encoding="utf-8")
            pend = DKC.inspect_pending_tx(proj)
            self.assertEqual(pend["pending"][0]["tx_id"], tx1)
            rec1 = DKC.recover_interrupted(proj)
            self.assertEqual(rec1["status"], "RECOVERED")
            self.assertIn("Original verified note.", tpath.read_text(encoding="utf-8"))

            # Now simulate concurrent live edit during swapping crash -> recovery_incomplete (no clobber)
            res2 = DKC.apply_update(proj, prop)
            tx2 = res2["tx_id"]
            jp2 = kb / "backups" / tx2 / "journal.json"
            j2 = json.loads(jp2.read_text(encoding="utf-8"))
            j2["phase"] = "swapping"
            jp2.write_text(json.dumps(j2), encoding="utf-8")
            tpath.write_text("# Logic v3 USER LIVE EDIT\nDo not clobber.\n", encoding="utf-8")
            rec2 = DKC.recover_interrupted(proj)
            self.assertEqual(rec2["status"], "RECOVERY_INCOMPLETE")
            self.assertTrue(rec2["recovery_incomplete"])
            self.assertIn("USER LIVE EDIT", tpath.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(jp2.read_text(encoding="utf-8"))["phase"], "recovery_incomplete")
