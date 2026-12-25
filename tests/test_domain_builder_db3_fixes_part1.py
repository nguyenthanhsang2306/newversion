"""5.0.0-db3 review fixes control, LF-01, and LF-02."""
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


class TestDb3ReviewFixesLF01ToLF05Part1(ClockProjectMixin, unittest.TestCase):
    def test_lf_review_control_valid_plan_and_scopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "ctrl"
            _, verdict = self._setup_clock_project(proj)
            self.assertTrue(verdict["ready"], verdict)
            BKI.build_index(proj)
            for fb in (False, True):
                with self.subTest(force_fallback=fb):
                    loc_only = BKI.search_index(proj, "externalmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(loc_only["results"], [])
                    self.assertEqual(loc_only["supplementary_result_count"], 0)
                    loc_first = BKI.search_index(proj, "clock skew", scope="local_first", force_fallback=fb)
                    self.assertEqual(loc_first["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                    supp_only = BKI.search_index(proj, "externalmarker", scope="supplementary_only", force_fallback=fb)
                    self.assertTrue(supp_only["results"])
                    self.assertEqual(supp_only["results"][0]["source_role"], "SUPPLEMENTARY_OFFICIAL")

    def test_lf01_stale_directive_uncited_directive_and_explicit_external_primary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # Negative A: stale PRIMARY_USER_MATERIAL directive above EXT-01 passage (even with primary_source_ids=["SRC-01"])
            proj_neg = Path(td) / "lf01_neg"
            self._setup_clock_project(
                proj_neg,
                topics_files={
                    "topics/main.md": "# Course notes\n[PRIMARY MATERIAL] [VERIFIED FACT] Course clock skew convention follows rule A (SRC-01).\n",
                    "topics/notes.md": (
                        "<!-- source_role: PRIMARY_USER_MATERIAL -->\n"
                        "# Extension\n"
                        "[SUPPLEMENTARY] [VERIFIED FACT] Externalmarker clock skew example (EXT-01).\n"
                    ),
                    "topics/uncited.md": (
                        "<!-- source_role: PRIMARY_USER_MATERIAL -->\n"
                        "# Uncited Claim\n"
                        "Uncitedmarker clock skew remark without citation.\n"
                    ),
                },
            )
            build_rep = BKI.build_index(proj_neg)
            self.assertTrue(build_rep.get("warnings"), build_rep)
            idx_json = json.loads((proj_neg / ".domain-kb" / "index.json").read_text(encoding="utf-8"))
            ext_chunks = [c for c in idx_json["chunks"] if c["rel_path"] == "topics/notes.md"]
            self.assertEqual(len(ext_chunks), 1)
            self.assertEqual(ext_chunks[0]["source_role"], "SUPPLEMENTARY_OFFICIAL")
            self.assertEqual(ext_chunks[0]["primary_source_ids"], [])
            self.assertTrue(ext_chunks[0].get("role_directive_warning"))
            uncited_chunks = [c for c in idx_json["chunks"] if c["rel_path"] == "topics/uncited.md"]
            self.assertEqual(len(uncited_chunks), 1)
            self.assertEqual(uncited_chunks[0]["source_role"], "UNVERIFIED")
            self.assertTrue(uncited_chunks[0].get("role_directive_warning"))
            for fb in (False, True):
                with self.subTest(case="neg", force_fallback=fb):
                    res_ext = BKI.search_index(proj_neg, "externalmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(res_ext["results"], [], res_ext)
                    res_unc = BKI.search_index(proj_neg, "uncitedmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(res_unc["results"], [], res_unc)

            # Negative B: USER_DESIGNATED_PRIMARY_EXTERNAL without user_designated_primary=True must fail validation
            proj_bad_des = Path(td) / "lf01_bad_des"
            proj_bad_des.mkdir()
            bad_ext_pri = _make_source(
                "EXT-BAD",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="USER_DESIGNATED_PRIMARY_EXTERNAL",
                user_designated_primary=False,
                local_path="",
                url="https://docs.example.org/handbook",
                verification_status="ONLINE_VERIFIED",
                topics=["clock skew"],
            )
            bad_reg = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [bad_ext_pri]}, project_root=proj_bad_des)
            self.assertFalse(bad_reg["valid"], bad_reg)

            # Positive: genuine explicit user designation of external primary source
            proj_pos = Path(td) / "lf01_pos"
            ext_pri = _make_source(
                "EXT-PRI",
                title="Designated Official Standard",
                source_type="OFFICIAL_DOCUMENTATION",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="USER_DESIGNATED_PRIMARY_EXTERNAL",
                user_designated_primary=True,
                local_path="",
                url="https://docs.example.org/designated-primary",
                verification_status="ONLINE_VERIFIED",
                topics=["clock skew"],
            )
            self._setup_clock_project(
                proj_pos,
                sources=[ext_pri],
                topics_files={
                    "topics/designated.md": (
                        "<!-- source_role: PRIMARY_USER_MATERIAL -->\n"
                        "# Designated Standard\n"
                        "[PRIMARY MATERIAL] [VERIFIED FACT] Designatedmarker clock skew rule (EXT-PRI).\n"
                    )
                },
                claims=[
                    {
                        "claim_id": "CLM-DP",
                        "claim_category": "GENERAL_CONCEPT",
                        "claim_type": "VERIFIED_FACT",
                        "claim_text": "Designated clock skew rule.",
                        "research_question_ids": ["RQ1"],
                        "supported_local_topics": ["clock skew"],
                        "evidence": [
                            {"source_id": "EXT-PRI", "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}
                        ],
                    }
                ],
                core_source_ids=["EXT-PRI"],
                primary_source_ids=["EXT-PRI"],
                required_primary_source_ids=["EXT-PRI"],
                required_primary_topics=["clock skew"],
            )
            verdict_pos = RP.validate_depth_completion(proj_pos)
            self.assertTrue(verdict_pos["ready"], verdict_pos)
            rep_pos = BKI.build_index(proj_pos)
            self.assertFalse(rep_pos.get("warnings"), rep_pos)
            for fb in (False, True):
                with self.subTest(case="pos", force_fallback=fb):
                    res_pos = BKI.search_index(proj_pos, "designatedmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(len(res_pos["results"]), 1, res_pos)
                    self.assertEqual(res_pos["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
            _make_skill(
                proj_pos,
                "domain-designated-pri",
                body_extra="[PRIMARY MATERIAL] [VERIFIED FACT] Designated clock skew rule (EXT-PRI).",
            )
            vgs_pos = VGS.validate_project_skills(proj_pos, skill_filter="domain-designated-pri")
            self.assertTrue(vgs_pos["valid"], vgs_pos)
            self.assertTrue(vgs_pos["evidence_eligible"], vgs_pos)

    def test_lf02_mixed_separation_uncertain_exclusion_fetch_scope_and_safety_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # Case A: Cleanly separable mixed section (both adjacent lines and multi-paragraph)
            proj_clean = Path(td) / "lf02_clean"
            self._setup_clock_project(
                proj_clean,
                topics_files={
                    "topics/main.md": (
                        "# Course notes\n"
                        "[PRIMARY MATERIAL] [VERIFIED FACT] Localmarker clock skew convention follows rule A (SRC-01).\n"
                        "[SUPPLEMENTARY] [VERIFIED FACT] Externalmarker clock skew example (EXT-01).\n\n"
                        "[PRIMARY MATERIAL] [VERIFIED FACT] Second localmarker hold slack note (SRC-01).\n\n"
                        "[SUPPLEMENTARY] [VERIFIED FACT] Second externalmarker setup note (EXT-01).\n"
                    )
                },
            )
            BKI.build_index(proj_clean)
            idx_clean = json.loads((proj_clean / ".domain-kb" / "index.json").read_text(encoding="utf-8"))
            main_chunks = [c for c in idx_clean["chunks"] if c["rel_path"] == "topics/main.md"]
            self.assertEqual(len(main_chunks), 2, main_chunks)
            prov_statuses = {c["source_role"]: c.get("provenance_status") for c in main_chunks}
            self.assertEqual(prov_statuses.get("PRIMARY_USER_MATERIAL"), "SEPARATED_PRIMARY")
            self.assertEqual(prov_statuses.get("SUPPLEMENTARY_OFFICIAL"), "SEPARATED_SUPPLEMENTARY")
            supp_cid = next(c["chunk_id"] for c in main_chunks if c["source_role"] == "SUPPLEMENTARY_OFFICIAL")
            pri_cid = next(c["chunk_id"] for c in main_chunks if c["source_role"] == "PRIMARY_USER_MATERIAL")

            for fb in (False, True):
                with self.subTest(case="clean", force_fallback=fb):
                    leak_res = BKI.search_index(proj_clean, "externalmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(leak_res["results"], [], leak_res)
                    self.assertEqual(leak_res["supplementary_result_count"], 0)
                    self.assertEqual(leak_res["mixed_result_count"], 0)

                    pri_res = BKI.search_index(proj_clean, "localmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(len(pri_res["results"]), 1, pri_res)
                    self.assertEqual(pri_res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")
                    self.assertNotIn("externalmarker", pri_res["results"][0]["snippet"].lower())
                    fetched_pri = BKI.fetch_chunk(proj_clean, pri_res["results"][0]["chunk_id"], scope="local_only")
                    self.assertNotIn("externalmarker", fetched_pri["chunk"]["body"].lower())

                    sup_res = BKI.search_index(proj_clean, "externalmarker", scope="supplementary_only", force_fallback=fb)
                    self.assertEqual(len(sup_res["results"]), 1, sup_res)
                    self.assertEqual(sup_res["results"][0]["source_role"], "SUPPLEMENTARY_OFFICIAL")
                    self.assertNotIn("localmarker", sup_res["results"][0]["snippet"].lower())
                    fetched_sup = BKI.fetch_chunk(proj_clean, sup_res["results"][0]["chunk_id"], scope="supplementary_only")
                    self.assertNotIn("localmarker", fetched_sup["chunk"]["body"].lower())

            with self.assertRaises(ValueError) as ctx_s1:
                BKI.fetch_chunk(proj_clean, supp_cid, scope="local_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_s1.exception))
            with self.assertRaises(ValueError) as ctx_s2:
                BKI.fetch_chunk(proj_clean, pri_cid, scope="supplementary_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_s2.exception))

            # Case B: Uncertain mixed passage (intertwined sentence + unattributed prose)
            proj_unc = Path(td) / "lf02_uncertain"
            self._setup_clock_project(
                proj_unc,
                topics_files={
                    "topics/mixed_uncertain.md": (
                        "<!-- source_role: PRIMARY_USER_MATERIAL -->\n"
                        "# Mixed Uncertain\n"
                        "Combined rule A (SRC-01) and externalmarker example (EXT-01) inside one sentence.\n"
                        "Unattributed bridge commentary lacking any citation.\n"
                    )
                },
            )
            BKI.build_index(proj_unc)
            idx_unc = json.loads((proj_unc / ".domain-kb" / "index.json").read_text(encoding="utf-8"))
            unc_chunk = [c for c in idx_unc["chunks"] if c["rel_path"] == "topics/mixed_uncertain.md"][0]
            self.assertEqual(unc_chunk["source_role"], "MIXED_PRIMARY_AND_SUPPLEMENTARY")
            self.assertEqual(unc_chunk.get("provenance_status"), "UNCERTAIN_MIXED")
            for fb in (False, True):
                with self.subTest(case="uncertain", force_fallback=fb):
                    loc_only = BKI.search_index(proj_unc, "externalmarker", scope="local_only", force_fallback=fb)
                    self.assertEqual(loc_only["results"], [], loc_only)
                    self.assertEqual(loc_only["excluded_mixed_count"], 1)
                    sup_only = BKI.search_index(proj_unc, "externalmarker", scope="supplementary_only", force_fallback=fb)
                    self.assertEqual(sup_only["results"], [], sup_only)
                    self.assertEqual(sup_only["excluded_mixed_count"], 1)
                    loc_first = BKI.search_index(proj_unc, "externalmarker", scope="local_first", force_fallback=fb)
                    self.assertEqual(loc_first["mixed_result_count"], 1)
                    self.assertEqual(loc_first["primary_result_count"], 0)
                    self.assertEqual(loc_first["supplementary_result_count"], 0)

            # Case C: Safety override warnings MUST remain visible in strict local_only even when mixed/supplementary lines are excluded
            proj_safe = Path(td) / "lf02_safety"
            _init_git_repo(proj_safe)
            GP.apply_git_exclude(proj_safe)
            hw_note = proj_safe / "wiring.md"
            hw_note.write_text("# Wiring\nConnect 5V TTL to GPIO35.\n", encoding="utf-8")
            hh = C.sha256_file(hw_note)
            s_hw_loc = _make_source(
                "SRC-LOC",
                source_type="PRIMARY_SOURCE",
                source_role="PRIMARY_USER_MATERIAL",
                source_origin="LOCAL_USER_PROVIDED",
                authority_scope="HARDWARE_CONFIGURATION",
                conflict_status="SAFETY_OVERRIDE_REQUIRED",
                conflict_with=["SRC-DS"],
                local_path="wiring.md",
                content_hash=hh,
                topics=["esp32-s3"],
                limitations="Unsafe 5V/GPIO35 claim.",
            )
            s_hw_ds = _make_source(
                "SRC-DS",
                source_type="OFFICIAL_DOCUMENTATION",
                source_role="SUPPLEMENTARY_OFFICIAL",
                source_origin="EXTERNAL_REMOTE",
                authority_scope="SAFETY_CONSTRAINT",
                conflict_status="SAFETY_OVERRIDE_REQUIRED",
                conflict_with=["SRC-LOC"],
                local_path="",
                url="https://documentation.espressif.com/esp32-s3_datasheet_en.pdf",
                verification_status="ONLINE_VERIFIED",
                supported_local_topics=["esp32-s3"],
                primary_source_ids=["SRC-LOC"],
                topics=["esp32-s3"],
                limitations="Max VDDIO 3.6V; GPIO33-37 reserved.",
            )
            kb_s = proj_safe / ".domain-kb"
            (kb_s / "topics").mkdir(parents=True)
            (kb_s / "source-registry.json").write_text(
                json.dumps({"schema_version": "2.0.0", "sources": [s_hw_loc, s_hw_ds]}),
                encoding="utf-8",
            )
            (kb_s / "topics" / "gpio_intertwined.md").write_text(
                "<!-- chunk_type: troubleshooting -->\n<!-- conflict_status: SAFETY_OVERRIDE_REQUIRED -->\n"
                "# ESP32-S3 Intertwined Safety\n"
                "[CONFLICT] [SAFETY WARNING] Local note suggests 5V GPIO35 (SRC-LOC) but datasheet overrides at 3.3V (SRC-DS).\n",
                encoding="utf-8",
            )
            (kb_s / "topics" / "gpio_separated.md").write_text(
                "<!-- chunk_type: troubleshooting -->\n"
                "# ESP32-S3 Separated Safety\n"
                "[PRIMARY MATERIAL] Local wiring configures GPIO35 at 5V (SRC-LOC).\n"
                "[SUPPLEMENTARY] [SAFETY WARNING] Official datasheet forbids 5V and reserves GPIO35 for Octal PSRAM (SRC-DS).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj_safe)
            for fb in (False, True):
                with self.subTest(case="safety", force_fallback=fb):
                    res_int = BKI.search_index(proj_safe, "Intertwined", scope="local_only", force_fallback=fb)
                    self.assertEqual(res_int["results"], [], res_int)
                    self.assertEqual(res_int["excluded_mixed_count"], 1, res_int)
                    self.assertTrue(res_int["safety_warnings"], f"Safety warning dropped on fb={fb}!")
                    res_sep = BKI.search_index(proj_safe, "Separated Safety", scope="local_only", force_fallback=fb)
                    self.assertEqual(len(res_sep["results"]), 1, res_sep)
                    self.assertNotIn("SRC-DS", res_sep["results"][0]["snippet"])
                    self.assertTrue(res_sep["safety_warnings"], f"Sibling safety warning dropped on fb={fb}!")

if __name__ == "__main__":
    unittest.main()
