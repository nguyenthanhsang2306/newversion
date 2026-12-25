"""5.0.0-db3 review fixes LF-03, LF-04, and LF-05."""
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


class TestDb3ReviewFixesLF01ToLF05Part2(ClockProjectMixin, unittest.TestCase):
    def test_lf03_statement_level_primary_material_citations_and_instructions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1) Bad statement in SKILL.md citing EXT-01 despite SRC-01 in registry
            proj1 = Path(td) / "lf03_bad_skill"
            self._setup_clock_project(proj1)
            _make_skill(
                proj1,
                "domain-clock-bad1",
                body_extra="[PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew convention follows rule B (EXT-01).",
            )
            v1 = VGS.validate_project_skills(proj1, skill_filter="domain-clock-bad1")
            self.assertFalse(v1["valid"])
            self.assertFalse(v1["evidence_eligible"])
            self.assertTrue(any("EXT-01" in e for e in v1["results"][0]["evidence_errors"]), v1)

            # 2) Bad statement in references/timing.md
            proj2 = Path(td) / "lf03_bad_ref"
            self._setup_clock_project(proj2)
            sd2 = _make_skill(proj2, "domain-clock-bad2", body_extra="See [timing reference](./references/timing.md) and SRC-01.")
            (sd2 / "references").mkdir(parents=True, exist_ok=True)
            (sd2 / "references" / "timing.md").write_text(
                "# Timing Reference\n[PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew uses rule B (EXT-01).\n",
                encoding="utf-8",
            )
            v2 = VGS.validate_project_skills(proj2, skill_filter="domain-clock-bad2")
            self.assertFalse(v2["valid"])
            self.assertFalse(v2["evidence_eligible"])
            self.assertTrue(any("timing.md" in e and "EXT-01" in e for e in v2["results"][0]["evidence_errors"]), v2)

            # 3) Uncited [PRIMARY MATERIAL] statement
            proj3 = Path(td) / "lf03_uncited"
            self._setup_clock_project(proj3)
            _make_skill(
                proj3,
                "domain-clock-uncited",
                body_extra="Cite SRC-01.\n[PRIMARY MATERIAL] Course clock skew convention is rule A without citing any source.",
            )
            v3 = VGS.validate_project_skills(proj3, skill_filter="domain-clock-uncited")
            self.assertFalse(v3["evidence_eligible"])

            # 4) Mixed primary + supplementary citations on a single [PRIMARY MATERIAL] statement
            proj4 = Path(td) / "lf03_mixed_stmt"
            self._setup_clock_project(proj4)
            _make_skill(
                proj4,
                "domain-clock-mixed",
                body_extra="[PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew rule A (SRC-01) and external note (EXT-01).",
            )
            v4 = VGS.validate_project_skills(proj4, skill_filter="domain-clock-mixed")
            self.assertFalse(v4["evidence_eligible"])

            # 5) Positive: valid statements + formatting instructions + backticks + fenced examples
            proj5 = Path(td) / "lf03_pos"
            self._setup_clock_project(proj5)
            _make_skill(
                proj5,
                "domain-clock-good",
                body_extra=(
                    "Use `[PRIMARY MATERIAL]` tags for user material only.\n"
                    "Format example: [PRIMARY MATERIAL] <claim> (<SRC-ID>)\n"
                    "```markdown\n[PRIMARY MATERIAL] Sample snippet (EXT-01)\n```\n"
                    "- [PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew follows rule A (SRC-01).\n"
                    "- [SUPPLEMENTARY] [VERIFIED FACT] External timing note (EXT-01).\n"
                ),
            )
            v5 = VGS.validate_project_skills(proj5, skill_filter="domain-clock-good")
            self.assertTrue(v5["valid"], v5)
            self.assertTrue(v5["evidence_eligible"], v5)

            # 6) Positive no-primary skill: 0 primary sources, formatting instruction only
            proj6 = Path(td) / "lf03_nopri"
            _init_git_repo(proj6)
            GP.apply_git_exclude(proj6)
            kb6 = proj6 / ".domain-kb"
            (kb6 / "topics").mkdir(parents=True)
            ext_only = _make_source(
                "EXT-01",
                title="External Clock Skew",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/reference",
                verification_status="ONLINE_VERIFIED",
                topics=["clock skew"],
            )
            (kb6 / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [ext_only]}), encoding="utf-8")
            (kb6 / "topics" / "ext.md").write_text("# Clock Skew\n[SUPPLEMENTARY] [VERIFIED FACT] Clock skew guide (EXT-01).\n", encoding="utf-8")
            _make_skill(
                proj6,
                "domain-clock-nopri",
                body_extra="1. Nội dung theo tài liệu của bạn ([PRIMARY MATERIAL])\n- [SUPPLEMENTARY] [VERIFIED FACT] External clock skew reference (EXT-01).",
            )
            v6 = VGS.validate_project_skills(proj6, skill_filter="domain-clock-nopri")
            self.assertTrue(v6["valid"], v6)
            self.assertTrue(v6["evidence_eligible"], v6)

    def test_lf04_cli_required_primary_topics_completion_and_legacy_checkpoints(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1) CLI exposure + missing topic at QUICK, STANDARD, DEEP
            for depth in ("QUICK", "STANDARD", "DEEP"):
                proj = Path(td) / f"lf04_{depth.lower()}"
                _, v_miss = self._setup_clock_project(
                    proj,
                    depth=depth,
                    required_primary_topics=["clock skew", "asynchronous reset"],
                )
                with self.subTest(depth=depth, stage="missing"):
                    self.assertFalse(v_miss["ready"], v_miss)
                    self.assertIn("asynchronous reset", v_miss["missing_required_primary_topics"])
                    self.assertIn("asynchronous reset", v_miss["primary_coverage"]["missing_required_primary_topics"])

            # Test CLI init-plan --required-primary-topics + external source non-satisfaction + valid satisfaction
            proj_cli = Path(td) / "lf04_cli"
            _init_git_repo(proj_cli)
            GP.apply_git_exclude(proj_cli)
            doc1 = proj_cli / "slides.md"
            doc1.write_text("# Timing\nClock skew rule A.\n", encoding="utf-8")
            h1 = C.sha256_file(doc1)
            kb_cli = proj_cli / ".domain-kb"
            (kb_cli / "topics").mkdir(parents=True)
            (kb_cli / "topics" / "main.md").write_text("# Main\n[PRIMARY MATERIAL] SRC-01.\n", encoding="utf-8")
            src1 = _make_source(
                "SRC-01",
                source_type="UNIVERSITY_MATERIAL",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="LOCAL_USER_PROVIDED",
                local_path="slides.md",
                content_hash=h1,
                topics=["clock skew"],
            )
            ext_rst = _make_source(
                "EXT-RST",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/reset",
                verification_status="ONLINE_VERIFIED",
                topics=["asynchronous reset"],
                supported_local_topics=["clock skew"],
                primary_source_ids=["SRC-01"],
            )
            (kb_cli / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [src1, ext_rst]}), encoding="utf-8")
            (kb_cli / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-01",
                                "claim_category": "GENERAL_CONCEPT",
                                "claim_type": "VERIFIED_FACT",
                                "claim_text": "Clock skew rule A.",
                                "research_question_ids": ["RQ1"],
                                "supported_local_topics": ["clock skew"],
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            },
                            {
                                "claim_id": "CLM-EXT",
                                "claim_category": "GENERAL_CONCEPT",
                                "claim_type": "VERIFIED_FACT",
                                "claim_text": "External asynchronous reset explanation.",
                                "research_question_ids": ["RQ1"],
                                "supported_local_topics": ["asynchronous reset"],
                                "evidence": [{"source_id": "EXT-RST", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rc = RP.main(
                [
                    "init-plan",
                    "--project-root",
                    str(proj_cli),
                    "--depth",
                    "STANDARD",
                    "--modes",
                    "B",
                    "--core-topics",
                    "clock skew",
                    "--research-questions",
                    "RQ1: Clock skew",
                    "--core-sources",
                    "SRC-01",
                    "--primary-sources",
                    "SRC-01",
                    "--required-primary-sources",
                    "SRC-01",
                    "--required-primary-topics",
                    "clock skew,asynchronous reset",
                ]
            )
            self.assertEqual(rc, 0)
            _, st_cli = RP._load_research_state(proj_cli)
            self.assertEqual(st_cli["local_foundation"]["required_primary_topics"], ["clock skew", "asynchronous reset"])
            RP.record_progress(proj_cli, completed_unit="RQ1: Clock skew", sources_delta=2, documents_delta=2)
            # External source + external claim MUST NOT satisfy required_primary_topics
            v_ext_only = RP.validate_depth_completion(proj_cli)
            self.assertFalse(v_ext_only["ready"], v_ext_only)
            self.assertEqual(v_ext_only["missing_required_primary_topics"], ["asynchronous reset"])

            # Add eligible primary source + primary-backed claim for asynchronous reset -> MUST PASS
            doc2 = proj_cli / "reset_notes.md"
            doc2.write_text("# Reset\nAsynchronous reset recovery time.\n", encoding="utf-8")
            h2 = C.sha256_file(doc2)
            src2 = _make_source(
                "SRC-02",
                source_type="UNIVERSITY_MATERIAL",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="LOCAL_USER_PROVIDED",
                local_path="reset_notes.md",
                content_hash=h2,
                topics=["asynchronous reset"],
            )
            (kb_cli / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [src1, src2, ext_rst]}), encoding="utf-8")
            clms_ok = json.loads((kb_cli / "claims.json").read_text(encoding="utf-8"))
            clms_ok["claims"].append(
                {
                    "claim_id": "CLM-02",
                    "claim_category": "GENERAL_CONCEPT",
                    "claim_type": "VERIFIED_FACT",
                    "claim_text": "Asynchronous reset recovery requirement.",
                    "research_question_ids": ["RQ1"],
                    "supported_local_topics": ["asynchronous reset"],
                    "evidence": [{"source_id": "SRC-02", "source_content_hash": h2, "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                }
            )
            (kb_cli / "claims.json").write_text(json.dumps(clms_ok), encoding="utf-8")
            RP.record_progress(proj_cli, sources_delta=1, documents_delta=1)
            v_ok = RP.validate_depth_completion(proj_cli)
            self.assertTrue(v_ok["ready"], v_ok)
            self.assertEqual(v_ok["missing_required_primary_topics"], [])

            # Legacy checkpoint lacking required_primary_topics must load & stay valid without fabricating mappings
            proj_leg = Path(td) / "lf04_legacy"
            self._setup_clock_project(
                proj_leg,
                core_topics=["clock skew", "legacy unmapped topic"],
                required_primary_topics=[],
            )
            rs_path = proj_leg / ".domain-kb" / "research-state.json"
            rs_data = json.loads(rs_path.read_text(encoding="utf-8"))
            rs_data["policy_version"] = "5.0.0-db2"
            rs_data["local_foundation"].pop("required_primary_topics", None)
            rs_path.write_text(json.dumps(rs_data), encoding="utf-8")
            v_leg = RP.validate_depth_completion(proj_leg)
            self.assertTrue(v_leg["ready"], v_leg)
            self.assertEqual(v_leg["primary_coverage"]["required_primary_topics"], [])

    def test_lf05_gap_resolution_off_topic_exclusion_and_no_primary_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1) Unknown gap GAP-404 on off-topic source -> warns UNRESOLVED_GAP_ID & OFF_TOPIC_EXTERNAL_DRIFT, fails completion
            proj_gap404 = Path(td) / "lf05_404"
            info404, v404 = self._setup_clock_project(
                proj_gap404,
                sources=None,
                claims=[],
            )
            off_src = _make_source(
                "EXT-01",
                title="Marine Notes",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/marine",
                verification_status="ONLINE_VERIFIED",
                topics=["marine biology"],
                supported_local_topics=[],
                primary_source_ids=[],
                knowledge_gap_ids=["GAP-404"],
            )
            (proj_gap404 / ".domain-kb" / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [info404["SRC-01"], off_src]}),
                encoding="utf-8",
            )
            (proj_gap404 / ".domain-kb" / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-OFF",
                                "claim_category": "GENERAL_CONCEPT",
                                "claim_type": "VERIFIED_FACT",
                                "claim_text": "Marine biology fact.",
                                "research_question_ids": ["RQ1"],
                                "evidence": [{"source_id": "EXT-01", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            vs404 = VS.validate_registry(proj_gap404 / ".domain-kb" / "source-registry.json", project_root=proj_gap404)
            self.assertIn("EXT-01", vs404["unlinked_supplementary_source_ids"])
            self.assertIn("EXT-01", vs404["invalid_gap_links"])
            self.assertTrue(any("UNRESOLVED_GAP_ID" in w for w in vs404["warnings"]), vs404["warnings"])
            comp404 = RP.validate_depth_completion(proj_gap404)
            self.assertFalse(comp404["ready"], comp404)

            # 2) Real gap GAP-01 ("clock skew") cited by off-topic "marine biology" source -> GAP_TOPIC_MISMATCH, blocked
            RP.record_gap(proj_gap404, gap_id="GAP-01", gap_type="MISSING_EXAMPLE", topic="clock skew", primary_source_ids=["SRC-01"], resolved=True)
            off_src["knowledge_gap_ids"] = ["GAP-01"]
            (proj_gap404 / ".domain-kb" / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [info404["SRC-01"], off_src]}),
                encoding="utf-8",
            )
            vs_mismatch = VS.validate_registry(proj_gap404 / ".domain-kb" / "source-registry.json", project_root=proj_gap404)
            self.assertIn("EXT-01", vs_mismatch["unlinked_supplementary_source_ids"])
            self.assertTrue(any("GAP_TOPIC_MISMATCH" in w for w in vs_mismatch["warnings"]), vs_mismatch["warnings"])
            self.assertFalse(RP.validate_depth_completion(proj_gap404)["ready"])

            # 3) Positive: Real gap resolution with prerequisite topic ("matrix eigenvalues") linked via primary_source_ids=["SRC-01"]
            proj_gap_ok = Path(td) / "lf05_gap_ok"
            info_ok, _ = self._setup_clock_project(proj_gap_ok)
            RP.record_gap(
                proj_gap_ok,
                gap_id="GAP-PREREQ",
                gap_type="MISSING_PREREQUISITE",
                topic="matrix eigenvalues",
                primary_source_ids=["SRC-01"],
                resolved=True,
            )
            ext_prereq = _make_source(
                "EXT-PREREQ",
                title="Linear Algebra Refresher",
                source_role="SUPPLEMENTARY_ACADEMIC",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://math.example.edu/eigenvalues",
                verification_status="ONLINE_VERIFIED",
                topics=["matrix eigenvalues"],
                knowledge_gap_ids=["GAP-PREREQ"],
            )
            (proj_gap_ok / ".domain-kb" / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [info_ok["SRC-01"], ext_prereq]}),
                encoding="utf-8",
            )
            clms_gap_ok = json.loads((proj_gap_ok / ".domain-kb" / "claims.json").read_text(encoding="utf-8"))
            clms_gap_ok["claims"].append(
                {
                    "claim_id": "CLM-PREREQ",
                    "claim_category": "GENERAL_CONCEPT",
                    "claim_type": "VERIFIED_FACT",
                    "claim_text": "Eigenvalues govern transition stability.",
                    "research_question_ids": ["RQ1"],
                    "knowledge_gap_ids": ["GAP-PREREQ"],
                    "evidence": [{"source_id": "EXT-PREREQ", "location": "Sec 2", "support_level": "DIRECTLY_SUPPORTED"}],
                }
            )
            (proj_gap_ok / ".domain-kb" / "claims.json").write_text(json.dumps(clms_gap_ok), encoding="utf-8")
            RP.record_progress(proj_gap_ok, sources_delta=1, documents_delta=1)
            vs_gap_ok = VS.validate_registry(proj_gap_ok / ".domain-kb" / "source-registry.json", project_root=proj_gap_ok)
            self.assertEqual(vs_gap_ok["unlinked_supplementary_source_ids"], [])
            self.assertEqual(vs_gap_ok["resolved_gap_links"].get("EXT-PREREQ"), ["GAP-PREREQ"])
            self.assertTrue(RP.validate_depth_completion(proj_gap_ok)["ready"])

            # 4) Positive: Extra unrelated supplementary doc MUST warn without blocking when valid evidence suffices
            ext_extra = _make_source(
                "EXT-EXTRA",
                title="Extraneous Marine Doc",
                source_role="SUPPLEMENTARY_COMMUNITY",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/marine-extra",
                verification_status="ONLINE_VERIFIED",
                topics=["marine biology"],
                supported_local_topics=[],
                primary_source_ids=[],
            )
            (proj_gap_ok / ".domain-kb" / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [info_ok["SRC-01"], ext_prereq, ext_extra]}),
                encoding="utf-8",
            )
            RP.record_progress(proj_gap_ok, sources_delta=1, documents_delta=1)
            comp_extra = RP.validate_depth_completion(proj_gap_ok)
            self.assertTrue(comp_extra["ready"], comp_extra)
            self.assertTrue(any("OFF_TOPIC_EXTERNAL_DRIFT" in w for w in comp_extra["warnings"]), comp_extra["warnings"])

            # 5) Positive & Negative: explicit no-primary workflow (no_primary_materials_disclosed=True)
            proj_nopri_ok = Path(td) / "lf05_nopri_ok"
            ext_on = _make_source(
                "EXT-01",
                title="External Clock Skew Guide",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/clock-skew",
                verification_status="ONLINE_VERIFIED",
                topics=["clock skew"],
            )
            self._setup_clock_project(
                proj_nopri_ok,
                sources=[ext_on],
                topics_files={"topics/ext.md": "# Clock Skew\n[SUPPLEMENTARY] [VERIFIED FACT] Clock skew guide (EXT-01).\n"},
                claims=[
                    {
                        "claim_id": "CLM-ON",
                        "claim_category": "GENERAL_CONCEPT",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Clock skew definition from official guide.",
                        "research_question_ids": ["RQ1"],
                        "evidence": [{"source_id": "EXT-01", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    }
                ],
                core_source_ids=["EXT-01"],
                primary_source_ids=[],
                required_primary_source_ids=[],
                required_primary_topics=[],
                no_primary_disclosed=True,
            )
            comp_nopri_ok = RP.validate_depth_completion(proj_nopri_ok)
            self.assertTrue(comp_nopri_ok["ready"], comp_nopri_ok)

            proj_nopri_bad = Path(td) / "lf05_nopri_bad"
            ext_off_nopri = _make_source(
                "EXT-OFF",
                title="Marine Biology",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                local_path="",
                url="https://docs.example.org/marine",
                verification_status="ONLINE_VERIFIED",
                topics=["marine biology"],
            )
            self._setup_clock_project(
                proj_nopri_bad,
                sources=[ext_off_nopri],
                topics_files={"topics/ext.md": "# Marine\n[SUPPLEMENTARY] [VERIFIED FACT] Marine note (EXT-OFF).\n"},
                claims=[
                    {
                        "claim_id": "CLM-OFF2",
                        "claim_category": "GENERAL_CONCEPT",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Marine biology note.",
                        "research_question_ids": ["RQ1"],
                        "evidence": [{"source_id": "EXT-OFF", "location": "Sec 1", "support_level": "DIRECTLY_SUPPORTED"}],
                    }
                ],
                core_source_ids=["EXT-OFF"],
                primary_source_ids=[],
                required_primary_source_ids=[],
                required_primary_topics=[],
                no_primary_disclosed=True,
            )
            comp_nopri_bad = RP.validate_depth_completion(proj_nopri_bad)
            self.assertFalse(comp_nopri_bad["ready"], comp_nopri_bad)

if __name__ == "__main__":
    unittest.main()
