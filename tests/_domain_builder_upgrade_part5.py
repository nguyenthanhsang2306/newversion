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

class TestCodexRound3RemediationGates(unittest.TestCase):
    def test_r3_gate01_rejected_work_and_policy_assumption_cannot_satisfy_deep(self) -> None:
        E = _imp("_evidence")
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_deep_work"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            f1 = proj / "docs" / "w1.md"
            f2 = proj / "docs" / "w2.md"
            f1.write_text("# Same Work A\nDetails.\n", encoding="utf-8")
            f2.write_text("# Same Work B\nMirror.\n", encoding="utf-8")
            h1, h2 = C.sha256_file(f1), C.sha256_file(f2)

            s1 = _make_v2_source("SRC-01", local_path="docs/w1.md", content_hash=h1, canonical_work_id="work-same")
            s2 = _make_v2_source("SRC-02", local_path="docs/w2.md", content_hash=h2, canonical_work_id="work-same")
            s_rej = _make_v2_source(
                "SRC-REJ",
                local_path="",
                url="https://arxiv.org/abs/2401.99999",
                verification_status="REJECTED",
                canonical_work_id="work-other-rejected",
                limitations="Rejected off-topic work.",
            )
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s1, s2, s_rej]}, project_root=proj)
            self.assertEqual(reg_res["independent_work_count"], 1)

            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] Claim backed by SRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2, s_rej]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_text": "Grounded.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "CLM-POL", "claim_category": "OVERVIEW", "claim_text": "Internal style rule.", "claim_type": "PROJECT_POLICY", "evidence": []},
                            {"claim_id": "CLM-ASM", "claim_category": "OVERVIEW", "claim_text": "Refuted guess.", "claim_type": "ASSUMPTION", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "CONTRADICTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            c_res = E.validate_claims_data(json.loads((kb / "claims.json").read_text(encoding="utf-8")), reg_res["sources_by_id"], reg_res["eligibility_by_id"], reg_res["work_groups"], kb_dir=kb)
            self.assertEqual(c_res["supported_substantive_claim_count"], 1)
            by_cid = {c["claim_id"]: c for c in c_res["claims_summary"]}
            self.assertEqual(by_cid["CLM-POL"]["claim_status"], "POLICY_RECORDED")
            self.assertEqual(by_cid["CLM-ASM"]["claim_status"], "UNGROUNDED_NONFACT")

            RP.init_plan(proj, depth="DEEP", modes=["C"], core_topics=["logic"], research_questions=["RQ1", "RQ2"], core_source_ids=["SRC-01", "SRC-02"])
            RP.record_progress(proj, completed_unit="RQ1", sources_delta=2, pages_delta=4)
            RP.record_progress(proj, completed_unit="RQ2")
            comp = RP.validate_depth_completion(proj)
            self.assertFalse(comp["ready"])
            self.assertNotEqual(comp["completion_status"], "DEEP_COMPLETE")

    def test_r3_gate02_partial_core_pdf_weakest_link_bypasses_and_bad_locators(self) -> None:
        E = _imp("_evidence")
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_weakest"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            p1, p2 = proj / "docs" / "p1.pdf", proj / "docs" / "p2.pdf"
            p1.write_bytes(b"%PDF-1.4 one")
            p2.write_bytes(b"%PDF-1.4 two")
            h1, h2 = C.sha256_file(p1), C.sha256_file(p2)

            s_na = _make_v2_source("SRC-01", local_path="docs/p1.pdf", content_hash=h1, pages_read=[1, 2], total_pages=34)
            s_na["machine_extraction_status"] = "NOT_APPLICABLE"
            self.assertFalse(E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_na]}, project_root=proj)["valid"])

            s_z = _make_v2_source("SRC-01", local_path="docs/p1.pdf", content_hash=h1, pages_read=[], total_pages=0)
            self.assertFalse(E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_z]}, project_root=proj)["valid"])

            s_pe = _make_v2_source("SRC-01", local_path="docs/p1.pdf", content_hash=h1, extraction_status="READ_PARTIAL", semantic_review_status="PARTIALLY_REVIEWED", pages_read=[], total_pages=34)
            r_pe = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_pe]}, project_root=proj)
            self.assertFalse(r_pe["eligibility_by_id"]["SRC-01"]["substantive_eligible"])

            # Valid partial (1 of 34 pages) MUST block DEEP_COMPLETE on core paginated PDF
            s_part = _make_v2_source("SRC-01", local_path="docs/p1.pdf", content_hash=h1, extraction_status="READ_FULL", pages_read=[1], total_pages=34)
            s_full = _make_v2_source("SRC-02", local_path="docs/p2.pdf", content_hash=h2, pages_read=[1, 2], total_pages=2)
            reg_ok = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_part, s_full]}, project_root=proj)
            for bad_loc in ("pp. 1, 9999", "pages 1, 99-101", "p. -5", {"section": []}):
                cr = E.validate_claims_data(
                    {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Loc.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": bad_loc, "support_level": "DIRECTLY_SUPPORTED"}]}]},
                    reg_ok["sources_by_id"],
                    reg_ok["eligibility_by_id"],
                    reg_ok["work_groups"],
                )
                self.assertFalse(cr["valid"], f"Expected invalid locator rejection for {bad_loc!r}: {cr}")

            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01 SRC-02.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_part, s_full]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Pg1.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="DEEP", modes=["C"], core_topics=["logic"], research_questions=["RQ1"], core_source_ids=["SRC-01", "SRC-02"])
            RP.record_progress(proj, completed_unit="RQ1", sources_delta=2, pages_delta=3)
            comp = RP.validate_depth_completion(proj)
            self.assertFalse(comp["ready"])
            self.assertTrue(any("FULL_REVIEWED" in b for b in comp["blockers"]), comp["blockers"])

    def test_r3_gate03_upgrade_abort_preserves_checkpoint_and_invalidation_persists(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_inv"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            f1 = proj / "docs" / "paper.md"
            f1.write_text("# Paper v1\nMethod.\n", encoding="utf-8")
            h1 = C.sha256_file(f1)
            s1 = _make_v2_source("SRC-01", local_path="docs/paper.md", content_hash=h1)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Fact.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="QUICK", modes=["C"], core_topics=["cl"], research_questions=["RQ1"], core_source_ids=["SRC-01"])
            RP.record_progress(proj, completed_unit="RQ1", sources_delta=1, pages_delta=4)

            # Corrupt registry -> UPGRADE_BLOCKED must preserve QUICK checkpoint untouched!
            raw_reg = (kb / "source-registry.json").read_text(encoding="utf-8")
            (kb / "source-registry.json").write_text("{broken", encoding="utf-8")
            blk = RP.upgrade_depth(proj, target_depth="DEEP")
            self.assertEqual(blk["status"], "UPGRADE_BLOCKED")
            _, st_after_blk = RP._load_research_state(proj)
            self.assertEqual(st_after_blk["requested_depth"], "QUICK")
            (kb / "source-registry.json").write_text(raw_reg, encoding="utf-8")

            # Mutate file -> upgrade records invalidation, subsequent unreviewed record_progress STILL blocks completion!
            f1.write_text("# Paper v2\nChanged.\n", encoding="utf-8")
            up = RP.upgrade_depth(proj, target_depth="DEEP")
            self.assertIn("SRC-01", up["invalidated_sources"])
            RP.record_progress(proj, runtime_delta_sec=1.0)
            comp_bad = RP.validate_depth_completion(proj)
            self.assertFalse(comp_bad["ready"])
            self.assertTrue(any("invalidated" in b.lower() or "content_hash mismatch" in b for b in comp_bad["blockers"]), comp_bad["blockers"])

            # Cleanly re-hash & re-validate -> clears invalidation on next record_progress
            h2 = C.sha256_file(f1)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [_make_v2_source("SRC-01", local_path="docs/paper.md", content_hash=h2)]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Fact.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h2, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            RP.record_progress(proj, runtime_delta_sec=1.0)
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "DEEP_COMPLETE")

    def test_r3_gate04_budget_reconciliation_expected_gen_cli_and_stale_locks(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_budget_lock"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            pdf = proj / "docs" / "doc.pdf"
            pdf.write_bytes(b"%PDF-1.4")
            h = C.sha256_file(pdf)
            s = _make_v2_source("SRC-01", local_path="docs/doc.pdf", content_hash=h, pages_read=list(range(1, 35)), total_pages=34)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Pg1.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["logic"], research_questions=["RQ1"], core_source_ids=["SRC-01"])
            RP.record_progress(proj, completed_unit="RQ1", sources_delta=1, pages_delta=5)
            comp_unrec = RP.validate_depth_completion(proj)
            self.assertFalse(comp_unrec["ready"])
            self.assertTrue(any("accounted_pages" in b for b in comp_unrec["blockers"]), comp_unrec["blockers"])

            # Dead PID lockfiles in .research-state.lock and .index.lock must auto-reclaim
            (kb / ".research-state.lock").write_text(json.dumps({"pid": 999999, "created_utc": "2020-01-01T00:00:00Z"}), encoding="utf-8")
            (kb / ".index.lock").write_text(json.dumps({"pid": 999999, "created_utc": "2020-01-01T00:00:00Z"}), encoding="utf-8")
            BKI.build_index(proj)
            # Wrong --expected-generation via CLI fails closed
            rc_gen = RP.main(["record-progress", "--project-root", str(proj), "--expected-generation", "999", "--pages-delta", "1"])
            self.assertEqual(rc_gen, 2)
            # Correct --expected-generation succeeds and reconciles pages cleanly
            _, st_now = RP._load_research_state(proj)
            rc_ok = RP.main(["record-progress", "--project-root", str(proj), "--expected-generation", str(st_now["checkpoint_generation"]), "--reconcile-registry"])
            self.assertEqual(rc_ok, 0)
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "STANDARD_COMPLETE")

    def test_r3_gate05_citation_entity_gate_source_id_alnum_and_fetch_digest(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_cit_ent"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            s_coda = _make_v2_source("SRC-12B", title="CODA-Prompt Repo", source_type="MAINTAINER_REFERENCE", local_path="", url="https://github.com/GT-RIPL/CODA-Prompt", verification_status="ONLINE_VERIFIED", topics=["coda"])
            s_inf = _make_v2_source("SRC-PAPER", title="InfLoRA Paper", source_type="PEER_REVIEWED", local_path="", url="https://arxiv.org/abs/2404.00228", doi="10.48550/arXiv.2404.00228", verification_status="ONLINE_VERIFIED", topics=["peft", "continual learning", "inflora"])
            s_doc = _make_v2_source("DOC_23", title="Prompting Notes", source_type="MAINTAINER_REFERENCE", local_path="", url="https://example.edu/prompting", verification_status="ONLINE_VERIFIED", topics=["prompting"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_coda, s_inf, s_doc]}), encoding="utf-8")
            (kb / "topics" / "methods.md").write_text(
                "# PEFT Continual Learning (`SRC-12B`, `DOC_23`)\n"
                "[VERIFIED FACT] CODA-Prompt Gram-Schmidt init (`SRC-12B`) and prompting baseline (`DOC_23`).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            idx_data = json.loads((kb / "index.json").read_text(encoding="utf-8"))
            method_chunk = next(c for c in idx_data["chunks"] if c["rel_path"] == "topics/methods.md")
            self.assertIn("SRC-12B", method_chunk["source_ids"])
            self.assertIn("DOC_23", method_chunk["source_ids"])
            self.assertNotEqual(method_chunk["evidence_posture"], "UNVERIFIED")

            for fb in (False, True):
                for bad_q in ("DOI of nonexistent prompting", "DOI of fakeXYZ PEFT", "DOI missingXYZ continual"):
                    res = BKI.search_index(proj, bad_q, limit=1, force_fallback=fb)
                    self.assertEqual(res["answerability"], "INSUFFICIENT_KNOWLEDGE", f"fb={fb}, q={bad_q}: {res}")
                good = BKI.search_index(proj, "DOI của InfLoRA là gì?", limit=1, force_fallback=fb)
                self.assertEqual(good["answerability"], "ANSWERABLE")
                self.assertIn("SRC-PAPER", good["results"][0]["source_ids"])

            # fetch_chunk with empty content_sha256 & no expected_sha256 must NOT claim body_sha256_verified=True
            idx_data["chunks"][0]["content_sha256"] = ""
            (kb / "index.json").write_text(json.dumps(idx_data), encoding="utf-8")
            f_unhashed = BKI.fetch_chunk(proj, idx_data["chunks"][0]["chunk_id"])
            self.assertFalse(f_unhashed["body_sha256_verified"])

    def test_r3_gate06_tx_created_skill_file_recovery_incomplete_exit_and_locks(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_tx_rec"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "l.md").write_text("# Logic\nSafe.\n", encoding="utf-8")
            sd = _make_skill(proj, "domain-logic-tutor")
            DKC.take_snapshot(proj, explicit_skills=["domain-logic-tutor"], adopt_new=True)

            # Propose adding a NEW file extra.md inside existing skill
            prop = proj / "prop"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "l.md").write_text("# Logic\nUpdated.\n", encoding="utf-8")
            (prop / "skills" / "domain-logic-tutor").mkdir(parents=True)
            (prop / "skills" / "domain-logic-tutor" / "extra.md").write_text("# New helper\nBody.\n", encoding="utf-8")

            res = DKC.apply_update(proj, prop)
            tx1 = res["tx_id"]
            self.assertTrue((sd / "extra.md").is_file())
            jp1 = kb / "backups" / tx1 / "journal.json"
            j1 = json.loads(jp1.read_text(encoding="utf-8"))
            j1["phase"] = "swapping"
            jp1.write_text(json.dumps(j1), encoding="utf-8")
            rec1 = DKC.recover_interrupted(proj)
            self.assertEqual(rec1["status"], "ROLLED_BACK" if rec1["status"] == "ROLLED_BACK" else "RECOVERED")
            self.assertFalse((sd / "extra.md").exists(), "Created file inside existing skill was left behind by swapping recovery!")

            # Live concurrent edit to newly created skill file during swapping -> RECOVERY_INCOMPLETE + nonzero CLI exit
            res2 = DKC.apply_update(proj, prop)
            tx2 = res2["tx_id"]
            jp2 = kb / "backups" / tx2 / "journal.json"
            j2 = json.loads(jp2.read_text(encoding="utf-8"))
            j2["phase"] = "swapping"
            jp2.write_text(json.dumps(j2), encoding="utf-8")
            (sd / "extra.md").write_text("# User modified extra\nPreserve.\n", encoding="utf-8")
            rc_inc = DKC.main(["recover", "--project-root", str(proj)])
            self.assertEqual(rc_inc, 1)
            self.assertIn("Preserve.", (sd / "extra.md").read_text(encoding="utf-8"))

    def test_r3_gate07_sid_redaction_ed_abstract_xlsx_and_nested_kb(self) -> None:
        ED = _imp("extract_document")
        GP = _imp("git_privacy")
        sid_str = "S-1-5-21-1234567890-987654321-111111111-1001"
        err_sample = f"fatal: detected dubious ownership in repository: owned by: DOMAIN\\someone ({sid_str}), but the current user is: TEST\\me"
        red = C.redact_sensitive_text(err_sample)
        self.assertNotIn(sid_str, red)
        self.assertNotIn("someone", red)
        self.assertIn("[REDACTED_OWNER]", red)
        self.assertEqual(C.redact_sensitive_text(f"token sid={sid_str}"), "token sid=[REDACTED_SID]")

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r3_ed_vgs"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)

            # Truncated full mode omits unprinted headings; abstract mode respects max_chars & sets truncated=True
            md = proj / "long.md"
            md.write_text("# HeadingOne\n" + ("word " * 120) + "\n## HeadingUnseen\nLater section.\n", encoding="utf-8")
            ex_f = ED.extract_document(md, project_root=proj, mode="full", max_chars=250)
            self.assertTrue(ex_f["truncated"])
            self.assertNotIn("HeadingUnseen", ex_f["sections_read"])

            abs_md = proj / "abs.md"
            abs_md.write_text("# Paper\nAbstract: " + ("detail " * 200) + "\nIntroduction: later.\n", encoding="utf-8")
            ex_a = ED.extract_document(abs_md, project_root=proj, mode="abstract", max_chars=120)
            self.assertLessEqual(len(ex_a["text"]), 120)
            self.assertTrue(ex_a["truncated"])

            # Oversized sharedStrings.xml flags unresolved shared strings & READ_PARTIAL
            xf = proj / "big_ss.xlsx"
            with zipfile.ZipFile(xf, "w") as z:
                z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="S1" sheetId="1"/></sheets></workbook>')
                z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>' + ("A" * 5000) + "</t></si></sst>")
                z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>')
            ex_xl = ED.extract_document(xf, project_root=proj, max_xml_bytes=200)
            self.assertEqual(ex_xl["extraction_status"], "READ_PARTIAL")
            self.assertIn("[UNRESOLVED_SHARED_STRING:0]", ex_xl["text"])

            # Nested .domain-kb/topics/sub/note.md without source-registry triggers kb_evidence_expected
            (proj / ".domain-kb" / "topics" / "sub").mkdir(parents=True)
            (proj / ".domain-kb" / "topics" / "sub" / "note.md").write_text("# Nested\n[VERIFIED FACT] Claim.\n", encoding="utf-8")
            _make_skill(proj, "domain-nested-test")
            v_nest = VGS.validate_project_skills(proj)
            self.assertFalse(v_nest["valid"])
            self.assertIn("Missing .domain-kb/source-registry.json", json.dumps(v_nest))
