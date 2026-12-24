"""TDD & regression suite for CG-01..CG-04, QUICK/STANDARD/DEEP research modes, and Codex R1 fixes."""
from __future__ import annotations

import importlib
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

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "domain-skill-builder"
SCRIPTS_DIR = SKILL_DIR / "scripts"
LAUNCHER = ROOT / "use-skills.ps1"
EVALS_DIR = ROOT / "evals"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _common as C  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import detect_knowledge_changes as DKC  # noqa: E402
import inspect_workspace as IW  # noqa: E402
import validate_generated_skills as VGS  # noqa: E402
import validate_sources as VS  # noqa: E402


def _imp(name: str):
    return importlib.import_module(name)


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        merged_env.pop(k, None)
    if env:
        merged_env.update(env)
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


def _init_git_repo(proj: Path) -> None:
    proj.mkdir(parents=True, exist_ok=True)
    r = _git(proj, "init")
    if r.returncode != 0:
        raise RuntimeError(f"git init failed: {r.stderr}")
    _git(proj, "config", "user.email", "test@example.invalid")
    _git(proj, "config", "user.name", "Test User")


def _run_ps(cmd_args: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
    if sys.platform == "win32":
        ps_exe = "powershell.exe"
    else:
        ps_exe = shutil.which("pwsh")
        if not ps_exe:
            raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable")
    return subprocess.run(
        [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _make_v2_source(
    source_id: str = "SRC-01",
    *,
    title: str = "Official Reference",
    source_type: str = "OFFICIAL_DOCUMENTATION",
    verification_status: str = "LOCAL_VERIFIED",
    extraction_status: str = "READ_FULL",
    semantic_review_status: str = "REVIEWED",
    reading_stage: str = "FULL_TEXT_READ",
    url: str = "",
    doi: str = "",
    local_path: str = "docs/ref.md",
    content_hash: str = "",
    pages_read: list[int] | None = None,
    total_pages: int | None = None,
    sections_read: list[str] | None = None,
    topics: list[str] | None = None,
    evidence_location: str = "Section 1",
    limitations: str = "Fixture source.",
    conflict_with: list[str] | None = None,
    historical_use_only: bool = False,
    canonical_work_id: str = "",
    publication_stage: str = "PUBLISHED",
) -> dict:
    rec = {
        "source_id": source_id,
        "title": title,
        "author": "Test Author",
        "publisher": "Test Org",
        "source_type": source_type,
        "url": url,
        "doi": doi,
        "local_path": local_path,
        "publication_date": "2025-05-01",
        "accessed_date": "2026-12-23",
        "version": "v1.0",
        "license": "Apache-2.0",
        "relevant_topics": topics or ["digital logic"],
        "access_status": "LOCAL_AVAILABLE" if local_path else "ONLINE_ACCESSIBLE",
        "verification_status": verification_status,
        "extraction_status": extraction_status,
        "machine_extraction_status": extraction_status,
        "semantic_review_status": semantic_review_status,
        "reading_stage": reading_stage,
        "evidence_location": evidence_location,
        "sections_read": sections_read or ["Section 1"],
        "pages_read": pages_read if pages_read is not None else [],
        "total_pages": total_pages,
        "extraction_method": "text-utf8",
        "content_hash": content_hash,
        "limitations": limitations,
        "conflict_with": conflict_with or [],
        "historical_use_only": historical_use_only,
        "publication_stage": publication_stage,
    }
    if canonical_work_id:
        rec["canonical_work_id"] = canonical_work_id
    return rec


def _make_skill(
    proj: Path,
    name: str = "domain-logic-tutor",
    *,
    description: str = "Use when working on Digital Logic Boolean algebra, K-maps, and FSM labs. Not for computer vision or backend code.",
    body_extra: str = "Follow Digital Logic rules citing SRC-01 from .domain-kb/topics/logic.md.",
    gen_id: str = "20261223T000000-00000001",
) -> Path:
    sd = proj / ".agents" / "skills" / name
    sd.mkdir(parents=True, exist_ok=True)
    text = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n"
        "## Scope & Boundaries\nOwns Digital Logic tutoring only. Not for backend code.\n\n"
        "## Workflow\n1. Inspect workspace constraints.\n2. Retrieve from .domain-kb/index.md.\n"
        f"3. {body_extra}\n\n"
        "## Verification & Evidence\nLabel claims with [VERIFIED FACT] and check evidence.\n\n"
        "## Missing Evidence\nIf UNAVAILABLE or offline, state gaps without guessing.\n"
    )
    (sd / "SKILL.md").write_text(text, encoding="utf-8")
    (sd / C.BUILDER_META_FILENAME).write_text(
        json.dumps(
            {
                "generator": C.GENERATOR_ID,
                "generator_version": C.GENERATOR_VERSION,
                "skill_name": name,
                "kb_dir": ".domain-kb",
                "generation_id": gen_id,
            }
        ),
        encoding="utf-8",
    )
    return sd


def _make_mixed_pdf(path: Path, page_texts: list[str]) -> None:
    import pymupdf

    doc = pymupdf.open()
    for txt in page_texts:
        page = doc.new_page()
        if txt:
            page.insert_text((72, 72), txt)
    doc.save(str(path))
    doc.close()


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


class TestGroupEResearchModesAndBudget(unittest.TestCase):
    def test_e01_depth_routing_64_locked_prompts_and_non_builder_guards(self) -> None:
        RP = _imp("research_planner")
        self.assertEqual(RP.select_depth_and_route("Tạo skill cho môn này")["depth"], "STANDARD")
        self.assertEqual(RP.select_depth_and_route("Nghiên cứu nhanh và tạo skill cơ bản")["depth"], "QUICK")
        self.assertEqual(RP.select_depth_and_route("Nghiên cứu chuyên sâu để tạo skill và KB phục vụ viết paper")["depth"], "DEEP")
        self.assertEqual(RP.select_depth_and_route("Tạo skill chuyên sâu về LoRA cho project này")["depth"], "DEEP")
        self.assertEqual(RP.select_depth_and_route("Tạo skill cho môn này", explicit_depth="QUICK")["depth"], "QUICK")
        self.assertFalse(RP.select_depth_and_route("Giải thích LoRA")["should_activate_builder"])
        self.assertFalse(RP.select_depth_and_route("Đọc paper này")["should_activate_builder"])
        self.assertTrue(RP.select_depth_and_route("Đọc paper này và biến kiến thức thành skill")["should_activate_builder"])

        # Deterministic routing regression across ALL 64 locked prompts (R1-22)
        ev_data = json.loads((EVALS_DIR / "DOMAIN_BUILDER_DISCOVERY_EVALS.json").read_text(encoding="utf-8"))
        for row in ev_data["items"]:
            res = RP.select_depth_and_route(row["prompt"])
            if row["is_negative"]:
                self.assertFalse(res["should_activate_builder"], f"{row['id']} falsely activated builder: {res}")
            else:
                self.assertTrue(res["should_activate_builder"], f"{row['id']} failed to activate builder: {res}")
                self.assertIn(row["mode"], res["modes"], f"{row['id']} missed mode {row['mode']}: {res}")

        # Deterministic routing & SHA lock check across ALL 40 supplementary research-mode prompts
        rm_path = EVALS_DIR / "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json"
        rm_sha_p = EVALS_DIR / "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.sha256"
        import hashlib
        self.assertEqual(
            hashlib.sha256(rm_path.read_bytes()).hexdigest().lower(),
            rm_sha_p.read_text(encoding="utf-8").strip().split()[0].lower(),
        )
        rm_data = json.loads(rm_path.read_text(encoding="utf-8"))
        self.assertEqual(rm_data["total"], 40)
        self.assertEqual(len(rm_data["items"]), 40)
        self.assertEqual(len({row["id"] for row in rm_data["items"]}), 40)
        hist_prompts: set[str] = {" ".join(row["prompt"].strip().lower().split()) for row in ev_data["items"]}
        for fn in (
            "eval_91_prompts_unified.json",
            "rc3_holdout_prompts.json",
            "RC3_LANGUAGE_POLICY_EVALS.json",
            "RC3_SUPPLEMENTARY_EVALS.json",
        ):
            ep_data = json.loads((EVALS_DIR / fn).read_text(encoding="utf-8"))
            for row in ep_data.get("items", []):
                p_txt = str(row.get("prompt") or "").strip().lower()
                if p_txt:
                    hist_prompts.add(" ".join(p_txt.split()))
        for line in (EVALS_DIR / "V5_48_prompts.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                p_txt = str(j.get("input_prompt") or "").strip().lower()
                if p_txt:
                    hist_prompts.add(" ".join(p_txt.split()))
        for row in rm_data["items"]:
            p_norm = " ".join(str(row["prompt"]).strip().lower().split())
            self.assertNotIn(p_norm, hist_prompts, f"{row['id']} duplicates an existing locked/historical eval prompt")
            res = RP.select_depth_and_route(row["prompt"])
            if row["is_negative"]:
                self.assertFalse(res["should_activate_builder"], f"{row['id']} falsely activated builder: {res}")
            else:
                self.assertTrue(res["should_activate_builder"], f"{row['id']} failed to activate builder: {res}")
                self.assertEqual(res["depth"], row["expected_depth"], f"{row['id']} depth mismatch: {res}")
                self.assertIn(row["mode"], res["modes"], f"{row['id']} missed mode {row['mode']}: {res}")

    def test_e02_deep_completion_blocks_empty_or_unreviewed_or_unavailable_and_incremental_reuse(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "deep_proj"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            src_f = proj / "docs" / "paper.md"
            src_f.write_text("# Paper v1\nMethod details.\n", encoding="utf-8")
            h1 = C.sha256_file(src_f)

            RP.init_plan(
                proj,
                depth="QUICK",
                modes=["C"],
                core_topics=["continual learning"],
                research_questions=["RQ1: Compare L2P vs InfLoRA"],
                core_source_ids=["SRC-01"],
                budgets={"max_sources": 3, "max_pages": 20},
            )
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True, exist_ok=True)
            (kb / "topics" / "cl.md").write_text("# CL\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(
                json.dumps(
                    {
                        "schema_version": "2.0.0",
                        "sources": [
                            _make_v2_source(
                                "SRC-01",
                                source_type="PEER_REVIEWED",
                                verification_status="LOCAL_VERIFIED",
                                extraction_status="READ_FULL",
                                semantic_review_status="REVIEWED",
                                local_path="docs/paper.md",
                                content_hash=h1,
                                topics=["continual learning"],
                            )
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-01",
                                "claim_category": "METHOD_DETAIL",
                                "claim_text": "Method uses subspace projection.",
                                "claim_type": "VERIFIED_FACT",
                                "research_question_ids": ["RQ1"],
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            _make_skill(proj, "domain-cl-research", body_extra="Review continual learning method citing SRC-01 in .domain-kb/topics/cl.md.")
            DKC.take_snapshot(proj, explicit_skills=["domain-cl-research"], adopt_new=True)

            # research-state.json must NOT trigger diff changes or break rollback (R1-15)
            RP.record_progress(proj, completed_unit="RQ1: Compare L2P vs InfLoRA", sources_delta=1, pages_delta=5)
            self.assertFalse(DKC.diff_changes(proj)["has_changes"])

            # Upgrade QUICK -> DEEP reuses SRC-01 while hash unchanged and passes DEEP_COMPLETE
            up1 = RP.upgrade_depth(proj, target_depth="DEEP")
            self.assertIn("SRC-01", up1["reused_sources"])
            self.assertEqual(up1["invalidated_sources"], [])
            comp_ok = RP.validate_depth_completion(proj)
            self.assertEqual(comp_ok["completion_status"], "DEEP_COMPLETE", comp_ok["blockers"])
            self.assertTrue(comp_ok["ready"])

            # Mutate local doc hash -> upgrade/diff invalidates stale claim! (R1-16)
            src_f.write_text("# Paper v2\nChanged formulation!\n", encoding="utf-8")
            up2 = RP.upgrade_depth(proj, target_depth="DEEP")
            self.assertIn("SRC-01", up2["invalidated_sources"])
            self.assertIn("CLM-01", up2["invalidated_claims"])
            comp = RP.validate_depth_completion(proj)
            self.assertNotEqual(comp["completion_status"], "DEEP_COMPLETE")


class TestGroupFRetrievalAndParity(unittest.TestCase):
    def test_f01_pre_limit_rerank_beats_20_metadata_chunks_both_backends(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "ret_proj"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            # 20 metadata records all containing ESP32-S3!
            sources = [
                _make_v2_source(f"SRC-{i:02d}", title=f"ESP32-S3 Metadata Mirror {i}", local_path="", url=f"https://docs.espressif.com/doc_{i}", verification_status="ONLINE_VERIFIED", extraction_status="READ_FULL", semantic_review_status="REVIEWED", topics=["esp32-s3"])
                for i in range(1, 21)
            ]
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            (kb / "topics" / "dma.md").write_text(
                "<!-- chunk_type: implementation -->\n# ESP32-S3 LCD_CAM DMA Implementation\n"
                "[DOCUMENTED REQUIREMENT] Configure CAMERA_FB_IN_PSRAM and GDMA on ESP32-S3 (SRC-01).\n",
                encoding="utf-8",
            )
            (kb / "topics" / "bwt.md").write_text(
                "<!-- chunk_type: formula -->\n# BWT Formula\n"
                "[VERIFIED FACT] BWT = (1/(T-1)) sum (R_{T,i} - R_{i,i}) (SRC-01).\n",
                encoding="utf-8",
            )
            (kb / "topics" / "unverified_notes.md").write_text(
                "# Unverified Hypothesis\n[UNVERIFIED] Quantum camera throughput gain.\n",
                encoding="utf-8",
            )

            BKI.build_index(proj)
            for fb in (False, True):
                r_impl = BKI.search_index(proj, "ESP32-S3 implementation", limit=1, force_fallback=fb)
                self.assertEqual(r_impl["count"], 1)
                self.assertEqual(r_impl["results"][0]["chunk_type"], "implementation", f"fallback={fb} returned {r_impl}")
                self.assertEqual(r_impl["answerability"], "ANSWERABLE")

                r_cit = BKI.search_index(proj, "DOI citation of ESP32-S3", limit=1, force_fallback=fb)
                self.assertEqual(r_cit["results"][0]["chunk_type"], "source_metadata")

                r_form = BKI.search_index(proj, "Công thức BWT là gì?", limit=1, force_fallback=fb)
                self.assertEqual(r_form["results"][0]["chunk_type"], "formula")

                # Unverified-only hit must NOT be ANSWERABLE (R1-18)
                r_unv = BKI.search_index(proj, "Quantum camera throughput", limit=3, force_fallback=fb)
                self.assertEqual(r_unv["answerability"], "INSUFFICIENT_KNOWLEDGE")

                # Metadata-only query for concept must report INSUFFICIENT_KNOWLEDGE
                r_miss = BKI.search_index(proj, "Mirror 15 mechanism", limit=3, force_fallback=fb)
                self.assertEqual(r_miss["answerability"], "INSUFFICIENT_KNOWLEDGE")

    def test_f02_lexical_parity_and_fetch_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lex_proj"
            topics = proj / ".domain-kb" / "topics"
            topics.mkdir(parents=True)
            (topics / "cv.md").write_text("# Sensors\nactivity sensitivity measurement with C# and LCD_CAM.\n", encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                self.assertEqual(BKI.search_index(proj, "vit", force_fallback=fb)["count"], 0)
                self.assertEqual(BKI.search_index(proj, "C#", force_fallback=fb)["count"], 1)
                self.assertEqual(BKI.search_index(proj, "LCD_CAM", force_fallback=fb)["count"], 1)

            # Quoted special identifiers & bilingual Vietnamese/English natural queries (R1-17, R1-19)
            (topics / "quoted.md").write_text(
                "<!-- chunk_type: implementation -->\n# C++ Driver\nWrite modern C++ for ESP32-S3.\n",
                encoding="utf-8",
            )
            (topics / "inflora.md").write_text(
                "<!-- chunk_type: algorithm -->\n# InfLoRA Mechanism\n"
                "[VERIFIED FACT] InfLoRA projects gradients into interference-free subspace (SRC-01).\n",
                encoding="utf-8",
            )
            (topics / "trouble.md").write_text(
                "<!-- chunk_type: troubleshooting -->\n# ESP32-S3 Camera Brownout\n"
                "[DOCUMENTED REQUIREMENT] ESP32-S3 camera brownout occurs when VDD drops under peak Wi-Fi+PSRAM load (SRC-01).\n",
                encoding="utf-8",
            )
            (topics / "bwt_f.md").write_text(
                "<!-- chunk_type: formula -->\n# BWT Metric Formula\n"
                "[VERIFIED FACT] Backward Transfer BWT measures forgetting (SRC-01).\n",
                encoding="utf-8",
            )
            kb = proj / ".domain-kb"
            (kb / "source-registry.json").write_text(
                json.dumps(
                    {
                        "schema_version": "2.0.0",
                        "sources": [
                            _make_v2_source(
                                "SRC-01",
                                title="InfLoRA: Interference-Free Low-Rank Adaptation",
                                doi="10.48550/arXiv.2404.00228",
                                url="https://arxiv.org/abs/2404.00228",
                                local_path="",
                                verification_status="ONLINE_VERIFIED",
                                extraction_status="READ_FULL",
                                semantic_review_status="REVIEWED",
                                topics=["inflora", "esp32-s3", "bwt"],
                            )
                        ],
                    }
                ),
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r_qcpp = BKI.search_index(proj, '"C++"', force_fallback=fb)
                self.assertEqual(r_qcpp["count"], 1)
                r_inf = BKI.search_index(proj, "InfLoRA hoạt động như thế nào?", limit=1, force_fallback=fb)
                self.assertEqual(r_inf["results"][0]["chunk_type"], "algorithm", f"fb={fb}: {r_inf}")
                r_doi = BKI.search_index(proj, "DOI của InfLoRA là gì?", limit=1, force_fallback=fb)
                self.assertEqual(r_doi["results"][0]["chunk_type"], "source_metadata", f"fb={fb}: {r_doi}")
                r_br = BKI.search_index(proj, "Vì sao ESP32-S3 camera bị brownout?", limit=1, force_fallback=fb)
                self.assertEqual(r_br["results"][0]["chunk_type"], "troubleshooting", f"fb={fb}: {r_br}")
                r_bwt = BKI.search_index(proj, "Công thức BWT là gì?", limit=1, force_fallback=fb)
                self.assertEqual(r_bwt["results"][0]["chunk_type"], "formula", f"fb={fb}: {r_bwt}")

            res = BKI.search_index(proj, "LCD_CAM")
            cid = res["results"][0]["chunk_id"]
            csha = res["results"][0]["content_sha256"]
            gen = res["index_generation_id"]
            f_ok = BKI.fetch_chunk(proj, cid, expected_generation=gen, expected_sha256=csha)
            self.assertEqual(f_ok["status"], "FOUND")
            with self.assertRaises(ValueError):
                BKI.fetch_chunk(proj, cid, expected_sha256="0" * 64)

            # Fix A & Fix B regression: multi-section file-level chunk_type propagation + special_token OR fallback
            (topics / "brownout_multi.md").write_text(
                "<!-- chunk_type: troubleshooting -->\n"
                "# ESP32-S3 Camera Brownout\n\n"
                "## Root Cause on Rail\n"
                "[DOCUMENTED REQUIREMENT] VDD3P3 drops below 2.7V during Wi-Fi burst (SRC-01).\n",
                encoding="utf-8",
            )
            (topics / "lcd_dvp.md").write_text(
                "<!-- chunk_type: concept -->\n"
                "# LCD_CAM Peripheral\n\n"
                "## Clock & Bus\n"
                "[VERIFIED FACT] DVP PCLK clock must satisfy < 80 MHz via GDMA (SRC-01).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r_tr = BKI.search_index(proj, "ESP32-S3 camera brownout", limit=1, force_fallback=fb)
                self.assertEqual(r_tr["results"][0]["chunk_type"], "troubleshooting", f"fb={fb}: {r_tr}")
                self.assertEqual(r_tr["answerability"], "ANSWERABLE")
                r_lcd = BKI.search_index(proj, "LCD_CAM DVP PCLK clock requirement", limit=1, force_fallback=fb)
                self.assertGreaterEqual(r_lcd["count"], 1, f"fb={fb}: {r_lcd}")
                self.assertEqual(r_lcd["results"][0]["match_mode"], "exact_identifier_or")
                r_miss = BKI.search_index(proj, "OV5640 MIPI CSI-2 D-PHY termination", limit=1, force_fallback=fb)
                self.assertEqual(r_miss["count"], 0)
                self.assertEqual(r_miss["answerability"], "INSUFFICIENT_KNOWLEDGE")

            # Quorum guard & worked-example/mechanism ranking regression
            (topics / "cl_overview.md").write_text(
                "<!-- chunk_type: concept -->\n"
                "# PEFT Continual Learning Table\n\n"
                "## Benchmark Overview\n"
                "[VERIFIED FACT] Continual Learning comparison covering InfLoRA and RanPAC (SRC-01).\n",
                encoding="utf-8",
            )
            (topics / "worked_1011.md").write_text(
                "<!-- chunk_type: example -->\n"
                "# Worked Example: 1011 Timing Slack\n\n"
                "## Numerical Slack Check\n"
                "[VERIFIED FACT] Setup slack = +2.2 ns, Hold slack = +0.6 ns (SRC-01).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r_ppo = BKI.search_index(proj, "Reinforcement learning PPO clip objective", limit=3, force_fallback=fb)
                self.assertEqual(r_ppo["count"], 0, f"fb={fb} leaked 1/5 generic OR hit: {r_ppo}")
                self.assertEqual(r_ppo["answerability"], "INSUFFICIENT_KNOWLEDGE")
                r_ex = BKI.search_index(proj, "1011 timing slack worked example", limit=1, force_fallback=fb)
                self.assertEqual(r_ex["results"][0]["chunk_type"], "example", f"fb={fb}: {r_ex}")
                r_alg = BKI.search_index(proj, "InfLoRA hoạt động như thế nào?", limit=1, force_fallback=fb)
                self.assertEqual(r_alg["results"][0]["chunk_type"], "algorithm", f"fb={fb}: {r_alg}")


class TestGroupGExistingSafety(unittest.TestCase):
    def test_g01_inspect_output_refuses_protected_system_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "safe_out"
            proj.mkdir()
            (proj / ".domain-kb").mkdir()
            for bad in (".domain-kb/state.json", ".domain-kb/source-registry.json", ".domain-kb/claims.json", ".domain-kb/backups/x/journal.json"):
                proc = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS_DIR / "inspect_workspace.py"), "--project-root", str(proj), "--output", bad],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(proc.returncode, 0, f"inspect --output unexpectedly allowed {bad}")

    def test_a03_hash_drift_invalidates_claims_and_duplicate_work_dedup(self) -> None:
        E = _imp("_evidence")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "drift_proj"
            proj.mkdir()
            (proj / "docs").mkdir()
            doc = proj / "docs" / "spec.md"
            doc.write_text("# Spec v1\nclock = 80MHz\n", encoding="utf-8")
            h1 = C.sha256_file(doc)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "s.md").write_text("# Spec\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            s1 = _make_v2_source("SRC-01", url="https://arxiv.org/abs/2404.00228v1", doi="10.48550/arXiv.2404.00228", local_path="docs/spec.md", content_hash=h1)
            s2 = _make_v2_source("SRC-02", url="https://arxiv.org/pdf/2404.00228.pdf", doi="10.48550/arXiv.2404.00228", local_path="", content_hash=h1)
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s1, s2]}, project_root=proj)
            self.assertEqual(reg_res["independent_work_count"], 1)

            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-01",
                                "claim_category": "METHOD_DETAIL",
                                "claim_text": "APB clock runs at 80 MHz.",
                                "claim_type": "VERIFIED_FACT",
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            _make_skill(proj, "domain-spec", body_extra="Use SRC-01 from .domain-kb/topics/s.md.")
            DKC.take_snapshot(proj, explicit_skills=["domain-spec"], adopt_new=True)
            doc.write_text("# Spec v2\nclock = 160MHz\n", encoding="utf-8")
            diff = DKC.diff_changes(proj)
            stale_ids = [item["claim_id"] if isinstance(item, dict) else item for item in diff["stale_claims"]]
            self.assertIn("CLM-01", stale_ids)

    def test_b05_historical_outdated_wrong_id_and_missing_location(self) -> None:
        E = _imp("_evidence")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "hist_proj"
            (proj / ".domain-kb").mkdir(parents=True)
            s_out = _make_v2_source(
                "SRC-01",
                verification_status="OUTDATED",
                extraction_status="READ_FULL",
                local_path="",
                url="https://docs.espressif.com/idf/v4.4/camera",
                historical_use_only=True,
                limitations="Superseded legacy ESP-IDF v4.4 I2S camera path.",
            )
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_out]}, project_root=proj)
            elig = reg_res["eligibility_by_id"]["SRC-01"]
            self.assertEqual(elig["tier"], "HISTORICAL_ONLY")
            self.assertIn("HISTORICAL_BACKGROUND", elig["allowed_claim_categories"])
            self.assertNotIn("METHOD_DETAIL", elig["allowed_claim_categories"])

            # Valid historical claim passes
            c_ok = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-01",
                            "claim_category": "HISTORICAL_BACKGROUND",
                            "claim_text": "Prior ESP-IDF v4.4 used I2S parallel mode before LCD_CAM on ESP32-S3.",
                            "claim_type": "VERIFIED_FACT",
                            "evidence": [{"source_id": "SRC-01", "location": "Sec Legacy", "support_level": "DIRECTLY_SUPPORTED"}],
                        }
                    ],
                },
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertTrue(c_ok["valid"], c_ok["errors"])

            # Outdated source used for current METHOD_DETAIL fails
            c_bad_cat = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-02",
                            "claim_category": "METHOD_DETAIL",
                            "claim_text": "Current recommended driver configuration.",
                            "claim_type": "VERIFIED_FACT",
                            "evidence": [{"source_id": "SRC-01", "location": "Sec 2", "support_level": "DIRECTLY_SUPPORTED"}],
                        }
                    ],
                },
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertFalse(c_bad_cat["valid"])

            # Wrong citation ID and empty location fail
            c_bad_id = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-03",
                            "claim_category": "HISTORICAL_BACKGROUND",
                            "claim_text": "Claim citing unknown SRC-99.",
                            "claim_type": "VERIFIED_FACT",
                            "evidence": [{"source_id": "SRC-99", "location": "", "support_level": "DIRECTLY_SUPPORTED"}],
                        }
                    ],
                },
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertFalse(c_bad_id["valid"])

    def test_c03_multidomain_face_detection_esp32_and_vietnamese_diacritics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p_multi = root / "esp32s3_face_det"
            (p_multi / "main").mkdir(parents=True)
            (p_multi / "CMakeLists.txt").write_text("idf_component_register(SRCS \"app.c\")\n# ESP32-S3 LCD_CAM PSRAM\n", encoding="utf-8")
            (p_multi / "main" / "app.c").write_text("#include \"esp_camera.h\"\n// Real-time face detection with esp-dl on ESP32-S3 LCD_CAM\n", encoding="utf-8")
            r_multi = IW.inspect_workspace(p_multi)
            self.assertIn("esp32", r_multi["detected_domains"])
            self.assertIn("computer-vision", r_multi["detected_domains"])
            self.assertIn("E", r_multi["selected_modes"])
            self.assertIn("J", r_multi["selected_modes"])

            for label, txt in [
                ("vi_accent", "# Thiết kế mạch số\nBìa Karnaugh, FSM Moore và Mealy, định thời setup/hold.\n"),
                ("vi_unaccent", "# Thiet ke mach so\nBia Karnaugh, FSM Moore va Mealy, dinh thoi setup/hold.\n"),
            ]:
                p_vi = root / label
                p_vi.mkdir()
                (p_vi / "syllabus.md").write_text(txt, encoding="utf-8")
                r_vi = IW.inspect_workspace(p_vi)
                self.assertIn("B", r_vi["selected_modes"], f"{label}: {r_vi}")

    def test_e03_budget_exhausted_resume_and_offline_local_only(self) -> None:
        RP = _imp("research_planner")
        GP = _imp("git_privacy")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "offline_budget"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            (proj / "docs").mkdir()
            f1 = proj / "docs" / "notes.md"
            f1.write_text("# Offline Logic Notes\nBoolean algebra and K-map simplification.\n", encoding="utf-8")
            h1 = C.sha256_file(f1)

            RP.init_plan(
                proj,
                depth="STANDARD",
                modes=["B"],
                core_topics=["boolean algebra", "k-map"],
                research_questions=["RQ1: Minimize SOP"],
                core_source_ids=["SRC-01"],
                budgets={"max_sources": 2, "max_pages": 10},
            )
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True, exist_ok=True)
            (kb / "topics" / "logic.md").write_text("# Logic\n[VERIFIED FACT] SRC-01.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [_make_v2_source("SRC-01", local_path="docs/notes.md", content_hash=h1, topics=["boolean algebra", "k-map"])]}),
                encoding="utf-8",
            )
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-01",
                                "claim_category": "METHOD_DETAIL",
                                "claim_text": "K-map simplifies SOP via uniting theorem.",
                                "claim_type": "VERIFIED_FACT",
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            resv = RP.reserve_budget(proj, sources=1, documents=1, pages=4)
            self.assertEqual(resv["cumulative_budget_usage"]["reserved_sources"], 1)
            self.assertEqual(resv["cumulative_budget_usage"]["reserved_pages"], 4)
            st_ok = RP.record_progress(proj, completed_unit="RQ1: Minimize SOP", sources_delta=1, documents_delta=1, pages_delta=4, release_reserved=True)
            self.assertEqual(st_ok["cumulative_budget_usage"]["reserved_sources"], 0)
            ok = RP.validate_depth_completion(proj)
            self.assertEqual(ok["completion_status"], "STANDARD_COMPLETE", ok["blockers"])
            self.assertTrue(ok["ready"])
            st = RP.record_progress(proj, sources_delta=3, pages_delta=12, blocking_gap="Paused at budget limit")
            self.assertTrue(st["budget_exhausted"])
            self.assertIn("RQ1: Minimize SOP", st["completed_units"])
            self.assertGreaterEqual(st["checkpoint_generation"], 3)
            blocked = RP.validate_depth_completion(proj)
            self.assertFalse(blocked["ready"])
            self.assertTrue(any("BUDGET_EXHAUSTED" in b for b in blocked["blockers"]))
            # Upgrading after clearing blocking_gap MUST preserve explicit user overrides and recompute budget_exhausted
            RP.record_progress(proj, resolved_gap="Paused at budget limit")
            RP.upgrade_depth(proj, target_depth="DEEP")
            _, ovr_state = RP._load_research_state(proj)
            self.assertEqual(ovr_state["budget_policy"]["enforced_limits"]["max_sources"], 2)
            self.assertEqual(ovr_state["budget_policy"]["enforced_limits"]["max_pages"], 10)
            self.assertTrue(ovr_state["budget_exhausted"])

    def test_f03_vietnamese_accent_folding_and_missing_knowledge_answerability(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "vi_ret"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [_make_v2_source("SRC-01", title="Digital Logic Timing", local_path="", url="https://courses.cs.washington.edu/courses/cse371/", verification_status="ONLINE_VERIFIED", topics=["timing"])]}),
                encoding="utf-8",
            )
            (kb / "topics" / "timing.md").write_text(
                "<!-- chunk_type: formula -->\n# Thiết kế mạch số: Công thức Độ lệch xung nhịp\n"
                "[VERIFIED FACT] T_skew = t_capture - t_launch giúp tính setup và hold slack (SRC-01).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r1 = BKI.search_index(proj, "Thiet ke mach so", limit=3, force_fallback=fb)
                self.assertGreaterEqual(r1["count"], 1, f"fb={fb} missed folded Vietnamese query")
                r2 = BKI.search_index(proj, "Công thức tính T_skew là gì?", limit=1, force_fallback=fb)
                self.assertEqual(r2["results"][0]["chunk_type"], "formula")
                self.assertEqual(r2["answerability"], "ANSWERABLE")
                r_none = BKI.search_index(proj, "quantum annealing compiler", limit=3, force_fallback=fb)
                self.assertEqual(r_none["answerability"], "INSUFFICIENT_KNOWLEDGE")


class TestCodexRound2RegressionGates(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
