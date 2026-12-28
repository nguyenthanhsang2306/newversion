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

class TestGroupAExtraction(unittest.TestCase):
    def test_a01_extract_text_markdown_html_latex_ipynb_and_corrupt_pdf(self) -> None:
        ED = _imp("extract_document")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            md_p = root / "doc.md"
            md_p.write_text("# Intro\nHello Digital Logic\n## FSM\nMoore vs Mealy\n", encoding="utf-8")
            r_md = ED.extract_document(md_p, project_root=root, mode="full")
            self.assertEqual(r_md["machine_extraction_status"], "READ_FULL")
            self.assertEqual(r_md["semantic_review_status"], "UNREVIEWED")
            self.assertGreaterEqual(len(r_md["sections_read"]), 2)

            html_p = root / "guide.html"
            html_p.write_text("<html><head><script>alert(1)</script></head><body><h1>ESP32-S3</h1><p>LCD_CAM guide.</p></body></html>", encoding="utf-8")
            r_html = ED.extract_document(html_p, project_root=root, mode="full")
            self.assertEqual(r_html["machine_extraction_status"], "READ_FULL")
            self.assertNotIn("alert(1)", r_html["text"])
            self.assertIn("LCD_CAM guide", r_html["text"])

            nb_p = root / "nb.ipynb"
            nb_p.write_text(
                json.dumps(
                    {
                        "cells": [
                            {"cell_type": "markdown", "source": ["# Continual Learning\n"]},
                            {
                                "cell_type": "code",
                                "source": ["import torch\n"],
                                "outputs": [{"data": {"image/png": "A" * 5000}}],
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            r_nb = ED.extract_document(nb_p, project_root=root, mode="full")
            self.assertEqual(r_nb["machine_extraction_status"], "READ_FULL")
            self.assertNotIn("A" * 500, r_nb["text"])

            bad_pdf = root / "broken.pdf"
            bad_pdf.write_bytes(b"NOT A REAL PDF")
            r_bad = ED.extract_document(bad_pdf, project_root=root, mode="full")
            self.assertEqual(r_bad["machine_extraction_status"], "EXTRACTION_FAILED")

            missing_pdf = root / "missing.pdf"
            with self.assertRaises(FileNotFoundError):
                ED.extract_document(missing_pdf, project_root=root, mode="full")

    def test_a02_mixed_scanned_pdf_triggers_ocr_required_and_zip_bomb_guarded(self) -> None:
        ED = _imp("extract_document")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1 text cover page (500 chars -> avg 25 chars/page!) + 19 blank scanned pages -> MUST be OCR_REQUIRED!
            pages = ["Cover Page Title " + ("X" * 480)] + ["" for _ in range(19)]
            mixed_pdf = root / "scanned_book.pdf"
            _make_mixed_pdf(mixed_pdf, pages)
            r_pdf = ED.extract_document(mixed_pdf, project_root=root, mode="full")
            self.assertEqual(r_pdf["machine_extraction_status"], "OCR_REQUIRED")
            self.assertEqual(r_pdf["semantic_review_status"], "UNREVIEWED")
            self.assertEqual(len(r_pdf["ocr_needed_pages"]), 19)

            # Good PDF extracted partially by page range
            good_pdf = root / "textbook.pdf"
            _make_mixed_pdf(good_pdf, ["Page 1 K-map boolean simplification.", "Page 2 FSM Moore and Mealy timing.", "Page 3 Clock skew equation."])
            r_part = ED.extract_document(good_pdf, project_root=root, mode="pages", pages="1-2")
            self.assertEqual(r_part["machine_extraction_status"], "READ_PARTIAL")
            self.assertEqual(r_part["pages_read"], [1, 2])
            self.assertEqual(r_part["total_pages"], 3)

            # DOCX bounded zip guard
            bomb_docx = root / "big.docx"
            with zipfile.ZipFile(bomb_docx, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>" + ("A" * 2_500_000) + "</w:t></w:r></w:p></w:body></w:document>")
            r_bomb = ED.extract_document(bomb_docx, project_root=root, mode="full")
            self.assertEqual(r_bomb["machine_extraction_status"], "EXTRACTION_FAILED")


class TestGroupBEvidenceAndCredibility(unittest.TestCase):
    def _setup_skill_with_sources(self, proj: Path, sources: list[dict], *, schema_version: str = "2.0.0", claims: dict | None = None, body_extra: str | None = None) -> tuple[Path, Path]:
        kb = proj / ".domain-kb"
        (kb / "topics").mkdir(parents=True, exist_ok=True)
        (kb / "topics" / "logic.md").write_text("# Digital Logic\n[VERIFIED FACT] Boolean algebra and FSM timing.\n", encoding="utf-8")
        reg_p = kb / "source-registry.json"
        reg_p.write_text(json.dumps({"schema_version": schema_version, "sources": sources}, indent=2), encoding="utf-8")
        if claims is not None:
            (kb / "claims.json").write_text(json.dumps(claims, indent=2), encoding="utf-8")
        _make_skill(
            proj,
            "domain-logic-tutor",
            body_extra=body_extra or "Verify Boolean K-maps and FSM timing using SRC-01 in .domain-kb/topics/logic.md.",
        )
        return reg_p, kb

    def test_b01_all_outdated_conflicting_rejected_unavailable_metadata_must_fail_skill_gate(self) -> None:
        for label, status, ext, extra in [
            ("all_outdated", "OUTDATED", "READ_FULL", {}),
            ("all_conflicting", "CONFLICTING", "READ_FULL", {"conflict_with": ["SRC-02"], "limitations": "v4 vs v5 API"}),
            ("all_rejected", "REJECTED", "READ_FULL", {}),
            ("all_unavailable", "UNAVAILABLE", "NOT_READ", {}),
            ("all_metadata", "ABSTRACT_ONLY", "METADATA_ONLY", {}),
        ]:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / label
                    s1 = _make_v2_source("SRC-01", verification_status=status, extraction_status=ext, local_path="", url="https://arxiv.org/abs/2404.00228", **extra)
                    sources = [s1]
                    if status == "CONFLICTING":
                        s2 = _make_v2_source("SRC-02", verification_status="CONFLICTING", extraction_status="READ_FULL", local_path="", url="https://arxiv.org/abs/2403.12030", conflict_with=["SRC-01"], limitations="Disagrees on protocol")
                        sources.append(s2)
                    reg_p, _ = self._setup_skill_with_sources(proj, sources)
                    vs = VS.validate_registry(reg_p, project_root=proj)
                    vgs = VGS.validate_project_skills(proj, skill_filter="domain-logic-tutor")
                    self.assertFalse(vgs["valid"], f"{label} MUST NOT pass skill validation! got={vgs}")
                    self.assertEqual(vgs["readiness"], "NOT_READY")
                    self.assertEqual(vs["readiness"], "NOT_READY")

    def test_b02_comment_and_template_example_cannot_bypass_citation_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "bypass"
            (proj / "docs").mkdir(parents=True)
            ref = proj / "docs" / "ref.md"
            ref.write_text("# Ref\nDigital Logic timing.\n", encoding="utf-8")
            s1 = _make_v2_source("SRC-01", content_hash=C.sha256_file(ref))
            self._setup_skill_with_sources(
                proj,
                [s1],
                body_extra="Official Reference for Digital Logic checks (e.g., SRC-01) <!-- SRC-01 --> without direct citation.",
            )
            vgs = VGS.validate_project_skills(proj, skill_filter="domain-logic-tutor")
            self.assertFalse(vgs["valid"])
            self.assertTrue(any("citation" in e.lower() for e in vgs["results"][0]["errors"]), vgs)

    def test_b03_partially_verified_requires_provenance_and_unreviewed_blocks_claims(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "pv"
            (proj / "docs").mkdir(parents=True)
            ref = proj / "docs" / "ref.md"
            ref.write_text("# Ref\nClock skew.\n", encoding="utf-8")
            # PARTIALLY_VERIFIED with NO url, NO doi, NO local_path -> MUST FAIL
            bad_pv = _make_v2_source("SRC-01", verification_status="PARTIALLY_VERIFIED", extraction_status="READ_PARTIAL", local_path="", url="", doi="")
            reg_p, _ = self._setup_skill_with_sources(proj, [bad_pv])
            vs = VS.validate_registry(reg_p, project_root=proj)
            self.assertFalse(vs["valid"])

            # READ_FULL + UNREVIEWED is structurally valid in registry (R1-07), but NOT eligible for technical claims!
            unrev = _make_v2_source("SRC-01", extraction_status="READ_FULL", semantic_review_status="UNREVIEWED", content_hash=C.sha256_file(ref))
            claims = {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-001",
                        "claim_category": "FORMULA",
                        "claim_text": "T_skew = t_capture - t_launch",
                        "claim_type": "VERIFIED_FACT",
                        "evidence": [{"source_id": "SRC-01", "source_content_hash": C.sha256_file(ref), "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    }
                ],
            }
            reg_p, _ = self._setup_skill_with_sources(proj, [unrev], claims=claims)
            vs2 = VS.validate_registry(reg_p, project_root=proj)
            self.assertFalse(vs2["claims_validation"]["valid"])
            self.assertEqual(vs2["readiness"], "NOT_READY")

    def test_b04_eligibility_matrix_and_independent_work_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "matrix"
            (proj / "docs").mkdir(parents=True)
            ref = proj / "docs" / "ref.md"
            ref.write_text("# Logic\nClock skew.\n", encoding="utf-8")
            h = C.sha256_file(ref)
            sources = [
                # Mirror/preprint pair of SAME work (arXiv 2404.00228 v1 + v2) -> independent_work_count should dedup!
                _make_v2_source("SRC-01", source_type="PEER_REVIEWED", verification_status="ONLINE_VERIFIED", extraction_status="ABSTRACT_READ", semantic_review_status="REVIEWED", local_path="", url="https://arxiv.org/abs/2404.00228v1"),
                _make_v2_source("SRC-02", source_type="PEER_REVIEWED", verification_status="ONLINE_VERIFIED", extraction_status="READ_FULL", semantic_review_status="REVIEWED", local_path="", url="https://arxiv.org/abs/2404.00228v2", doi="10.48550/arXiv.2404.00228"),
                _make_v2_source("SRC-03", source_type="COMMUNITY_REFERENCE", verification_status="ONLINE_VERIFIED", extraction_status="READ_FULL", semantic_review_status="REVIEWED", local_path="", url="https://blog.example.org/esp32"),
                _make_v2_source("SRC-04", source_type="OFFICIAL_DOCUMENTATION", verification_status="OUTDATED", extraction_status="READ_FULL", semantic_review_status="REVIEWED", local_path="docs/ref.md", content_hash=h, historical_use_only=True, limitations="Old v1 spec kept for history."),
                _make_v2_source("SRC-05", source_type="OFFICIAL_DOCUMENTATION", verification_status="LOCAL_VERIFIED", extraction_status="READ_FULL", semantic_review_status="REVIEWED", local_path="docs/ref.md", content_hash=h, conflict_with=["SRC-05"]),  # self-conflict!
            ]
            claims = {
                "schema_version": "1.0.0",
                "claims": [
                    # ABSTRACT_READ supporting BENCHMARK_RESULT -> FAIL
                    {"claim_id": "CLM-01", "claim_category": "BENCHMARK_RESULT", "claim_text": "89.2% acc", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "location": "Abstract", "support_level": "DIRECTLY_SUPPORTED"}]},
                    # COMMUNITY_REFERENCE sole basis for HARDWARE_REQUIREMENT -> FAIL
                    {"claim_id": "CLM-02", "claim_category": "HARDWARE_REQUIREMENT", "claim_text": "GPIO35 free", "claim_type": "DOCUMENTED_REQUIREMENT", "evidence": [{"source_id": "SRC-03", "location": "Post", "support_level": "DIRECTLY_SUPPORTED"}]},
                    # OUTDATED historical_use_only=True for HISTORICAL_BACKGROUND -> ALLOWED
                    {"claim_id": "CLM-03", "claim_category": "HISTORICAL_BACKGROUND", "claim_text": "v1 used I2S", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-04", "source_content_hash": h, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }
            reg_p, _ = self._setup_skill_with_sources(proj, sources, claims=claims)
            vs = VS.validate_registry(reg_p, project_root=proj)
            self.assertFalse(vs["valid"])
            self.assertTrue(any("self" in e.lower() or "SRC-05" in e for e in vs["errors"]))
            self.assertFalse(vs["claims_validation"]["valid"])
            # SRC-01 & SRC-02 collapse to 1 work; SRC-04 & SRC-05 share content_hash; SRC-03 is separate -> 3 works max
            self.assertLessEqual(vs["independent_work_count"], 3)
            # Check CLM-03 individually passed
            c3 = [c for c in vs["claims_validation"]["claims_summary"] if c["claim_id"] == "CLM-03"][0]
            self.assertTrue(c3["eligible"])


class TestGroupCDomainClassification(unittest.TestCase):
    def test_c01_sequence_detection_fsm_is_fpga_not_cv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dld_lab"
            p.mkdir()
            (p / "fsm.sv").write_text("module seq_det(input logic clk, output logic y); always_ff @(posedge clk) begin end endmodule\n", encoding="utf-8")
            (p / "lab.md").write_text("# Digital Logic Lab\nDesign a Mealy/Moore FSM for sequence detection of 1011 in Verilog.\n", encoding="utf-8")
            rep = IW.inspect_workspace(p)
            self.assertIn("fpga-rtl", rep["detected_domains"])
            self.assertNotIn("computer-vision", rep["detected_domains"])
            self.assertNotIn("J", rep["recommended_modes"])

    def test_c02_disambiguation_lora_vit_clock_freertos_platformio(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Clock + activity + sensitivity -> NO course/CLO, NO computer-vision/ViT
            p1 = root / "clock_rtl"
            p1.mkdir()
            (p1 / "timer.sv").write_text("// clock divider sensitivity activity monitor\nmodule t; endmodule\n", encoding="utf-8")
            r1 = IW.inspect_workspace(p1)
            self.assertNotIn("course", r1["detected_domains"])
            self.assertNotIn("computer-vision", r1["detected_domains"])

            # LoRa RF vs LoRA PEFT
            p2 = root / "lora_rf"
            p2.mkdir()
            (p2 / "radio.md").write_text("LoRa SX1278 433MHz antenna link budget.\n", encoding="utf-8")
            r2 = IW.inspect_workspace(p2)
            self.assertIn("wireless-rf", r2["detected_domains"])
            self.assertNotIn("research", r2["detected_domains"])

            p3 = root / "lora_peft"
            p3.mkdir()
            (p3 / "paper.md").write_text("LoRA fine-tuning on Vision Transformer ViT backbone with continual learning.\n", encoding="utf-8")
            r3 = IW.inspect_workspace(p3)
            self.assertIn("research", r3["detected_domains"])
            self.assertNotIn("wireless-rf", r3["detected_domains"])

            # FreeRTOS alone != stm32; PlatformIO ststm32 != esp32
            p4 = root / "pio_stm32"
            p4.mkdir()
            (p4 / "platformio.ini").write_text("[env:nucleo]\nplatform = ststm32\nframework = stm32cube\nlib_deps = FreeRTOS\n", encoding="utf-8")
            r4 = IW.inspect_workspace(p4)
            self.assertIn("stm32", r4["detected_domains"])
            self.assertNotIn("esp32", r4["detected_domains"])

            # Face detection + ESP32-S3 -> esp32 + computer-vision + Mode J
            p5 = root / "esp_face"
            p5.mkdir()
            (p5 / "sdkconfig").write_text("CONFIG_ESP32S3_SPIRAM_SUPPORT=y\n", encoding="utf-8")
            (p5 / "face.py").write_text("# face detection with OpenCV YOLO on ESP32-S3\n", encoding="utf-8")
            r5 = IW.inspect_workspace(p5)
            self.assertIn("esp32", r5["detected_domains"])
            self.assertIn("computer-vision", r5["detected_domains"])
            self.assertIn("J", r5["recommended_modes"])

            # Manifest after file #40 still detected (R1-21)
            p6 = root / "many_files"
            (p6 / "docs").mkdir(parents=True)
            for i in range(50):
                (p6 / "docs" / f"z_{i:02d}.txt").write_text("plain text note\n", encoding="utf-8")
            (p6 / "board.ioc").write_text("Mcu.Family=STM32F4\n", encoding="utf-8")
            r6 = IW.inspect_workspace(p6)
            self.assertIn("stm32", r6["detected_domains"])


class TestGroupDGitPrivacy(unittest.TestCase):
    def test_d01_fresh_repo_apply_verify_no_duplicates_and_unicode_spaces(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "Dự án có dấu"
            _init_git_repo(proj)
            ins = GP.inspect_git_privacy(proj)
            self.assertEqual(ins["status"], "UNPROTECTED")
            app1 = GP.apply_git_exclude(proj)
            self.assertEqual(app1["status"], "APPLIED")
            app2 = GP.apply_git_exclude(proj)
            self.assertEqual(app2["status"], "UNCHANGED")
            (proj / ".domain-kb").mkdir()
            (proj / ".domain-kb" / "secret.md").write_text("private", encoding="utf-8")
            BKI.build_index(proj)
            st = _git(proj, "status", "--short")
            self.assertNotIn(".domain-kb", st.stdout)
            ver = GP.verify_git_exclude(proj)
            self.assertEqual(ver["status"], "PROTECTED")

    def test_d02_tracked_or_staged_kb_blocks_all_write_paths(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "tracked_kb"
            _init_git_repo(proj)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "note.md").write_text("tracked kb\n", encoding="utf-8")
            _git(proj, "add", ".domain-kb/topics/note.md")
            ins = GP.inspect_git_privacy(proj)
            self.assertEqual(ins["status"], "TRACKED_PRIVATE_KNOWLEDGE")
            self.assertFalse(ins["safe_to_write_kb"])
            with self.assertRaises(RuntimeError):
                BKI.build_index(proj)
            with self.assertRaises(RuntimeError):
                DKC.take_snapshot(proj)
            # Even inspect --output must fail closed (R1-01)
            with self.assertRaises(RuntimeError):
                GP.assert_kb_write_allowed(proj)

    def test_d03_negation_rule_env_override_worktree_nested_and_installer_sync(self) -> None:
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Negated .gitignore rule caught via check-ignore
            neg = root / "neg_repo"
            _init_git_repo(neg)
            (neg / ".gitignore").write_text("!.domain-kb/\n", encoding="utf-8")
            GP.apply_git_exclude(neg)
            ins_neg = GP.inspect_git_privacy(neg)
            self.assertEqual(ins_neg["status"], "NEGATED_BY_GITIGNORE")
            self.assertFalse(ins_neg["safe_to_write_kb"])

            # GIT_INDEX_FILE env override detected
            with patch.dict(os.environ, {"GIT_INDEX_FILE": str(root / "fake.idx")}):
                ins_env = GP.inspect_git_privacy(neg)
                self.assertEqual(ins_env["status"], "ENV_OVERRIDE")

            # Nested subdir inside parent repo requires opt-in and uses subdir prefix
            parent = root / "parent_repo"
            _init_git_repo(parent)
            sub = parent / "sub dir"
            sub.mkdir()
            ins_sub = GP.inspect_git_privacy(sub)
            self.assertEqual(ins_sub["status"], "PARENT_REPO_OPT_IN_REQUIRED")
            app_sub = GP.apply_git_exclude(sub, allow_parent=True)
            self.assertEqual(app_sub["status"], "APPLIED")
            self.assertIn("/sub dir/.domain-kb/", (parent / ".git" / "info" / "exclude").read_text(encoding="utf-8"))

            # Linked worktree
            base_wt = root / "base_wt"
            _init_git_repo(base_wt)
            (base_wt / "README.md").write_text("hi\n", encoding="utf-8")
            _git(base_wt, "add", "README.md")
            _git(base_wt, "commit", "-m", "init")
            wt = root / "linked_wt"
            _git(base_wt, "worktree", "add", str(wt))
            self.assertEqual(GP.inspect_git_privacy(wt)["status"], "LINKED_WORKTREE_OPT_IN_REQUIRED")
            self.assertEqual(GP.apply_git_exclude(wt, allow_shared=True)["status"], "APPLIED")

            # PowerShell installer excludes /.domain-kb/ by default and syncs missing rule on re-run (R1-04)
            ps_proj = root / "ps_repo"
            _init_git_repo(ps_proj)
            p1 = _run_ps(["-File", str(LAUNCHER), "-Skill", "domain-skill-builder", "-Target", str(ps_proj)])
            self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
            excl_txt = (ps_proj / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertIn("/.domain-kb/", excl_txt)
