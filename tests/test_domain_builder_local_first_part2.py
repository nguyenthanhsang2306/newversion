"""Local-First Knowledge Policy scenarios 09-15."""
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


class TestLocalFirstPolicy15ScenariosPart2(unittest.TestCase):
    def test_lf09_missing_primary_materials(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf09"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            s_ext = _make_source("SRC-EXT", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", local_path="", url="https://arxiv.org/abs/2404.00228", verification_status="ONLINE_VERIFIED", topics=["peft"])
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_ext]}), encoding="utf-8")
            (kb / "topics" / "peft.md").write_text("# PEFT\n[SUPPLEMENTARY] [VERIFIED FACT] External PEFT summary (SRC-EXT).\n", encoding="utf-8")
            BKI.build_index(proj)
            res = BKI.search_index(proj, "PEFT")
            self.assertFalse(res["local_foundation_present"])
            self.assertTrue(res["primary_limitation_note"])

            # Misattributing external source as [PRIMARY MATERIAL] in skill or claim MUST FAIL
            _make_skill(proj, "domain-peft-bad", body_extra="[PRIMARY MATERIAL] Uses SRC-EXT as if user provided it.")
            vgs = VGS.validate_project_skills(proj, skill_filter="domain-peft-bad")
            self.assertFalse(vgs["valid"])
            reg_res = E.validate_source_registry_data(json.loads((kb / "source-registry.json").read_text(encoding="utf-8")), project_root=proj)
            bad_clm = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Claim.", "claim_type": "VERIFIED_FACT", "distinction_tag": "[PRIMARY MATERIAL]", "evidence": [{"source_id": "SRC-EXT", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertFalse(bad_clm["valid"])
            self.assertGreaterEqual(bad_clm["misattributed_to_local_count"], 1)

    def test_lf10_external_documents_downloaded_into_local_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf10"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            cached = proj / "cache" / "downloaded_paper.md"
            cached.parent.mkdir(parents=True)
            cached.write_text("# Downloaded Paper\nExternal content saved locally.\n", encoding="utf-8")
            hc = C.sha256_file(cached)
            inv = IW.inspect_workspace(proj)
            cache_items = [x for x in inv["local_discovery"]["local_document_inventory"] if x["rel_path"] == "cache/downloaded_paper.md"]
            self.assertTrue(cache_items)
            self.assertEqual(cache_items[0]["inferred_source_origin"], "EXTERNAL_DOWNLOADED_LOCAL")
            self.assertNotEqual(cache_items[0]["inferred_source_role"], "PRIMARY_USER_MATERIAL")

            # Labeling cached external doc as PRIMARY_USER_MATERIAL without user_designated_primary=True MUST FAIL
            bad_cache_src = _make_source("SRC-C", source_type="PEER_REVIEWED", source_role="PRIMARY_USER_MATERIAL", source_origin="EXTERNAL_DOWNLOADED_LOCAL", local_path="cache/downloaded_paper.md", content_hash=hc, url="https://arxiv.org/abs/2404.00228")
            self.assertFalse(E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [bad_cache_src]}, project_root=proj)["valid"])

            # AI generated artifact cannot auto-become PRIMARY_USER_MATERIAL
            ai_src = _make_source("SRC-AI", source_type="MAINTAINER_REFERENCE", source_role="PRIMARY_USER_MATERIAL", source_origin="AI_GENERATED_ARTIFACT", generated_by_ai=True, local_path="cache/downloaded_paper.md", content_hash=hc)
            self.assertFalse(E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [ai_src]}, project_root=proj)["valid"])

    def test_lf11_quick_to_standard_to_deep_authority_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf11"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            p1 = proj / "docs" / "core_notes.pdf"
            p2 = proj / "docs" / "code_guide.md"
            _make_pdf(p1, ["Page 1 primary foundation.", "Page 2 primary math."])
            p2.parent.mkdir(parents=True, exist_ok=True)
            p2.write_text("# Code Guide\nCore project conventions.\n", encoding="utf-8")
            h1, h2 = C.sha256_file(p1), C.sha256_file(p2)
            s_pri = _make_source("SRC-PRI", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/core_notes.pdf", content_hash=h1, pages_read=[1, 2], total_pages=2, extraction_method="pymupdf", topics=["cl"])
            s_pri2 = _make_source("SRC-PRI2", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/code_guide.md", content_hash=h2, topics=["cl"])
            s_sup = _make_source("SRC-SUP", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", local_path="", url="https://arxiv.org/abs/2404.00228", verification_status="ONLINE_VERIFIED", supported_local_topics=["cl"], primary_source_ids=["SRC-PRI"], topics=["cl"])

            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "cl.md").write_text("# CL\n[PRIMARY MATERIAL] [VERIFIED FACT] SRC-PRI SRC-PRI2.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_pri2, s_sup]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Primary method.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-PRI", "source_content_hash": h1, "location": "p. 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "CLM-2", "claim_category": "IMPLEMENTATION_DETAIL", "claim_text": "Primary implementation.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ2"], "evidence": [{"source_id": "SRC-PRI2", "source_content_hash": h2, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            _make_skill(proj, "domain-cl-lf", body_extra="Use SRC-PRI and SRC-PRI2 in .domain-kb/topics/cl.md.")
            (proj / ".agents" / "skills" / "domain-cl-lf" / "user_notes.md").write_text("My personal notes.\n", encoding="utf-8")
            DKC.take_snapshot(proj, explicit_skills=["domain-cl-lf"], adopt_new=True)

            RP.init_plan(proj, depth="QUICK", modes=["C"], core_topics=["cl"], research_questions=["RQ1: Method", "RQ2: Code"], core_source_ids=["SRC-PRI", "SRC-PRI2"], primary_source_ids=["SRC-PRI", "SRC-PRI2"], required_primary_source_ids=["SRC-PRI"])
            RP.record_progress(proj, completed_unit="RQ1: Method", sources_delta=2, pages_delta=2)
            RP.record_progress(proj, completed_unit="RQ2: Code")
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "QUICK_COMPLETE")

            up_std = RP.upgrade_depth(proj, target_depth="STANDARD")
            self.assertIn("SRC-PRI", up_std["reused_sources"])
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "STANDARD_COMPLETE")

            up_deep = RP.upgrade_depth(proj, target_depth="DEEP")
            self.assertEqual(up_deep["status"], "UPGRADED")
            _, st_deep = RP._load_research_state(proj)
            self.assertNotIn("SRC-SUP", st_deep["local_foundation"]["primary_source_ids"])
            self.assertEqual(RP.validate_depth_completion(proj)["completion_status"], "DEEP_COMPLETE")
            self.assertTrue((proj / ".agents" / "skills" / "domain-cl-lf" / "user_notes.md").is_file())

    def test_lf12_new_local_documents_invalidating_supplementary_claims(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf12"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            d1 = proj / "docs" / "spec.md"
            d1.parent.mkdir(parents=True)
            d1.write_text("# Spec v1\nclock = 40MHz\n", encoding="utf-8")
            h1 = C.sha256_file(d1)
            s_pri = _make_source("SRC-PRI", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/spec.md", content_hash=h1, topics=["clock"])
            s_sup = _make_source("SRC-SUP", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.example.org/clock", verification_status="ONLINE_VERIFIED", supported_local_topics=["clock"], primary_source_ids=["SRC-PRI"], topics=["clock"])
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "clk.md").write_text("# Clock\n[PRIMARY MATERIAL] SRC-PRI [SUPPLEMENTARY] SRC-SUP.\n", encoding="utf-8")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_sup]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-SUP", "claim_category": "METHOD_DETAIL", "claim_text": "External advice assuming 40MHz.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "primary_source_ids": ["SRC-PRI"], "supplementary_source_ids": ["SRC-SUP"], "evidence": [{"source_id": "SRC-SUP", "location": "Sec 2", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            _make_skill(proj, "domain-clk-skill", body_extra="Use SRC-PRI and SRC-SUP.")
            DKC.take_snapshot(proj, explicit_skills=["domain-clk-skill"], adopt_new=True)
            RP.init_plan(proj, depth="STANDARD", modes=["E"], core_topics=["clock"], research_questions=["RQ1: Clock"], core_source_ids=["SRC-PRI"], primary_source_ids=["SRC-PRI"])

            # Modify local spec and add a new local override doc
            d1.write_text("# Spec v2\nclock = 80MHz\n", encoding="utf-8")
            (proj / "docs" / "new_errata.md").write_text("# New Local Errata\nOverrides clock limits.\n", encoding="utf-8")
            diff = DKC.diff_changes(proj)
            self.assertTrue(diff["stale_supplementary_mappings"])
            self.assertIn("SRC-SUP", [m["source_id"] for m in diff["stale_supplementary_mappings"]])
            self.assertTrue(diff["reassess_supplementary_sources"])
            up = RP.upgrade_depth(proj, target_depth="STANDARD")
            self.assertIn("CLM-SUP", up["invalidated_claims"])

    def test_lf13_vietnamese_prompts_with_and_without_diacritics(self) -> None:
        r_acc = RP.select_depth_and_route("Tạo skill DEEP cho môn Thiết kế Mạch số")
        r_unacc = RP.select_depth_and_route("Tao skill DEEP cho mon Thiet ke Mach so")
        self.assertEqual(r_acc["depth"], r_unacc["depth"])
        self.assertEqual(r_acc["modes"], r_unacc["modes"])

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf13"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            doc = proj / "docs" / "dld.md"
            doc.parent.mkdir(parents=True)
            doc.write_text("# Thiết kế Mạch số\nĐộ lệch xung nhịp.\n", encoding="utf-8")
            hd = C.sha256_file(doc)
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/dld.md", content_hash=hd, topics=["mạch số"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "topics" / "dld.md").write_text("# Thiết kế Mạch số\n[PRIMARY MATERIAL] [VERIFIED FACT] Định nghĩa độ lệch xung nhịp (SRC-01).\n", encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                a1 = BKI.search_index(proj, "Định nghĩa độ lệch xung nhịp", force_fallback=fb)
                a2 = BKI.search_index(proj, "Dinh nghia do lech xung nhip", force_fallback=fb)
                self.assertEqual(a1["answerability"], "ANSWERABLE")
                self.assertEqual(a1["results"][0]["chunk_id"], a2["results"][0]["chunk_id"])

    def test_lf14_primary_materials_marked_unread_or_partially_reviewed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf14"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            pri = proj / "docs" / "primary.pdf"
            _make_pdf(pri, ["Page 1 primary.", "Page 2 primary."])
            hp = C.sha256_file(pri)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "t.md").write_text("# T\n[VERIFIED FACT] EXT-01.\n", encoding="utf-8")

            # 10 FULL_REVIEWED external refs CANNOT compensate for an UNREAD or PARTIALLY_REVIEWED required primary source
            sources = [
                _make_source("SRC-PRI", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/primary.pdf", content_hash=hp, verification_status="PARTIALLY_VERIFIED", extraction_status="READ_PARTIAL", semantic_review_status="UNREVIEWED", pages_read=[1], total_pages=2, extraction_method="pymupdf", topics=["logic"], limitations="Unread/unreviewed primary material.")
            ]
            for i in range(1, 11):
                sources.append(
                    _make_source(f"EXT-{i:02d}", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", local_path="", url=f"https://arxiv.org/abs/2401.{10000+i}", verification_status="ONLINE_VERIFIED", supported_local_topics=["logic"], primary_source_ids=["SRC-PRI"], topics=["logic"])
                )
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_text": "Ext claim.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "EXT-01", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["logic"], research_questions=["RQ1: Logic"], core_source_ids=["EXT-01"], primary_source_ids=["SRC-PRI"], required_primary_source_ids=["SRC-PRI"])
            RP.record_progress(proj, completed_unit="RQ1: Logic", sources_delta=10, pages_delta=20)
            comp = RP.validate_depth_completion(proj)
            self.assertFalse(comp["ready"], "10 external sources must NOT compensate for unread/unreviewed required primary source!")

            # Also partially reviewed primary PDF (1/2 pages, PARTIALLY_REVIEWED) must block DEEP_COMPLETE even with 10 FULL_REVIEWED externals
            sources[0] = _make_source("SRC-PRI", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/primary.pdf", content_hash=hp, verification_status="PARTIALLY_VERIFIED", extraction_status="READ_PARTIAL", semantic_review_status="PARTIALLY_REVIEWED", pages_read=[1], total_pages=2, extraction_method="pymupdf", topics=["logic"], limitations="Only page 1 reviewed.")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            RP.init_plan(proj, depth="DEEP", modes=["B"], core_topics=["logic"], research_questions=["RQ1: Logic"], core_source_ids=["EXT-01", "EXT-02"], primary_source_ids=["SRC-PRI"], required_primary_source_ids=["SRC-PRI"], force_reset=True)
            RP.record_progress(proj, completed_unit="RQ1: Logic", sources_delta=10, pages_delta=21)
            comp_deep = RP.validate_depth_completion(proj)
            self.assertFalse(comp_deep["ready"], "Partially reviewed primary PDF must block DEEP_COMPLETE!")

    def test_lf15_duplicate_external_sources_attempting_to_dominate_retrieval(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf15"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            lora_doc = proj / "docs" / "lora_primary.md"
            lora_doc.parent.mkdir(parents=True)
            lora_doc.write_text("# LoRA Local Spec\nPrimary LoRA adapter setup.\n", encoding="utf-8")
            pri = _make_source("SRC-PRI", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/lora_primary.md", content_hash=C.sha256_file(lora_doc), topics=["lora"])
            sources = [pri]
            ext_md = ["# Duplicate External Mirrors\n"]
            for i in range(1, 16):
                sid = f"DUP-{i:02d}"
                sources.append(
                    _make_source(sid, title=f"Mirror {i}", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", canonical_work_id="work-mirror-lora", local_path="", url=f"https://arxiv.org/abs/2404.00228v{i}", verification_status="ONLINE_VERIFIED", supported_local_topics=["lora"], primary_source_ids=["SRC-PRI"], topics=["lora"])
                )
                ext_md.append(f"<!-- source_role: SUPPLEMENTARY_ACADEMIC -->\n## LoRA Mirror Note {i}\n[SUPPLEMENTARY] [VERIFIED FACT] LoRA low rank adapter mirror summary ({sid}).\n")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            (kb / "topics" / "primary.md").write_text(
                "<!-- source_role: PRIMARY_USER_MATERIAL -->\n# LoRA Local Primary\n"
                "[PRIMARY MATERIAL] [VERIFIED FACT] LoRA low rank adapter primary specification (SRC-PRI).\n",
                encoding="utf-8",
            )
            (kb / "topics" / "ext_dups.md").write_text("\n".join(ext_md), encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "LoRA low rank adapter", limit=5, force_fallback=fb)
                self.assertEqual(res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                dup_hits = [r for r in res["results"] if r["rel_path"] == "topics/ext_dups.md"]
                self.assertLessEqual(len(dup_hits), 1, f"Duplicate external work flooded top-k on fb={fb}: {res}")
                self.assertGreater(res["deduplicated_external_count"], 0)

if __name__ == "__main__":
    unittest.main()
