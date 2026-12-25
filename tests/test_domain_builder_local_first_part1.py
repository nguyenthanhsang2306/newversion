"""Local-First Knowledge Policy scenarios 01-08."""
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


class TestLocalFirstPolicy15ScenariosPart1(unittest.TestCase):
    def test_lf01_one_local_textbook_vs_twenty_external_references(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf01"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            tb = proj / "course" / "textbook.md"
            tb.parent.mkdir(parents=True)
            tb.write_text("# Digital Logic Textbook\nKarnaugh map minimization procedure.\n", encoding="utf-8")
            ht = C.sha256_file(tb)
            sources = [
                _make_source("SRC-LOCAL", title="Course Textbook", source_type="UNIVERSITY_MATERIAL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", authority_scope="COURSE_CANONICAL", local_path="course/textbook.md", content_hash=ht, topics=["karnaugh map"])
            ]
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "topics" / "local_kmap.md").write_text(
                "# Karnaugh Map Course Method\n[PRIMARY MATERIAL] [VERIFIED FACT] Textbook Karnaugh map grouping rules (SRC-LOCAL).\n",
                encoding="utf-8",
            )
            ext_lines = ["# External Notes\n"]
            for i in range(1, 21):
                sid = f"EXT-{i:02d}"
                sources.append(
                    _make_source(sid, title=f"External Ref {i}", source_type="OFFICIAL_DOCUMENTATION", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url=f"https://docs.example.org/kmap_{i}", verification_status="ONLINE_VERIFIED", supported_local_topics=["karnaugh map"], primary_source_ids=["SRC-LOCAL"], topics=["karnaugh map"])
                )
                ext_lines.append(f"## External K-map Note {i}\n[SUPPLEMENTARY] [VERIFIED FACT] Karnaugh map note {i} ({sid}).\n")
            (kb / "topics" / "ext_kmap.md").write_text("\n".join(ext_lines), encoding="utf-8")
            # Also add an irrelevant partial local note with only "karnaugh"
            (kb / "topics" / "irrelevant_local.md").write_text(
                "# Unrelated History\n[PRIMARY MATERIAL] [VERIFIED FACT] Brief mention of Karnaugh biography (SRC-LOCAL).\n",
                encoding="utf-8",
            )
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "Karnaugh map minimization procedure", limit=5, force_fallback=fb)
                self.assertGreaterEqual(res["count"], 1)
                self.assertEqual(res["results"][0]["rel_path"], "topics/local_kmap.md", f"fb={fb}: {res}")
                self.assertEqual(res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                # Irrelevant partial local biography must NOT outrank relevant full-match note
                res_min = BKI.search_index(proj, "Karnaugh map grouping rules", limit=3, force_fallback=fb)
                self.assertEqual(res_min["results"][0]["rel_path"], "topics/local_kmap.md")

    def test_lf02_lecturer_notation_conflicting_with_standard_notation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf02"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            slides = proj / "course" / "lecturer_slides.md"
            slides.parent.mkdir(parents=True)
            slides.write_text("# Lecturer Timing\nT_skew = t_launch - t_capture.\n", encoding="utf-8")
            hs = C.sha256_file(slides)
            s_loc = _make_source("SRC-LEC", title="Lecturer Slides", source_type="UNIVERSITY_MATERIAL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", authority_scope="COURSE_CANONICAL", conflict_status="NOTATION_OR_CONVENTION_DIFF", conflict_with=["SRC-STD"], local_path="course/lecturer_slides.md", content_hash=hs, topics=["clock skew"], limitations="Lecturer defines opposite sign vs standard textbook.")
            s_std = _make_source("SRC-STD", title="Standard Textbook", source_type="PEER_REVIEWED", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", conflict_status="NOTATION_OR_CONVENTION_DIFF", conflict_with=["SRC-LEC"], local_path="", url="https://ocw.mit.edu/logic", verification_status="ONLINE_VERIFIED", supported_local_topics=["clock skew"], primary_source_ids=["SRC-LEC"], topics=["clock skew"], limitations="Standard textbook uses t_capture - t_launch.")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_loc, s_std]}), encoding="utf-8")
            (kb / "conflicts.md").write_text("# Conflicts\n[CONFLICT] T_skew sign differs: SRC-LEC (course canonical) vs SRC-STD.\n", encoding="utf-8")
            (kb / "topics" / "timing.md").write_text(
                "<!-- source_role: PRIMARY_USER_MATERIAL -->\n# Clock Skew Convention\n"
                "[PRIMARY MATERIAL] [DOCUMENTED REQUIREMENT] Course exam uses T_skew = t_launch - t_capture (SRC-LEC).\n"
                "[SUPPLEMENTARY] [CONFLICT] Standard text uses t_capture - t_launch (SRC-STD).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "Clock skew convention T_skew", limit=3, force_fallback=fb)
                self.assertEqual(res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                self.assertTrue(res["active_conflicts"], f"Expected conflict surfaced on fb={fb}")

    def test_lf03_local_slides_missing_mathematical_derivation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf03"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            sl = proj / "slides.md"
            sl.write_text("# Backprop\nGradient update rule without full Jacobian proof.\n", encoding="utf-8")
            hs = C.sha256_file(sl)
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["backprop"], primary_source_ids=["SRC-SLIDE"])
            gap = RP.record_gap(proj, gap_id="GAP-01", gap_type="MISSING_DERIVATION", topic="backprop", description="Local slides omit chain-rule derivation.")
            self.assertEqual(gap["gap_type"], "MISSING_DERIVATION")
            s1 = _make_source("SRC-SLIDE", source_type="UNIVERSITY_MATERIAL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="slides.md", content_hash=hs, topics=["backprop"])
            s2 = _make_source("SRC-BOOK", source_type="PEER_REVIEWED", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", local_path="", url="https://deeplearningbook.org/ch6", verification_status="ONLINE_VERIFIED", supported_local_topics=["backprop"], knowledge_gap_ids=["GAP-01"], primary_source_ids=["SRC-SLIDE"], topics=["backprop"])
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s1, s2]}, project_root=proj)
            self.assertTrue(reg_res["valid"])
            self.assertEqual(reg_res["unlinked_supplementary_source_ids"], [])
            clm_res = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-DER",
                            "claim_category": "FORMULA",
                            "claim_text": "Derived chain rule Jacobian.",
                            "claim_type": "INFERENCE",
                            "distinction_tag": "[DERIVED]",
                            "supported_local_topics": ["backprop"],
                            "knowledge_gap_ids": ["GAP-01"],
                            "primary_source_ids": ["SRC-SLIDE"],
                            "supplementary_source_ids": ["SRC-BOOK"],
                            "evidence": [{"source_id": "SRC-BOOK", "location": "Chapter 6.5", "support_level": "DERIVED"}],
                        }
                    ],
                },
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertTrue(clm_res["valid"], clm_res["errors"])

    def test_lf04_external_sources_introducing_unrelated_topics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf04"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            doc = proj / "notes.md"
            doc.write_text("# FSM\nMoore and Mealy finite state machines.\n", encoding="utf-8")
            hd = C.sha256_file(doc)
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="notes.md", content_hash=hd, topics=["fsm"])
            s_off = _make_source("SRC-OFF", source_role="SUPPLEMENTARY_COMMUNITY", source_origin="EXTERNAL_REMOTE", local_path="", url="https://blog.example.org/quantum", verification_status="ONLINE_VERIFIED", topics=["quantum computing"], supported_local_topics=[], knowledge_gap_ids=[], primary_source_ids=[])
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_pri, s_off]}, project_root=proj)
            self.assertIn("SRC-OFF", reg_res["unlinked_supplementary_source_ids"])
            self.assertTrue(any("OFF_TOPIC_EXTERNAL_DRIFT" in w for w in reg_res["warnings"]), reg_res["warnings"])

    def test_lf05_outdated_local_docs_vs_current_official_docs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf05"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            old_local = proj / "idf4_guide.md"
            old_local.write_text("# Local Guide\nUses legacy ESP-IDF v4.4 API.\n", encoding="utf-8")
            hl = C.sha256_file(old_local)
            s_loc = _make_source("SRC-LOC", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", conflict_status="VERSION_OR_SCOPE_DIFF", conflict_with=["SRC-OFF"], local_path="idf4_guide.md", content_hash=hl, topics=["esp-idf"], limitations="Local note targets ESP-IDF v4.4.")
            s_cur = _make_source("SRC-OFF", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", conflict_status="VERSION_OR_SCOPE_DIFF", conflict_with=["SRC-LOC"], local_path="", url="https://docs.espressif.com/v5.3", verification_status="ONLINE_VERIFIED", supported_local_topics=["esp-idf"], primary_source_ids=["SRC-LOC"], topics=["esp-idf"], limitations="Current v5.3 replaces I2S camera path with LCD_CAM.")
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_loc, s_cur]}, project_root=proj)
            self.assertTrue(reg_res["valid"])
            self.assertEqual(reg_res["sources_by_id"]["SRC-LOC"]["source_role"], "PRIMARY_USER_MATERIAL")
            self.assertEqual(len(reg_res["conflict_records"]), 2)

    def test_lf06_unsafe_local_hardware_recommendations(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf06"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            hw_note = proj / "wiring_note.md"
            hw_note.write_text("# Local Wiring Note\nConnect 5V TTL UART directly to ESP32-S3 GPIO and use GPIO35 on N16R8.\n", encoding="utf-8")
            hh = C.sha256_file(hw_note)
            s_loc = _make_source("SRC-LOC", source_type="PRIMARY_SOURCE", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", authority_scope="HARDWARE_CONFIGURATION", conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-DS"], local_path="wiring_note.md", content_hash=hh, topics=["esp32-s3"], limitations="Unsafe 5V and Octal PSRAM GPIO35 claim overridden by official datasheet.")
            s_ds = _make_source("SRC-DS", source_type="OFFICIAL_DOCUMENTATION", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", authority_scope="SAFETY_CONSTRAINT", conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOC"], local_path="", url="https://documentation.espressif.com/esp32-s3_datasheet_en.pdf", verification_status="ONLINE_VERIFIED", supported_local_topics=["esp32-s3"], primary_source_ids=["SRC-LOC"], topics=["esp32-s3"], limitations="Max VDDIO is 3.6V; GPIO33-37 reserved for Octal PSRAM.")
            reg_res = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_loc, s_ds]}, project_root=proj)
            self.assertIn("SRC-LOC", reg_res["safety_override_source_ids"])

            # Unsafe local hardware recommendation MUST NOT pass as VERIFIED_FACT
            bad_clm = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-UNSAFE",
                            "claim_category": "HARDWARE_REQUIREMENT",
                            "claim_text": "ESP32-S3 GPIO tolerates 5V and GPIO35 is free on N16R8.",
                            "claim_type": "VERIFIED_FACT",
                            "evidence": [{"source_id": "SRC-LOC", "source_content_hash": hh, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                        }
                    ],
                },
                reg_res["sources_by_id"],
                reg_res["eligibility_by_id"],
                reg_res["work_groups"],
            )
            self.assertFalse(bad_clm["valid"], "Unsafe hardware claim must be blocked from VERIFIED_FACT!")

            # Knowledge index must surface safety_warnings prominently
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_loc, s_ds]}), encoding="utf-8")
            (kb / "topics" / "gpio.md").write_text(
                "<!-- chunk_type: troubleshooting -->\n<!-- conflict_status: SAFETY_OVERRIDE_REQUIRED -->\n"
                "# ESP32-S3 GPIO35 and 5V Safety\n"
                "[CONFLICT] Local note suggested 5V/GPIO35 (SRC-LOC), overridden by datasheet 3.3V & Octal PSRAM constraint (SRC-DS).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "ESP32-S3 GPIO35 5V", limit=3, force_fallback=fb)
                self.assertTrue(res["safety_warnings"], f"Expected safety_warnings surfaced on fb={fb}")

    def test_lf07_local_implementation_differing_from_upstream_github(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf07"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            app = proj / "src" / "app.py"
            app.parent.mkdir(parents=True)
            app.write_text("def run(batch=16):\n    return batch\n", encoding="utf-8")
            ha = C.sha256_file(app)
            s_code = _make_source("SRC-CODE", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", authority_scope="PROJECT_IMPLEMENTATION", conflict_status="VERSION_OR_SCOPE_DIFF", conflict_with=["SRC-UP"], local_path="src/app.py", content_hash=ha, topics=["api"], limitations="Local pinned implementation uses batch=16.")
            s_up = _make_source("SRC-UP", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", conflict_status="VERSION_OR_SCOPE_DIFF", conflict_with=["SRC-CODE"], local_path="", url="https://github.com/org/repo", verification_status="ONLINE_VERIFIED", supported_local_topics=["api"], primary_source_ids=["SRC-CODE"], topics=["api"], limitations="Upstream main changed default to batch=32.")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_code, s_up]}), encoding="utf-8")
            (kb / "topics" / "api.md").write_text(
                "<!-- chunk_type: implementation -->\n# Local App Run Batch\n"
                "[PRIMARY MATERIAL] [VERIFIED FACT] Local implementation defaults to batch=16 (SRC-CODE).\n\n"
                "<!-- source_role: SUPPLEMENTARY_OFFICIAL -->\n<!-- conflict_status: VERSION_OR_SCOPE_DIFF -->\n"
                "# Upstream Run Batch\n"
                "[SUPPLEMENTARY] [CONFLICT] Upstream main changed default to batch=32 (SRC-UP).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "app run batch implementation", limit=2, force_fallback=fb)
                self.assertEqual(res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                self.assertTrue(res["active_conflicts"])

    def test_lf08_local_only_operation_without_internet_access(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "lf08"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            doc = proj / "notes.md"
            doc.write_text("# Local Notes\nOffline local definition of K-map.\n", encoding="utf-8")
            hd = C.sha256_file(doc)
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="notes.md", content_hash=hd, topics=["k-map"])
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps({"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "GENERAL_CONCEPT", "claim_text": "K-map minimizes Boolean terms.", "claim_type": "VERIFIED_FACT", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hd, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}]}),
                encoding="utf-8",
            )
            (kb / "topics" / "kmap.md").write_text("# K-Map\n[PRIMARY MATERIAL] [VERIFIED FACT] Offline local K-map definition (SRC-01).\n", encoding="utf-8")
            RP.init_plan(proj, depth="QUICK", modes=["B"], core_topics=["k-map"], research_questions=["RQ1: K-map"], core_source_ids=["SRC-01"], primary_source_ids=["SRC-01"], required_primary_source_ids=["SRC-01"], local_only=True)
            gate = RP.evaluate_external_research_gate(proj, explicit_external_request=True)
            self.assertFalse(gate["external_search_allowed"])
            RP.record_progress(proj, completed_unit="RQ1: K-map", sources_delta=1, pages_delta=0)
            comp = RP.validate_depth_completion(proj)
            self.assertTrue(comp["ready"], comp["blockers"])
            BKI.build_index(proj)
            res = BKI.search_index(proj, "K-map", scope="local_only")
            self.assertEqual(res["scope"], "local_only")
            self.assertEqual(res["supplementary_result_count"], 0)
            self.assertGreaterEqual(res["primary_result_count"], 1)

if __name__ == "__main__":
    unittest.main()
