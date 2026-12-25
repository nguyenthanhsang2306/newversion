"""Regression suite for Research-Modes-db2 Findings 01-05."""
from __future__ import annotations

import sys
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from _domain_builder_test_helpers import (  # noqa: E402
    BKI,
    C,
    ClockProjectMixin,
    DKC,
    E,
    EVALS_DIR,
    GP,
    IW,
    LAUNCHER,
    ROOT,
    RP,
    SCRIPTS_DIR,
    SKILL_DIR,
    VGS,
    VS,
    _git,
    _init_git_repo,
    _make_pdf,
    _make_skill,
    _make_source,
    _resolve_powershell_exe,
    contextlib,
    importlib,
    json,
    os,
    patch,
    shutil,
    sqlite3,
    subprocess,
    tempfile,
    unittest,
)


class TestReviewFindings01To05(unittest.TestCase):
    def test_f01_missing_total_pages_core_pdf_blocks_deep_complete(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "f01_pdf"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            pdf1 = proj / "docs" / "paper1.pdf"
            pdf2 = proj / "docs" / "paper2.pdf"
            _make_pdf(pdf1, [f"Paper 1 Page {i} detailed research text content." for i in range(1, 14)])
            _make_pdf(pdf2, [f"Paper 2 Page {i} detailed research text content." for i in range(1, 4)])
            h1, h2 = C.sha256_file(pdf1), C.sha256_file(pdf2)

            s2_full = _make_source(
                "SRC-02",
                source_type="PEER_REVIEWED",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="LOCAL_USER_PROVIDED",
                local_path="docs/paper2.pdf",
                content_hash=h2,
                pages_read=[1, 2, 3],
                total_pages=3,
                extraction_method="pymupdf",
                topics=["peft", "continual learning"],
            )
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "cl.md").write_text("# CL\n[PRIMARY MATERIAL] [VERIFIED FACT] SRC-01 SRC-02.\n", encoding="utf-8")
            claims = {
                "schema_version": "1.0.0",
                "claims": [
                    {
                        "claim_id": "CLM-01",
                        "claim_category": "METHOD_DETAIL",
                        "claim_text": "Method uses LoRA subspace.",
                        "claim_type": "VERIFIED_FACT",
                        "research_question_ids": ["RQ1"],
                        "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                    {
                        "claim_id": "CLM-02",
                        "claim_category": "BENCHMARK_RESULT",
                        "claim_text": "Paper 1 evaluates Split CIFAR-100.",
                        "claim_type": "VERIFIED_FACT",
                        "research_question_ids": ["RQ2"],
                        "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 4", "support_level": "DIRECTLY_SUPPORTED"}],
                    },
                ],
            }
            (kb / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
            RP.init_plan(
                proj,
                depth="DEEP",
                modes=["C"],
                core_topics=["peft", "continual learning"],
                research_questions=["RQ1: Method", "RQ2: Benchmark"],
                core_source_ids=["SRC-01", "SRC-02"],
            )
            RP.record_progress(proj, completed_unit="RQ1: Method", sources_delta=2, pages_delta=16)
            RP.record_progress(proj, completed_unit="RQ2: Benchmark")

            # Case A: total_pages=13 with partial pages -> DEEP_INCOMPLETE
            s1_with_tp = _make_source(
                "SRC-01",
                source_type="PEER_REVIEWED",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="LOCAL_USER_PROVIDED",
                local_path="docs/paper1.pdf",
                content_hash=h1,
                extraction_status="READ_PARTIAL",
                machine_extraction_status="READ_PARTIAL",
                semantic_review_status="REVIEWED",
                reading_stage="RELEVANT_SECTIONS_READ",
                pages_read=[4, 5],
                total_pages=13,
                extraction_method="pymupdf",
                topics=["peft"],
            )
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1_with_tp, s2_full]}), encoding="utf-8")
            comp_a = RP.validate_depth_completion(proj)
            self.assertFalse(comp_a["ready"])
            self.assertEqual(comp_a["completion_status"], "DEEP_INCOMPLETE")

            # Case B: Finding 01 exact reproduction — ONLY omit total_pages! MUST STILL BE DEEP_INCOMPLETE
            s1_no_tp = dict(s1_with_tp)
            s1_no_tp.pop("total_pages", None)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1_no_tp, s2_full]}), encoding="utf-8")
            comp_b = RP.validate_depth_completion(proj)
            self.assertFalse(comp_b["ready"], f"Finding 01 bug: omitting total_pages allowed DEEP_COMPLETE! {comp_b}")
            self.assertEqual(comp_b["completion_status"], "DEEP_INCOMPLETE")

            # Case C: Core PDF falsely declaring READ_FULL without total_pages -> STILL DEEP_INCOMPLETE
            s1_fake_full = {**s1_no_tp, "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "reading_stage": "FULL_TEXT_READ"}
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1_fake_full, s2_full]}), encoding="utf-8")
            comp_c = RP.validate_depth_completion(proj)
            self.assertFalse(comp_c["ready"])
            self.assertEqual(comp_c["completion_status"], "DEEP_INCOMPLETE")

            # Case D: Genuine non-paginated sources (.md / .html) with total_pages=None, pages_read=[] MUST STILL PASS DEEP_COMPLETE
            md1 = proj / "docs" / "algo.md"
            md2 = proj / "docs" / "eval.html"
            md1.write_text("# Algo\nFull markdown spec.\n", encoding="utf-8")
            md2.write_text("<html><body><h1>Eval</h1><p>Full HTML guide.</p></body></html>", encoding="utf-8")
            hm1, hm2 = C.sha256_file(md1), C.sha256_file(md2)
            sm1 = _make_source("SRC-01", source_type="PRIMARY_SOURCE", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/algo.md", content_hash=hm1, pages_read=[], total_pages=None, extraction_method="text-utf8", topics=["peft"])
            sm2 = _make_source("SRC-02", source_type="OFFICIAL_DOCUMENTATION", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/eval.html", content_hash=hm2, pages_read=[], total_pages=None, extraction_method="html-parser", topics=["continual learning"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [sm1, sm2]}), encoding="utf-8")
            claims["claims"][0]["evidence"][0]["source_content_hash"] = hm2
            claims["claims"][0]["evidence"][0]["location"] = "Section 1"
            claims["claims"][1]["evidence"][0]["source_content_hash"] = hm1
            claims["claims"][1]["evidence"][0]["location"] = "Section 1"
            (kb / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
            comp_d = RP.validate_depth_completion(proj)
            self.assertTrue(comp_d["ready"], f"Non-paginated core sources should pass DEEP_COMPLETE: {comp_d['blockers']}")
            self.assertEqual(comp_d["completion_status"], "DEEP_COMPLETE")

    def test_f02_page_locators_vi_en_structured_oob_unread_and_nonpage(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "f02_loc"
            pdf = proj / "docs" / "paper.pdf"
            _make_pdf(pdf, [f"Page {i} text content" for i in range(1, 14)])
            h = C.sha256_file(pdf)
            src = _make_source(
                "SRC-01",
                local_path="docs/paper.pdf",
                content_hash=h,
                extraction_status="READ_PARTIAL",
                machine_extraction_status="READ_PARTIAL",
                pages_read=[1, 2, 4, 5],
                total_pages=13,
                extraction_method="pymupdf",
            )
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [src]}, project_root=proj)

            invalid_locs = [
                "p.9999",
                "page: 9999",
                "trang 9999",
                "tr. 9999",
                "trang: 4-99",
                "trang 4 đến 20",
                "trang 10",
                "trang abc",
                "page: ???",
                {"page": 9999},
                {"pages": [1, 10]},
                {"trang": "10"},
            ]
            for loc in invalid_locs:
                cr = E.validate_claims_data(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-BAD",
                                "claim_category": "METHOD_DETAIL",
                                "claim_text": "Page test.",
                                "claim_type": "VERIFIED_FACT",
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": loc, "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    },
                    reg_res["sources_by_id"],
                    reg_res["eligibility_by_id"],
                    reg_res["work_groups"],
                )
                self.assertFalse(cr["valid"], f"Finding 02 bug: invalid locator {loc!r} unexpectedly passed!")

            valid_locs = [
                "p. 4",
                "page: 4",
                "trang 4",
                "trang 4-5",
                "tr. 4-5",
                "trang 4 đến 5",
                "trang 4 den 5",
                {"page": 4, "section": "3.2"},
                "Section 3.2",
                "Equation (4)",
                "main.py:L10-L25",
                "Section 3, p = 0.05",
            ]
            for loc in valid_locs:
                cr = E.validate_claims_data(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-OK",
                                "claim_category": "METHOD_DETAIL",
                                "claim_text": "Valid locator test.",
                                "claim_type": "VERIFIED_FACT",
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": loc, "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    },
                    reg_res["sources_by_id"],
                    reg_res["eligibility_by_id"],
                    reg_res["work_groups"],
                )
                self.assertTrue(cr["valid"], f"Valid locator {loc!r} failed: {cr['errors']}")

    def test_f03_duplicate_claims_and_rq_coverage_plus_legacy_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "f03_claims"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            p1 = proj / "docs" / "p1.pdf"
            p2 = proj / "docs" / "p2.pdf"
            _make_pdf(p1, ["Prompt method details.", "Benchmark accuracy table."])
            _make_pdf(p2, ["Official code comparison.", "Optimization notes."])
            h1, h2 = C.sha256_file(p1), C.sha256_file(p2)

            s1 = _make_source("SRC-01", source_type="PEER_REVIEWED", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/p1.pdf", content_hash=h1, pages_read=[1, 2], total_pages=2, extraction_method="pymupdf")
            s2 = _make_source("SRC-02", source_type="PEER_REVIEWED", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/p2.pdf", content_hash=h2, pages_read=[1, 2], total_pages=2, extraction_method="pymupdf")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "cl.md").write_text("# CL\n[PRIMARY MATERIAL] [VERIFIED FACT] SRC-01 SRC-02.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2]}), encoding="utf-8")

            rqs = ["RQ1: Prompting method", "RQ2: Evaluation metrics", "RQ3: Code parity"]
            RP.init_plan(proj, depth="DEEP", modes=["C"], core_topics=["continual learning"], research_questions=rqs, core_source_ids=["SRC-01", "SRC-02"])
            RP.record_progress(proj, completed_unit="RQ1: Prompting method", sources_delta=2, pages_delta=4)
            RP.record_progress(proj, completed_unit="RQ2: Evaluation metrics")
            RP.record_progress(proj, completed_unit="RQ3: Code parity")

            # Case A: 3 cloned copies of the same claim (even with different RQs) MUST FAIL DEEP_COMPLETE
            clones = {
                "schema_version": "1.0.0",
                "claims": [
                    {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses learnable prompt pool.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-02", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses learnable prompt pool.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ2"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-03", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses learnable prompt pool.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ3"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }
            (kb / "claims.json").write_text(json.dumps(clones), encoding="utf-8")
            comp_clone = RP.validate_depth_completion(proj)
            self.assertFalse(comp_clone["ready"], f"Finding 03 bug: cloned claims satisfied DEEP_COMPLETE! {comp_clone}")

            # Case B: 3 distinct claims all linked ONLY to RQ1 -> RQ2 & RQ3 uncovered -> MUST FAIL
            all_rq1 = {
                "schema_version": "1.0.0",
                "claims": [
                    {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses learnable prompt pool.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-02", "claim_category": "METHOD_DETAIL", "claim_text": "DualPrompt separates G-Prompt and E-Prompt.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 2", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-03", "claim_category": "METHOD_DETAIL", "claim_text": "InfLoRA constrains LoRA updates.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }
            (kb / "claims.json").write_text(json.dumps(all_rq1), encoding="utf-8")
            comp_uncov = RP.validate_depth_completion(proj)
            self.assertFalse(comp_uncov["ready"])

            # Case C: Legacy 5.0.0-db2 checkpoint without research_question_ids / rq_claim_map -> MUST NOT invent links
            legacy_claims = {
                "schema_version": "1.0.0",
                "claims": [
                    {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses prompt pool.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-02", "claim_category": "BENCHMARK_RESULT", "claim_text": "BWT measures forgetting.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 2", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-03", "claim_category": "IMPLEMENTATION_DETAIL", "claim_text": "Code uses PyTorch PEFT hooks.", "claim_type": "VERIFIED_FACT", "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }
            (kb / "claims.json").write_text(json.dumps(legacy_claims), encoding="utf-8")
            rs_path = kb / "research-state.json"
            rs_data = json.loads(rs_path.read_text(encoding="utf-8"))
            rs_data["policy_version"] = "5.0.0-db2"
            rs_data.pop("rq_claim_map", None)
            rs_path.write_text(json.dumps(rs_data), encoding="utf-8")
            comp_legacy = RP.validate_depth_completion(proj)
            self.assertFalse(comp_legacy["ready"])
            self.assertEqual(comp_legacy["completion_status"], "DEEP_INCOMPLETE")

            # Case D: Distinct claims properly covering RQ1, RQ2, RQ3 -> PASS DEEP_COMPLETE
            linked_claims = {
                "schema_version": "1.0.0",
                "claims": [
                    {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_text": "L2P uses prompt pool.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-02", "claim_category": "BENCHMARK_RESULT", "claim_text": "BWT measures forgetting.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ2"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "p. 2", "support_level": "DIRECTLY_SUPPORTED"}]},
                    {"claim_id": "CLM-03", "claim_category": "IMPLEMENTATION_DETAIL", "claim_text": "Code uses PyTorch PEFT hooks.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ3"], "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                ],
            }
            (kb / "claims.json").write_text(json.dumps(linked_claims), encoding="utf-8")
            rs_data["policy_version"] = C.GENERATOR_VERSION
            rs_path.write_text(json.dumps(rs_data), encoding="utf-8")
            comp_ok = RP.validate_depth_completion(proj)
            self.assertTrue(comp_ok["ready"], comp_ok["blockers"])
            self.assertEqual(comp_ok["completion_status"], "DEEP_COMPLETE")

    def test_f04_unverified_cache_pages_fail_and_verified_partial_cache_reuse_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "f04_cache"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            pdf = proj / "docs" / "trm.pdf"
            _make_pdf(pdf, [f"TRM page {i} ESP32-S3 LCD_CAM timing." for i in range(1, 21)])
            h = C.sha256_file(pdf)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "hw.md").write_text("# HW\n[PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] SRC-01.\n", encoding="utf-8")
            src = _make_source("SRC-01", local_path="docs/trm.pdf", content_hash=h, pages_read=list(range(1, 21)), total_pages=20, extraction_method="pymupdf", topics=["esp32-s3"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [src]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "HARDWARE_REQUIREMENT", "claim_text": "LCD_CAM supports 8-bit DVP.", "claim_type": "DOCUMENTED_REQUIREMENT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    }
                ),
                encoding="utf-8",
            )

            # Case A: Finding 04 exact reproduction — bare cached_pages_delta=262 without source/hash/range verification MUST FAIL
            RP.init_plan(proj, depth="STANDARD", modes=["E"], core_topics=["esp32-s3"], research_questions=["RQ1: Pinout"], core_source_ids=["SRC-01"])
            RP.record_progress(proj, completed_unit="RQ1: Pinout", cached_pages_delta=262)
            comp_fake = RP.validate_depth_completion(proj)
            self.assertFalse(comp_fake["ready"], f"Finding 04 bug: unverified cached_pages_delta passed! {comp_fake}")
            self.assertEqual(comp_fake["completion_status"], "STANDARD_INCOMPLETE")

            # Case B: Genuine partial cache reuse (pages 1-10 cached + pages 11-20 newly extracted under max_pages=15) MUST PASS without double-charging
            RP.init_plan(
                proj,
                depth="STANDARD",
                modes=["E"],
                core_topics=["esp32-s3"],
                research_questions=["RQ1: Pinout"],
                core_source_ids=["SRC-01"],
                budgets={"max_pages": 15},
                force_reset=True,
            )
            st_ok = RP.record_progress(
                proj,
                completed_unit="RQ1: Pinout",
                sources_delta=1,
                documents_delta=1,
                pages_delta=10,
                cached_reuse_entries=[{"source_id": "SRC-01", "content_hash": h, "pages": list(range(1, 11)), "from_run": "prior-quick-run"}],
            )
            self.assertFalse(st_ok["budget_exhausted"])
            comp_good = RP.validate_depth_completion(proj)
            self.assertTrue(comp_good["ready"], comp_good["blockers"])
            self.assertEqual(comp_good["completion_status"], "STANDARD_COMPLETE")
            self.assertEqual(comp_good["verified_cached_pages"], 10)

    def test_f05_vietnamese_english_routing_depth_negation_use_vs_build_and_deep_learning(self) -> None:
        # Exact 8 table cases from Finding 05
        table_cases = [
            ("Tạo skill DEEP cho đề tài PEFT-CL", True, "DEEP"),
            ("Tạo skill QUICK cho dự án ESP32-S3 CAM", True, "QUICK"),
            ("Tạo skill cho ESP32, chế độ DEEP", True, "DEEP"),
            ("Dùng skill để giải thích ESP32", False, None),
            ("Build a skill for my ESP32-S3 camera project", True, "STANDARD"),
            ("Tạo skill cho môn Deep Learning", True, "STANDARD"),
            ("Tạo skill cho dự án ESP32-S3 CAM, depth=QUICK", True, "QUICK"),
            ("Tạo skill cho dự án ESP32-S3 CAM, depth=DEEP", True, "DEEP"),
        ]
        for prompt, exp_act, exp_depth in table_cases:
            res = RP.select_depth_and_route(prompt)
            self.assertEqual(res["should_activate_builder"], exp_act, f"Prompt={prompt!r} -> {res}")
            if exp_act:
                self.assertEqual(res["depth"], exp_depth, f"Prompt={prompt!r} -> {res}")

        # Unseen VI/EN edge cases (separate from Locked64 and RM40)
        unseen_cases = [
            ("dung skill de giai thich ESP32", False, None),
            ("Dựng skill cho dự án ESP32-S3", True, "STANDARD"),
            ("dung skill rieng cho mon Digital Logic", True, "STANDARD"),
            ("Tạo skill cho môn này, không dùng chế độ DEEP", True, "STANDARD"),
            ("Build a skill for ESP32 without DEEP mode", True, "STANDARD"),
            ("Don't build a skill for ESP32, just explain DMA", False, None),
            ("Use the existing skill to debug ESP32 brownout", False, None),
            ("Tạo skill cho ESP32 deep sleep mode", True, "STANDARD"),
            ("Build a skill for Deep Learning course", True, "STANDARD"),
            ("Tạo skill DEEP cho môn Deep Learning", True, "DEEP"),
            ("Tạo skill cho thuật toán Quick Sort", True, "STANDARD"),
            ("Đổi chế độ nghiên cứu từ QUICK sang DEEP cho KB này", True, "DEEP"),
            ("Chuyển từ DEEP xuống STANDARD cho knowledge base này", True, "STANDARD"),
            ("Switch this local KB to QUICK mode", True, "QUICK"),
            ("tao skill cho esp32, che do deep", True, "DEEP"),
        ]
        # Verify zero collision with Locked64 & RM40
        locked64 = {row["prompt"].strip().lower() for row in json.loads((EVALS_DIR / "DOMAIN_BUILDER_DISCOVERY_EVALS.json").read_text(encoding="utf-8"))["items"]}
        rm40 = {row["prompt"].strip().lower() for row in json.loads((EVALS_DIR / "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json").read_text(encoding="utf-8"))["items"]}
        for prompt, exp_act, exp_depth in unseen_cases:
            self.assertNotIn(prompt.strip().lower(), locked64 | rm40)
            res = RP.select_depth_and_route(prompt)
            self.assertEqual(res["should_activate_builder"], exp_act, f"Unseen={prompt!r} -> {res}")
            if exp_act:
                self.assertEqual(res["depth"], exp_depth, f"Unseen={prompt!r} -> {res}")

if __name__ == "__main__":
    unittest.main()
