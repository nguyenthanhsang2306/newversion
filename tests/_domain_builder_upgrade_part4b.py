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

from _domain_builder_upgrade_part4a import _R2GateMethodsPart1Mixin  # noqa: E402


class TestCodexRound2RegressionGates(_R2GateMethodsPart1Mixin, unittest.TestCase):
    def test_r2_gate08_missing_local_file_removed_drift_uncheckpointed_corrupt_invalidation(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "inv_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            f1 = proj / "docs" / "s1.md"
            f2 = proj / "docs" / "s2.md"
            f1.write_text("# S1\nContent 1.\n", encoding="utf-8")
            f2.write_text("# S2\nContent 2.\n", encoding="utf-8")
            h1, h2 = C.sha256_file(f1), C.sha256_file(f2)

            s1 = _make_v2_source("SRC-01", local_path="docs/s1.md", content_hash=h1)
            s2 = _make_v2_source("SRC-02", local_path="docs/s2.md", content_hash=h2)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01 SRC-02.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "From S1.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "CLM-2", "claim_category": "METHOD_DETAIL", "claim_text": "From S2.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="QUICK", modes=["B"], core_topics=["logic"], core_source_ids=["SRC-01", "SRC-02"])

            # Mutate: delete S1 file, mark S2 verification OUTDATED, add uncheckpointed SRC-03
            f1.unlink()
            f3 = proj / "docs" / "s3.md"
            f3.write_text("# S3\nNew.\n", encoding="utf-8")
            h3 = C.sha256_file(f3)
            s2_drift = {**s2, "verification_status": "OUTDATED", "limitations": "Outdated edition."}
            s3 = _make_v2_source("SRC-03", local_path="docs/s3.md", content_hash=h3)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2_drift, s3]}), encoding="utf-8")
            up = RP.upgrade_depth(proj, target_depth="STANDARD")
            self.assertEqual(up["invalidated_reasons"].get("SRC-01"), "missing_local_file")
            self.assertEqual(up["invalidated_reasons"].get("SRC-02"), "source_metadata_or_status_drift")
            self.assertEqual(up["invalidated_reasons"].get("SRC-03"), "uncheckpointed_new_source")
            self.assertIn("CLM-1", up["invalidated_claims"])
            self.assertIn("CLM-2", up["invalidated_claims"])

            # Remove SRC-02 cleanly -> removed_from_registry
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            up_rem = RP.upgrade_depth(proj, target_depth="STANDARD")
            self.assertEqual(up_rem["invalidated_reasons"].get("SRC-02"), "removed_from_registry")

            # Corrupt registry JSON -> load_errors surfaced
            (kb / "source-registry.json").write_text("{corrupt", encoding="utf-8")
            up_bad = RP.upgrade_depth(proj, target_depth="STANDARD")
            self.assertTrue(up_bad["load_errors"])

    def test_r2_gate09_every_deep_completion_blocker_enforced_individually(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "deep_blockers"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            p1, p2 = proj / "docs" / "p1.pdf", proj / "docs" / "p2.pdf"
            p1.write_bytes(b"%PDF-1.4 one")
            p2.write_bytes(b"%PDF-1.4 two")
            h1, h2 = C.sha256_file(p1), C.sha256_file(p2)

            s1 = _make_v2_source("SRC-01", source_type="PEER_REVIEWED", local_path="docs/p1.pdf", content_hash=h1, pages_read=[1, 2], total_pages=2)
            s2 = _make_v2_source("SRC-02", source_type="PEER_REVIEWED", local_path="docs/p2.pdf", content_hash=h2, pages_read=[1, 2], total_pages=2)
            claims_2 = {
                "schema_version": "1.0.0",
                "claims": [
                    {"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Claim 1.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": {"page": 1}, "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-2", "claim_category": "METHOD_DETAIL", "claim_text": "Claim 2.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ2"], "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": {"page": 2}, "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }

            def reset_clean():
                kb = proj / ".domain-kb"
                (kb / "topics").mkdir(parents=True, exist_ok=True)
                (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01 SRC-02.\n", encoding="utf-8")
                (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2]}), encoding="utf-8")
                (kb / "claims.json").write_text(json.dumps(claims_2), encoding="utf-8")
                RP.init_plan(proj, depth="DEEP", modes=["C"], core_topics=["continual learning"], research_questions=["RQ1", "RQ2"], core_source_ids=["SRC-01", "SRC-02"], force_reset=True)
                RP.record_progress(proj, completed_unit="RQ1", sources_delta=2, pages_delta=4)
                RP.record_progress(proj, completed_unit="RQ2")

            reset_clean()
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "DEEP_COMPLETE")

            # 1) PARTIALLY_REVIEWED core source
            (proj / ".domain-kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [{**s1, "semantic_review_status": "PARTIALLY_REVIEWED"}, s2]}), encoding="utf-8")
            self.assertFalse(RP.validate_depth_completion(proj)["ready"])

            # 2) Pending unit
            reset_clean()
            RP.upgrade_depth(proj, target_depth="DEEP", add_rqs=["RQ3"])
            self.assertFalse(RP.validate_depth_completion(proj)["ready"])

            # 3) Blocking gap
            reset_clean()
            RP.record_progress(proj, blocking_gap="Unresolved equation gap")
            self.assertFalse(RP.validate_depth_completion(proj)["ready"])

            # 4) FULL_TEXT_UNAVAILABLE on core source
            reset_clean()
            (proj / ".domain-kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [{**s1, "access_status": "FULL_TEXT_UNAVAILABLE"}, s2]}), encoding="utf-8")
            comp_ftu = RP.validate_depth_completion(proj)
            self.assertEqual(comp_ftu["completion_status"], "DEEP_PARTIAL_FULL_TEXT_UNAVAILABLE")

            # 5) Unreconciled 0-page budget telemetry
            reset_clean()
            RP.init_plan(proj, depth="DEEP", modes=["C"], core_topics=["continual learning"], research_questions=["RQ1", "RQ2"], core_source_ids=["SRC-01", "SRC-02"], force_reset=True)
            RP.record_progress(proj, completed_unit="RQ1")
            RP.record_progress(proj, completed_unit="RQ2")
            comp_pg = RP.validate_depth_completion(proj)
            self.assertTrue(any("Budget telemetry unreconciled" in b for b in comp_pg["blockers"]))

            # 6) Insufficient RQ claims (1 supported claim vs 2 RQs)
            reset_clean()
            (proj / ".domain-kb" / "claims.json").write_text(json.dumps({"schema_version": "1.0.0", "claims": [claims_2["claims"][0]]}), encoding="utf-8")
            comp_clm = RP.validate_depth_completion(proj)
            self.assertTrue(any("insufficient claim coverage" in b for b in comp_clm["blockers"]))

    def test_r2_gate10_vgs_fail_closed_and_extract_document_edge_branches(self) -> None:
        ED = _imp("extract_document")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "vgs_ed_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            _make_skill(proj, "domain-test-a")
            DKC.take_snapshot(proj, explicit_skills=["domain-test-a"], adopt_new=True)
            # Corrupt registry -> fail closed on project validation
            (kb / "source-registry.json").write_text("{corrupt", encoding="utf-8")
            v_bad_reg = VGS.validate_project_skills(proj)
            self.assertFalse(v_bad_reg["valid"])
            # Valid registry, delete tracked skill folder -> missing tracked skill fails
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [_make_v2_source("SRC-01", local_path="", url="https://example.org", verification_status="ONLINE_VERIFIED")]}), encoding="utf-8")
            shutil.rmtree(proj / ".agents" / "skills" / "domain-test-a")
            v_miss_sk = VGS.validate_project_skills(proj)
            self.assertFalse(v_miss_sk["valid"])

            # extract_document edge branches: empty DOCX, empty ipynb, XLSX inlineStr+formula, PDF section miss, missing pymupdf
            empty_dx = proj / "empty.docx"
            with zipfile.ZipFile(empty_dx, "w") as z:
                z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body></w:body></w:document>')
            self.assertEqual(ED.extract_document(empty_dx, project_root=proj)["extraction_status"], "EXTRACTION_FAILED")

            empty_nb = proj / "empty.ipynb"
            empty_nb.write_text('{"cells":[]}', encoding="utf-8")
            self.assertEqual(ED.extract_document(empty_nb, project_root=proj)["extraction_status"], "EXTRACTION_FAILED")

            xf = proj / "sheet.xlsx"
            with zipfile.ZipFile(xf, "w") as z:
                z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="S1" sheetId="1" r:id="rId1"/></sheets></workbook>')
                z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
                z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>ClockSkew</t></is></c><c r="B1"><f>1+1</f></c></row></sheetData></worksheet>')
            xr = ED.extract_document(xf, project_root=proj)
            self.assertEqual(xr["extraction_status"], "READ_PARTIAL")
            self.assertIn("ClockSkew", xr["text"])
            self.assertIn("[UNCACHED_FORMULA]", xr["text"])

            import fitz
            tpdf = proj / "sec_miss.pdf"
            pdoc = fitz.open()
            pg = pdoc.new_page()
            pg.insert_text((72, 72), ("Section One engineering content with many non whitespace characters here. ") * 3)
            pdoc.save(str(tpdf))
            pdoc.close()
            miss_res = ED.extract_document(tpdf, project_root=proj, mode="section", section_query="NonExistentXYZ")
            self.assertEqual(miss_res["extraction_status"], "METADATA_ONLY")
            self.assertTrue(miss_res["error"])

            with patch.dict(sys.modules, {"pymupdf": None, "fitz": None}):
                unavail_res = ED.extract_document(tpdf, project_root=proj)
                self.assertEqual(unavail_res["extraction_status"], "EXTRACTION_UNAVAILABLE")

    def test_r2_gate11_routing_insufficient_knowledge_doi_ranking_and_fetch_tamper(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        import sqlite3
        self.assertEqual(RP.select_depth_and_route("Build a project-specific skill in QUICK mode")["depth"], "QUICK")
        self.assertEqual(RP.select_depth_and_route("Build a project-specific skill in DEEP mode")["depth"], "DEEP")
        self.assertEqual(RP.select_depth_and_route("Tạo skill cho môn này, không cần nghiên cứu chuyên sâu")["depth"], "STANDARD")
        self.assertEqual(RP.select_depth_and_route("What is a knowledge base?")["suggested_sibling_skill"], "first-principles-tutor")
        self.assertEqual(RP.select_depth_and_route("Giải thích LoRA")["suggested_sibling_skill"], "first-principles-tutor")
        rf_res = RP.select_depth_and_route("Tạo skill cho LoRa SX1276")
        self.assertEqual(rf_res["modes"], ["E"])

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "ret_gate"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            s_paper = _make_v2_source("SRC-PAPER", title="InfLoRA Paper", local_path="", url="https://arxiv.org/abs/2404.00228", doi="10.1234/inflora.2024", verification_status="ONLINE_VERIFIED", topics=["continual learning"])
            s_repo = _make_v2_source("SRC-CODE", title="InfLoRA Official Code", source_type="MAINTAINER_REFERENCE", local_path="", url="https://github.com/org/InfLoRA", doi="", verification_status="ONLINE_VERIFIED", topics=["continual learning"])
            s_nodoi = _make_v2_source("SRC-NODOI", title="QuantumFoo Mirror", source_type="MAINTAINER_REFERENCE", local_path="", url="https://github.com/org/QuantumFoo", doi="", verification_status="ONLINE_VERIFIED", topics=["quantum"])
            reg_payload = {"schema_version": "2.0.0", "sources": [s_repo, s_paper, s_nodoi]}
            E = _imp("_evidence")
            self.assertTrue(E.validate_source_registry_data(reg_payload, project_root=proj)["valid"])
            (kb / "source-registry.json").write_text(json.dumps(reg_payload), encoding="utf-8")
            (kb / "topics" / "cl.md").write_text(
                "<!-- chunk_type: implementation -->\n# InfLoRA Repository\n[VERIFIED FACT] Reference implementation note (SRC-CODE).\n\n"
                "<!-- chunk_type: concept -->\n# ESP32-S3 Camera Guide\n[VERIFIED FACT] Camera uses LCD_CAM (SRC-PAPER).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r_insuff = BKI.search_index(proj, "ESP32-S3 camera quantum flux photon coupling", limit=3, force_fallback=fb)
                self.assertEqual(r_insuff["answerability"], "INSUFFICIENT_KNOWLEDGE", f"fb={fb}: {r_insuff}")

                r_doi = BKI.search_index(proj, "What is the DOI of InfLoRA?", limit=1, force_fallback=fb)
                self.assertIn("SRC-PAPER", r_doi["results"][0]["source_ids"], f"fb={fb}: {r_doi}")

                r_miss_doi = BKI.search_index(proj, "What is the DOI of QuantumFoo?", limit=1, force_fallback=fb)
                self.assertEqual(r_miss_doi["answerability"], "INSUFFICIENT_KNOWLEDGE", f"fb={fb}: {r_miss_doi}")

            # fetch_chunk tampered body SHA-256 detection
            idx_p = kb / "index.json"
            idx_data = json.loads(idx_p.read_text(encoding="utf-8"))
            cid = idx_data["chunks"][0]["chunk_id"]
            ok_chunk = BKI.fetch_chunk(proj, cid)
            self.assertEqual(ok_chunk["status"], "FOUND")
            idx_data["chunks"][0]["body"] += "\nTAMPERED_LINE"
            idx_p.write_text(json.dumps(idx_data), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx_tamp:
                BKI.fetch_chunk(proj, cid)
            self.assertIn("TAMPERED", str(ctx_tamp.exception))

            # SQLite / JSON generation mismatch -> INDEX_REBUILD_REQUIRED
            idx_data["index_generation_id"] = "stale-gen-000"
            idx_p.write_text(json.dumps(idx_data), encoding="utf-8")
            mismatch_res = BKI.search_index(proj, "InfLoRA", force_fallback=False)
            self.assertEqual(mismatch_res["answerability"], "INDEX_REBUILD_REQUIRED")
