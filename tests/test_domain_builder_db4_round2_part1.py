"""Codex db4 Round 2 remediation tests r2_01 to r2_09."""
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


class TestCodexDb4Round2RemediationPart1(unittest.TestCase):
    def test_r2_01_local_provenance_downloaded_and_null_booleans(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_01"
            (proj / "docs").mkdir(parents=True)
            real_f = proj / "docs" / "real.md"
            real_f.write_text("# Real Local Notes\nRule.\n", encoding="utf-8")
            h_real = C.sha256_file(real_f)

            # Negative 1: LOCAL_USER_PROVIDED + ONLINE_VERIFIED + missing local file -> refused
            s_miss = _make_source("SRC-MISS", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", verification_status="ONLINE_VERIFIED", local_path="docs/missing-in-RAM.md", url="https://docs.python.org/ref")
            self.assertFalse(E.is_valid_primary_source(s_miss))
            reg_miss = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_miss]}, project_root=proj)
            self.assertFalse(reg_miss["valid"])
            self.assertTrue(any("ONLINE_VERIFIED" in e for e in reg_miss["errors"]), reg_miss["errors"])

            # Negative 2: LOCAL_USER_PROVIDED + downloaded_from_url -> refused
            s_dl = _make_source("SRC-DL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/real.md", content_hash=h_real)
            s_dl["downloaded_from_url"] = "https://docs.python.org/spec"
            self.assertFalse(E.is_valid_primary_source(s_dl))
            reg_dl = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_dl]}, project_root=proj)
            self.assertFalse(reg_dl["valid"])
            self.assertTrue(any("downloaded_from_url" in e for e in reg_dl["errors"]), reg_dl["errors"])

            # Negative 3: JSON null on boolean fields -> refused
            s_nulls = _make_source("SRC-NULL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/real.md", content_hash=h_real)
            s_nulls["user_designated_primary"] = None
            s_nulls["generated_by_ai"] = None
            s_nulls["historical_use_only"] = None
            s_nulls["conflict_details"] = {"safety_critical": None}
            reg_null = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_nulls]}, project_root=proj)
            self.assertFalse(reg_null["valid"])
            err_n = "\n".join(reg_null["errors"])
            for bf in ("user_designated_primary", "generated_by_ai", "historical_use_only", "safety_critical"):
                self.assertIn(bf, err_n)

            # Positive control: genuine LOCAL_VERIFIED local file passes
            s_ok = _make_source("SRC-OK", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/real.md", content_hash=h_real)
            self.assertTrue(E.is_valid_primary_source(s_ok))
            reg_ok = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_ok]}, project_root=proj)
            self.assertTrue(reg_ok["valid"], reg_ok["errors"])

    def test_r2_02_multi_backtick_inline_code_citation_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_02"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary timing constraint.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/ext", verification_status="ONLINE_VERIFIED", topics=["timing"], supported_local_topics=["timing"], primary_source_ids=["SRC-01"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}), encoding="utf-8")

            # Negative: pure backticked `SRC-01` followed later by `x` must NOT swallow `[SUPPLEMENTARY] EXT-01`
            (kb / "topics" / "mixed.md").write_text("# Mixed\ntimingmix `SRC-01` [SUPPLEMENTARY] EXT-01 `x`\n", encoding="utf-8")
            # Positive control: pure backticked `SRC-01` without supplementary stays pure primary
            (kb / "topics" / "pure.md").write_text("# Pure\ntimingpure constraint from `SRC-01` with code `foo()`.\n", encoding="utf-8")
            BKI.build_index(proj)

            idx = json.loads((kb / "index.json").read_text(encoding="utf-8"))
            mix_c = next(c for c in idx["chunks"] if c["rel_path"] == "topics/mixed.md")
            pure_c = next(c for c in idx["chunks"] if c["rel_path"] == "topics/pure.md")
            self.assertEqual(mix_c["source_role"], "MIXED_PRIMARY_AND_SUPPLEMENTARY")
            self.assertEqual(pure_c["source_role"], "PRIMARY_USER_MATERIAL")

            for fb in (False, True):
                r_mix = BKI.search_index(proj, "timingmix", scope="local_only", force_fallback=fb)
                self.assertEqual(r_mix["answerability"], "INSUFFICIENT_KNOWLEDGE")
                self.assertEqual(r_mix["count"], 0)
                r_pure = BKI.search_index(proj, "timingpure", scope="local_only", force_fallback=fb)
                self.assertEqual(r_pure["answerability"], "ANSWERABLE")
                self.assertEqual(r_pure["results"][0]["chunk_id"], pure_c["chunk_id"])

            with self.assertRaises(ValueError) as ctx_f:
                BKI.fetch_chunk(proj, mix_c["chunk_id"], scope="local_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_f.exception))
            self.assertEqual(BKI.fetch_chunk(proj, pure_c["chunk_id"], scope="local_only")["status"], "FOUND")

    def test_r2_03_live_registry_search_and_metadata_only_fetch_scope(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_03"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary rule.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["bus"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri]}), encoding="utf-8")
            (kb / "topics" / "bus.md").write_text("# Bus\n[PRIMARY MATERIAL] Bus clock rule (SRC-01).\n", encoding="utf-8")
            BKI.build_index(proj)

            idx_p = kb / "index.json"
            idx_data = json.loads(idx_p.read_text(encoding="utf-8"))
            bus_c = next(c for c in idx_data["chunks"] if c["rel_path"] == "topics/bus.md")
            self.assertEqual(BKI.search_index(proj, "Bus clock rule", scope="local_only")["answerability"], "ANSWERABLE")

            # Mutate live registry so SRC-01 is AI-generated supplementary WITHOUT rebuilding index
            s_downgraded = _make_source("SRC-01", source_type="OFFICIAL_DOCUMENTATION", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="AI_GENERATED_ARTIFACT", generated_by_ai=True, local_path="", url="https://docs.python.org/bus", verification_status="ONLINE_VERIFIED", topics=["bus"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_downgraded]}), encoding="utf-8")
            for fb in (False, True):
                res_s = BKI.search_index(proj, "Bus clock rule", scope="local_only", force_fallback=fb)
                self.assertEqual(res_s["count"], 0)
                self.assertEqual(res_s["answerability"], "INSUFFICIENT_KNOWLEDGE")
            with self.assertRaises(ValueError) as ctx_fd:
                BKI.fetch_chunk(proj, bus_c["chunk_id"], scope="local_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_fd.exception))

            # Forged is_metadata_only=True on content chunk pretending primary while body cites EXT-01 -> blocked
            s_real = _make_source("SRC-REAL", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["bus"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/ext", verification_status="ONLINE_VERIFIED", topics=["bus"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_real, s_ext]}), encoding="utf-8")
            (kb / "topics" / "ext.md").write_text("# Ext\nExternal rule (EXT-01).\n", encoding="utf-8")
            BKI.build_index(proj)
            idx_data2 = json.loads(idx_p.read_text(encoding="utf-8"))
            ext_c = next(c for c in idx_data2["chunks"] if c["rel_path"] == "topics/ext.md")
            ext_c["is_metadata_only"] = True
            ext_c["source_role"] = "PRIMARY_USER_MATERIAL"
            ext_c["primary_source_ids"] = ["SRC-REAL"]
            ext_c["supplementary_source_ids"] = []
            ext_c["provenance_status"] = "PURE"
            idx_p.write_text(json.dumps(idx_data2), encoding="utf-8")
            conn = sqlite3.connect(str(kb / "kb.sqlite"))
            conn.execute(
                "UPDATE chunks SET is_metadata_only = 1, source_role = 'PRIMARY_USER_MATERIAL', "
                "primary_source_ids = '[\"SRC-REAL\"]', supplementary_source_ids = '[]', provenance_status = 'PURE' WHERE chunk_id = ?",
                (ext_c["chunk_id"],),
            )
            conn.commit()
            conn.close()
            with self.assertRaises(ValueError) as ctx_meta:
                BKI.fetch_chunk(proj, ext_c["chunk_id"], scope="local_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_meta.exception))

    def test_r2_04_multiple_safety_warnings_and_supplementary_tag_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_04"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary GPIO notes.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["gpio"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/ext", verification_status="ONLINE_VERIFIED", topics=["gpio"], supported_local_topics=["gpio"], primary_source_ids=["SRC-01"])
            s_ext["conflict_status"] = "SAFETY_OVERRIDE_REQUIRED"
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}), encoding="utf-8")
            (kb / "topics" / "pri.md").write_text("# GPIO\n[PRIMARY MATERIAL] Local gpio timing check (SRC-01).\n", encoding="utf-8")
            (kb / "topics" / "warn.md").write_text(
                "# GPIO\n"
                "[SUPPLEMENTARY] EXT-01 notes.\n"
                "[SAFETY WARNING] First caution: Do not exceed 3.6V.\n"
                "[SAFETY WARNING] Second caution: Do not energize. [SUPPLEMENTARY] Ordinary data.\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "gpio timing check", scope="local_only", force_fallback=fb)
                w_texts = [w["warning"] for w in res["safety_warnings"]]
                blob = "\n".join(w_texts)
                self.assertEqual(res["supplementary_result_count"], 0)
                self.assertIn("First caution: Do not exceed 3.6V.", blob)
                self.assertIn("Second caution: Do not energize.", blob)
                self.assertNotIn("Ordinary data", blob)

    def test_r2_05_required_primary_topic_requires_substantive_completion_claim(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_05"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary timing notes.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing", "other"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri]}), encoding="utf-8")

            # Negative 1: claim for "timing" carries unresolved gap G404 while unrelated claim CLM-02 is valid -> INCOMPLETE
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing margin 2ns.", "supported_local_topics": ["timing"], "knowledge_gap_ids": ["G404"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "CLM-02", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Other rule.", "supported_local_topics": ["other"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["timing"], primary_source_ids=["SRC-01"], required_primary_source_ids=["SRC-01"], required_primary_topics=["timing"], allow_unexcluded=True)
            RP.record_progress(proj, completed_unit="timing", sources_delta=1, documents_delta=1, allow_unexcluded=True)
            c_gap = RP.validate_depth_completion(proj)
            self.assertFalse(c_gap["ready"])
            self.assertIn("timing", c_gap["missing_required_primary_topics"])

            # Negative 2: OVERVIEW category for "timing" must also fail
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-OV", "claim_category": "OVERVIEW", "claim_type": "VERIFIED_FACT", "claim_text": "Overview of timing.", "supported_local_topics": ["timing"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "CLM-02", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Other rule.", "supported_local_topics": ["other"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            c_ov = RP.validate_depth_completion(proj)
            self.assertFalse(c_ov["ready"])
            self.assertIn("timing", c_ov["missing_required_primary_topics"])

            # Positive control: substantive completion-eligible claim for "timing" -> STANDARD_COMPLETE
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-OK", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing margin 2ns verified.", "supported_local_topics": ["timing"], "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            c_ok = RP.validate_depth_completion(proj)
            self.assertTrue(c_ok["ready"], c_ok["blockers"])
            self.assertEqual(c_ok["completion_status"], "STANDARD_COMPLETE")

    def test_r2_06_quick_rejects_retracted_and_unverified_sources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_06"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "ret.md").write_text("Retracted paper.\n", encoding="utf-8")
            hr = C.sha256_file(proj / "ret.md")
            s_ret = _make_source("SRC-RET", source_type="PEER_REVIEWED", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="ret.md", content_hash=hr, topics=["logic"])
            s_ret["publication_stage"] = "RETRACTED"
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/ok", verification_status="ONLINE_VERIFIED", topics=["logic"], supported_local_topics=["logic"], primary_source_ids=["SRC-RET"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_ret, s_ext]}), encoding="utf-8")
            RP.init_plan(proj, depth="QUICK", modes=["A"], core_topics=["logic"], primary_source_ids=["SRC-RET"], required_primary_source_ids=["SRC-RET"], required_primary_topics=["logic"], allow_unexcluded=True)
            RP.record_progress(proj, completed_unit="logic", sources_delta=2, documents_delta=2, allow_unexcluded=True)
            comp = RP.validate_depth_completion(proj)
            self.assertFalse(comp["ready"])
            self.assertTrue(any("SRC-RET" in b and "retracted" in b.lower() for b in comp["blockers"]), comp["blockers"])

    def test_r2_07_partial_section_empty_list_and_trailing_punctuation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_07"
            (proj / "docs").mkdir(parents=True)
            md_p = proj / "docs" / "notes.md"
            md_p.write_text("# Sec 1\nRule.\n", encoding="utf-8")
            h_md = C.sha256_file(md_p)

            # Negative: READ_PARTIAL with empty sections_read=[] must refuse section locator
            s_empty = _make_source("SRC-EMP", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/notes.md", content_hash=h_md, extraction_status="READ_PARTIAL", sections_read=[])
            reg_emp = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_empty]}, project_root=proj)
            clm_emp = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Fact.", "evidence": [{"source_id": "SRC-EMP", "location": "Section 9", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_emp["sources_by_id"],
                reg_emp["eligibility_by_id"],
                reg_emp["work_groups"],
            )
            self.assertFalse(clm_emp["valid"])
            self.assertTrue(any("sections_read is empty" in e for e in clm_emp["errors"]), clm_emp["errors"])

            # Positive & negative with sections_read=["Section 1"]: "Section 1." allowed, "Section 9." blocked
            s_one = _make_source("SRC-ONE", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/notes.md", content_hash=h_md, extraction_status="READ_PARTIAL", sections_read=["Section 1"])
            reg_one = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_one]}, project_root=proj)
            clm_dot_ok = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-OK", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Fact.", "evidence": [{"source_id": "SRC-ONE", "location": "Rule in Section 1.", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_one["sources_by_id"],
                reg_one["eligibility_by_id"],
                reg_one["work_groups"],
            )
            self.assertTrue(clm_dot_ok["valid"], clm_dot_ok["errors"])
            clm_dot_bad = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-BAD", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Fact.", "evidence": [{"source_id": "SRC-ONE", "location": "Rule in Section 9.", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_one["sources_by_id"],
                reg_one["eligibility_by_id"],
                reg_one["work_groups"],
            )
            self.assertFalse(clm_dot_bad["valid"])

    def test_r2_08_statement_primary_backticks_unknown_ids_multis_sentence_and_nested_skill(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_08"
            proj.mkdir(parents=True)
            (proj / "pri.md").write_text("Primary rule.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/ext", verification_status="ONLINE_VERIFIED", topics=["timing"])
            reg = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}, project_root=proj)

            # Positive control: backticked `SRC-01` and e.g. abbreviation/decimal in same sentence
            ok_errs = VGS._validate_primary_material_statements(
                [("SKILL.md", "## Rules\n- [PRIMARY MATERIAL] Timing rule e.g. 3.3V from `SRC-01`.\n")],
                reg,
            )
            self.assertEqual(ok_errs, [])

            # Negative 1: backticked supplementary mixed into [PRIMARY MATERIAL]
            e_bt_mix = VGS._validate_primary_material_statements(
                [("SKILL.md", "## Rules\n- [PRIMARY MATERIAL] Timing rule SRC-01 and `EXT-01`.\n")],
                reg,
            )
            self.assertTrue(any("EXT-01" in e and "mixes non-primary" in e for e in e_bt_mix), e_bt_mix)

            # Negative 2: unknown citation ID EXT-99 inside [PRIMARY MATERIAL]
            e_unk = VGS._validate_primary_material_statements(
                [("SKILL.md", "## Rules\n- [PRIMARY MATERIAL] Timing rule SRC-01 and EXT-99.\n")],
                reg,
            )
            self.assertTrue(any("EXT-99" in e and "unknown source" in e for e in e_unk), e_unk)

            # Negative 3: second sentence lacks citation inside same [PRIMARY MATERIAL] span
            e_sent2 = VGS._validate_primary_material_statements(
                [("SKILL.md", "## Rules\n- [PRIMARY MATERIAL] [VERIFIED FACT] A SRC-01. Another rule has 50 cycles.\n")],
                reg,
            )
            self.assertTrue(any("lacks a direct citation" in e for e in e_sent2), e_sent2)

            # Negative 4: nested references/SKILL.md is NOT skipped by full validator
            (proj / ".domain-kb").mkdir(parents=True)
            (proj / ".domain-kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}), encoding="utf-8")
            sd = _make_skill(proj, "domain-nested-skill", body_extra="[PRIMARY MATERIAL] Valid timing rule (SRC-01).")
            (sd / "references").mkdir(parents=True)
            (sd / "references" / "SKILL.md").write_text("[PRIMARY MATERIAL] Uncited timing fact in nested doc.\n", encoding="utf-8")
            DKC.take_snapshot(proj, explicit_skills=["domain-nested-skill"], adopt_new=True, allow_unexcluded=True)
            vgs = VGS.validate_project_skills(proj, skill_filter="domain-nested-skill")
            self.assertFalse(vgs["valid"])
            self.assertTrue(any("references/SKILL.md" in e for e in vgs["results"][0]["evidence_errors"]), vgs)

    def test_r2_09_off_topic_conflict_with_cannot_bypass_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_09"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary timing notes.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing"])
            s_bio = _make_source("EXT-BIO", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/bio", verification_status="ONLINE_VERIFIED", topics=["biology"], supported_local_topics=["biology"], conflict_status="NONE", conflict_with=["SRC-01"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_bio]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-BIO", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Biology cell fact.", "evidence": [{"source_id": "EXT-BIO", "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["timing"], primary_source_ids=["SRC-01"], allow_unexcluded=True)
            RP.record_progress(proj, completed_unit="timing", sources_delta=2, documents_delta=2, allow_unexcluded=True)
            reg_bad = E.validate_source_registry_data(json.loads((kb / "source-registry.json").read_text(encoding="utf-8")), project_root=proj, plan_state=RP._load_research_state(proj)[1])
            self.assertIn("EXT-BIO", reg_bad["unlinked_supplementary_source_ids"])
            comp = RP.validate_depth_completion(proj)
            self.assertFalse(comp["ready"])

if __name__ == "__main__":
    unittest.main()
