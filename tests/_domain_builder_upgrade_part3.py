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
