"""Codex db4 Round 1 remediation tests r1_01 to r1_16."""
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


class TestCodexDb4Round1RemediationPart1(unittest.TestCase):
    def test_r1_01_to_03_bool_coercion_external_cache_and_unverified_role(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r1_01_03"
            (proj / "external").mkdir(parents=True)
            ext_f = proj / "external" / "spec.md"
            ext_f.write_text("# External cached spec\nVoltage 3.3V\n", encoding="utf-8")
            ext_h = C.sha256_file(ext_f)

            # Non-bool string flags must be rejected strictly; LOCAL_USER_PROVIDED outside real local or inside external/ fails primary checks
            s_bool_ai = _make_source("EXT-AI", source_type="OFFICIAL_DOCUMENTATION", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://example.org/ai")
            s_bool_ai["generated_by_ai"] = "false"
            s_bool_pri = _make_source("EXT-PRI", source_type="OFFICIAL_DOCUMENTATION", source_role="PRIMARY_USER_MATERIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://example.org/pri")
            s_bool_pri["user_designated_primary"] = "true"
            s_bool_safe = _make_source("SRC-SAFE", source_type="OFFICIAL_DOCUMENTATION", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://example.org/safe")
            s_bool_safe["conflict_details"] = {"safety_critical": "true"}
            s_ext_dir = _make_source("SRC-EXTDIR", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="external/spec.md", content_hash=ext_h)
            s_unv_role = _make_source("SUP-UNV", source_type="OFFICIAL_DOCUMENTATION", source_role="UNVERIFIED", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/unv", verification_status="ONLINE_VERIFIED")

            self.assertFalse(E.is_valid_primary_source(s_bool_pri))
            self.assertFalse(E.is_valid_primary_source(s_ext_dir))

            reg = E.validate_source_registry_data(
                {"schema_version": "2.0.0", "sources": [s_bool_ai, s_bool_pri, s_bool_safe, s_ext_dir, s_unv_role]},
                project_root=proj,
            )
            self.assertFalse(reg["valid"])
            err_blob = "\n".join(reg["errors"])
            self.assertIn("generated_by_ai", err_blob)
            self.assertIn("user_designated_primary", err_blob)
            self.assertIn("safety_critical", err_blob)
            self.assertIn("cached external path", err_blob)
            self.assertFalse(reg["eligibility_by_id"]["SUP-UNV"]["substantive_eligible"])

    def test_r1_04_to_06_citation_stripping_no_registry_and_strict_scope(self) -> None:
        md_trick = (
            "<!-- SRC-01 EXT-02 -->\n"
            "```\nSRC-01 EXT-02\n```\n"
            'Inline config `id = "SRC-01"` placeholder <SRC-01> e.g., SRC-99 example: EXT-88\n'
            "Actual pure inline citation (`SRC-12B`) here.\n"
        )
        valid_ids = {"SRC-01", "EXT-02", "SRC-12B", "SRC-99", "EXT-88"}
        self.assertEqual(BKI._extract_source_ids(md_trick, valid_ids), ["SRC-12B"])
        self.assertEqual(BKI._extract_unknown_citation_ids(md_trick, {"SRC-12B"}), [])

        # Without source-registry.json, [SUPPLEMENTARY] / [UNVERIFIED] must NOT be elevated to PRIMARY_USER_MATERIAL
        auth_sup = BKI._resolve_chunk_authority("topics/t.md", "[SUPPLEMENTARY] Note (EXT-01).", [], "LOCAL_NOTE", None, unknown_cites=["EXT-01"])
        auth_unv = BKI._resolve_chunk_authority("topics/t.md", "[UNVERIFIED] Note.", [], "LOCAL_NOTE", None)
        self.assertEqual(auth_sup["source_role"], "SUPPLEMENTARY_OFFICIAL")
        self.assertEqual(auth_unv["source_role"], "UNVERIFIED")

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r1_04_06"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "note.md").write_text("Primary clock skew GPIO4 rule.\n", encoding="utf-8")
            h1 = C.sha256_file(proj / "note.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="note.md", content_hash=h1, topics=["clock skew"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://example.org/ext", verification_status="ONLINE_VERIFIED", topics=["clock skew"], supported_local_topics=["clock skew"], primary_source_ids=["SRC-01"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}), encoding="utf-8")
            (kb / "topics" / "pri.md").write_text("# Primary\n[PRIMARY MATERIAL] Local clock rule (SRC-01).\n", encoding="utf-8")
            (kb / "topics" / "ext.md").write_text("# External\n[SUPPLEMENTARY] External note (EXT-01).\n", encoding="utf-8")
            BKI.build_index(proj)

            # Tampered chunk metadata pretending supplementary body (with [SUPPLEMENTARY] stripped, leaving EXT-01)
            # is purely PRIMARY_USER_MATERIAL must still be blocked on fetch_chunk(scope="local_only") by body authority!
            idx_p = kb / "index.json"
            idx_data = json.loads(idx_p.read_text(encoding="utf-8"))
            ext_chunk = next(c for c in idx_data["chunks"] if c["rel_path"] == "topics/ext.md")
            tampered_body = "# External\nExternal note (EXT-01).\n"
            tampered_sha = C.sha256_bytes(tampered_body.encode("utf-8"))
            ext_chunk["source_role"] = "PRIMARY_USER_MATERIAL"
            ext_chunk["primary_source_ids"] = ["SRC-01"]
            ext_chunk["supplementary_source_ids"] = []
            ext_chunk["provenance_status"] = "PURE"
            ext_chunk["body"] = tampered_body
            ext_chunk["content_sha256"] = tampered_sha
            idx_p.write_text(json.dumps(idx_data), encoding="utf-8")
            conn = sqlite3.connect(str(kb / "kb.sqlite"))
            conn.execute(
                "UPDATE chunks SET source_role = 'PRIMARY_USER_MATERIAL', primary_source_ids = '[\"SRC-01\"]', "
                "supplementary_source_ids = '[]', provenance_status = 'PURE', body = ?, content_sha256 = ? WHERE chunk_id = ?",
                (tampered_body, tampered_sha, ext_chunk["chunk_id"]),
            )
            conn.commit()
            conn.close()
            with self.assertRaises(ValueError) as ctx_sv:
                BKI.fetch_chunk(proj, ext_chunk["chunk_id"], scope="local_only")
            self.assertIn("exceeds body citation authority", str(ctx_sv.exception))

            # Downgrading index schema_version to 2.1.0 must require rebuild under strict scope in both search_index and fetch_chunk
            idx_data["schema_version"] = "2.1.0"
            idx_p.write_text(json.dumps(idx_data), encoding="utf-8")
            conn = sqlite3.connect(str(kb / "kb.sqlite"))
            conn.execute("UPDATE kb_meta SET value = '2.1.0' WHERE key = 'index_schema_version'")
            conn.commit()
            conn.close()
            for fb in (False, True):
                res_old = BKI.search_index(proj, "Local clock rule", scope="local_only", force_fallback=fb)
                self.assertEqual(res_old["answerability"], "INDEX_REBUILD_REQUIRED")
            with self.assertRaises(ValueError) as ctx_rb:
                BKI.fetch_chunk(proj, ext_chunk["chunk_id"], scope="local_only")
            self.assertIn("INDEX_REBUILD_REQUIRED", str(ctx_rb.exception))

    def test_r1_07_to_10_safety_line_override_special_token_and_unicode_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r1_07_10"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "note.md").write_text("Primary LCD_CAM config.\n", encoding="utf-8")
            h1 = C.sha256_file(proj / "note.md")
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="note.md", content_hash=h1, topics=["lcd_cam"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.espressif.com/lcd", verification_status="ONLINE_VERIFIED", topics=["lcd_cam"], supported_local_topics=["lcd_cam"], primary_source_ids=["SRC-01"])
            s_ext["conflict_details"] = {"safety_critical": True}
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}), encoding="utf-8")

            # R1-08: safety_critical=True blocks VERIFIED_FACT even in METHOD_DETAIL
            reg = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_pri, s_ext]}, project_root=proj)
            clm_res = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {
                            "claim_id": "CLM-SAFE",
                            "claim_category": "METHOD_DETAIL",
                            "claim_type": "VERIFIED_FACT",
                            "claim_text": "Apply unsafe pin sequence.",
                            "evidence": [{"source_id": "EXT-01", "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                        }
                    ],
                },
                reg["sources_by_id"],
                reg["eligibility_by_id"],
                reg["work_groups"],
            )
            self.assertFalse(clm_res["valid"])
            self.assertTrue(any("safety override" in e.lower() for e in clm_res["errors"]))

            # R1-07 + R1-09 + R1-10: safety line past 180 chars, special token in local_only, and deterministic tie-break parity
            long_pre = "Context explanation word. " * 10
            (kb / "topics" / "a_pri.md").write_text(
                f"# Alpha\n[PRIMARY MATERIAL] Local LCD_CAM pin guide one ({'SRC-01'}).\n{long_pre}\n[SAFETY WARNING] Do not apply 5V to GPIO35.\n",
                encoding="utf-8",
            )
            (kb / "topics" / "b_pri.md").write_text(
                "# Beta\n[PRIMARY MATERIAL] Local LCD_CAM pin guide two (SRC-01).\n",
                encoding="utf-8",
            )
            (kb / "topics" / "c_ext.md").write_text(
                "# Ext\n[SUPPLEMENTARY] External LCD_CAM note (EXT-01).\n",
                encoding="utf-8",
            )
            (kb / "topics" / "u_pri.md").write_text(
                "# Microcurrent\n[PRIMARY MATERIAL] Peak leakage current threshold is 5\u00b5A (SRC-01).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            res_fts = BKI.search_index(proj, "LCD_CAM pin guide", scope="local_only", force_fallback=False)
            res_jsn = BKI.search_index(proj, "LCD_CAM pin guide", scope="local_only", force_fallback=True)
            for res in (res_fts, res_jsn):
                self.assertEqual(res["supplementary_result_count"], 0)
                self.assertTrue(any("Do not apply 5V to GPIO35" in w["warning"] for w in res["safety_warnings"]))
            self.assertEqual([r["chunk_id"] for r in res_fts["results"]], [r["chunk_id"] for r in res_jsn["results"]])

            u_fts = BKI.search_index(proj, "5\u03bcA threshold", scope="local_only", force_fallback=False)
            u_jsn = BKI.search_index(proj, "5\u03bcA threshold", scope="local_only", force_fallback=True)
            self.assertEqual(u_fts["backend"], "sqlite-fts5")
            self.assertEqual(u_jsn["backend"], "json-fallback")
            self.assertEqual(u_fts["answerability"], "ANSWERABLE")
            self.assertEqual(u_jsn["answerability"], "ANSWERABLE")
            self.assertEqual(u_fts["results"][0]["chunk_id"], u_jsn["results"][0]["chunk_id"])

    def test_r1_11_to_16_depth_pdf_pages_section_locator_topic_and_bipartite_rq(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # R1-12: Real 3-page PDF lying total_pages=1 fails validation
            proj_pdf = Path(td) / "pdf_spoof"
            pdf_p = proj_pdf / "docs" / "real3.pdf"
            _make_pdf(pdf_p, ["Page 1 text content", "Page 2 text content", "Page 3 text content"])
            h_pdf = C.sha256_file(pdf_p)
            s_spoof = _make_source("SRC-PDF", source_type="PEER_REVIEWED", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/real3.pdf", content_hash=h_pdf, pages_read=[1], total_pages=1, evidence_location="Page 1")
            reg_spoof = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_spoof]}, project_root=proj_pdf)
            self.assertFalse(reg_spoof["valid"])
            self.assertTrue(any("does not match actual PDF page_count=3" in e for e in reg_spoof["errors"]), reg_spoof["errors"])

            # R1-16: READ_PARTIAL non-paginated unread section locator fails
            proj_sec = Path(td) / "sec_loc"
            md_p = proj_sec / "docs" / "notes.md"
            md_p.parent.mkdir(parents=True)
            md_p.write_text("# Sec 1\nContent.\n", encoding="utf-8")
            h_md = C.sha256_file(md_p)
            s_part = _make_source("SRC-SEC", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="docs/notes.md", content_hash=h_md, extraction_status="READ_PARTIAL", sections_read=["Section 1"])
            reg_sec = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s_part]}, project_root=proj_sec)
            clm_sec = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-SEC", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Claim.", "evidence": [{"source_id": "SRC-SEC", "location": "Section 5", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_sec["sources_by_id"],
                reg_sec["eligibility_by_id"],
                reg_sec["work_groups"],
            )
            self.assertFalse(clm_sec["valid"])
            self.assertTrue(any("not present in source sections_read" in e for e in clm_sec["errors"]))

            # R1-14: OVERVIEW does not inflate distinct_supported_substantive_claim_count
            clm_ov = E.validate_claims_data(
                {"schema_version": "1.0.0", "claims": [{"claim_id": "CLM-OV", "claim_category": "OVERVIEW", "claim_type": "VERIFIED_FACT", "claim_text": "Paper overview.", "evidence": [{"source_id": "SRC-SEC", "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}]},
                reg_sec["sources_by_id"],
                reg_sec["eligibility_by_id"],
                reg_sec["work_groups"],
            )
            self.assertEqual(clm_ov["distinct_supported_substantive_claim_count"], 0)

            # R1-11 QUICK: REJECTED required primary blocks QUICK_COMPLETE
            proj_q = Path(td) / "quick_rej"
            (proj_q / ".domain-kb" / "topics").mkdir(parents=True)
            (proj_q / "a.md").write_text("Rejected.\n", encoding="utf-8")
            ha = C.sha256_file(proj_q / "a.md")
            s_rej = _make_source("SRC-REJ", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="a.md", content_hash=ha, verification_status="REJECTED", topics=["logic"])
            s_ok = _make_source("SRC-OK", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="a.md", content_hash=ha, topics=["logic"])
            (proj_q / ".domain-kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_rej, s_ok]}), encoding="utf-8")
            RP.init_plan(proj_q, depth="QUICK", modes=["A"], core_topics=["logic"], primary_source_ids=["SRC-REJ", "SRC-OK"], required_primary_source_ids=["SRC-REJ"], allow_unexcluded=True)
            RP.record_progress(proj_q, completed_unit="logic", sources_delta=2, documents_delta=2, allow_unexcluded=True)
            comp_q = RP.validate_depth_completion(proj_q)
            self.assertFalse(comp_q["ready"])
            self.assertTrue(
                any("SRC-REJ" in b and "rejected" in b.lower() for b in comp_q["blockers"]),
                comp_q["blockers"],
            )

            # R1-11 DEEP + R1-13 topic-source mismatch + R1-15 bipartite Hall failure
            proj_d = Path(td) / "deep_checks"
            (proj_d / ".domain-kb" / "topics").mkdir(parents=True)
            (proj_d / "d1.md").write_text("Topic A clock skew.\n", encoding="utf-8")
            (proj_d / "d2.md").write_text("Topic B karnaugh.\n", encoding="utf-8")
            hd1, hd2 = C.sha256_file(proj_d / "d1.md"), C.sha256_file(proj_d / "d2.md")
            s_d1 = _make_source("SRC-D1", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="d1.md", content_hash=hd1, extraction_status="READ_PARTIAL", topics=["clock skew"], reading_stage="RELEVANT_SECTIONS_READ")
            s_d2 = _make_source("SRC-D2", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="d2.md", content_hash=hd2, extraction_status="READ_FULL", topics=["karnaugh"], sections_read=["Section 1"])
            (proj_d / ".domain-kb" / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_d1, s_d2]}), encoding="utf-8")
            (proj_d / ".domain-kb" / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "C1", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Clock skew affects karnaugh.", "research_question_ids": ["RQ1", "RQ2"], "supported_local_topics": ["clock skew"], "evidence": [{"source_id": "SRC-D1", "source_content_hash": hd1, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                            {"claim_id": "C2", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing margin note.", "supported_local_topics": ["clock skew"], "evidence": [{"source_id": "SRC-D2", "source_content_hash": hd2, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(
                proj_d,
                depth="DEEP",
                modes=["B"],
                core_topics=["clock skew"],
                research_questions=["RQ1: A", "RQ2: B"],
                core_source_ids=["SRC-D1", "SRC-D2"],
                primary_source_ids=["SRC-D1", "SRC-D2"],
                required_primary_source_ids=["SRC-D1", "SRC-D2"],
                required_primary_topics=["clock skew", "karnaugh"],
                allow_unexcluded=True,
            )
            RP.record_progress(proj_d, completed_unit="RQ1: A", sources_delta=2, documents_delta=2, allow_unexcluded=True)
            RP.record_progress(proj_d, completed_unit="RQ2: B", allow_unexcluded=True)
            comp_d = RP.validate_depth_completion(proj_d)
            self.assertFalse(comp_d["ready"])
            b_blob = "\n".join(comp_d["blockers"])
            self.assertIn("FULL_REVIEWED", b_blob)
            self.assertIn("karnaugh", comp_d["missing_required_primary_topics"])
            self.assertIn("max_matching=1", b_blob)

if __name__ == "__main__":
    unittest.main()
