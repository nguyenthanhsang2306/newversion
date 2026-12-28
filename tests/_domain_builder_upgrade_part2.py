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
