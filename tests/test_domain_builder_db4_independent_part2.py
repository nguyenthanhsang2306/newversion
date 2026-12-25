"""db4 independent review fixes db4_03."""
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

class TestDb4IndependentReviewFixesPart2(unittest.TestCase):
    def test_db4_03_live_eligibility_reconciliation_retracted_unreviewed_and_historical(self) -> None:
        for storage in ("sqlite", "json_only"):
            json_only = storage == "json_only"
            for mode in ("retracted", "unreviewed", "rejected"):
                with self.subTest(storage=storage, mode=mode):
                    with tempfile.TemporaryDirectory() as td:
                        proj = Path(td) / f"db4_03_{storage}_{mode}"
                        _init_git_repo(proj)
                        GP.apply_git_exclude(proj)
                        lec = proj / "lecture.md"
                        lab = proj / "lab.md"
                        lec.write_text("# Section 1\nReset initializes registers.\n", encoding="utf-8")
                        lab.write_text("# Section 1\nSetup hold timing unchanged rule.\n", encoding="utf-8")
                        h_lec, h_lab = C.sha256_file(lec), C.sha256_file(lab)
                        kb = proj / ".domain-kb"
                        (kb / "topics").mkdir(parents=True)
                        s1 = _make_source(
                            "SRC-01",
                            source_type="UNIVERSITY_MATERIAL",
                            title="Register reset",
                            source_origin="LOCAL_USER_PROVIDED",
                            source_role="PRIMARY_USER_MATERIAL",
                            local_path="lecture.md",
                            content_hash=h_lec,
                            topics=["reset"],
                        )
                        s2 = _make_source(
                            "SRC-02",
                            source_type="UNIVERSITY_MATERIAL",
                            title="Lab guide",
                            source_origin="LOCAL_USER_PROVIDED",
                            source_role="PRIMARY_USER_MATERIAL",
                            local_path="lab.md",
                            content_hash=h_lab,
                            topics=["setup hold"],
                        )
                        s_safe = _make_source(
                            "EXT-SAFE",
                            source_type="OFFICIAL_DOCUMENTATION",
                            title="Safety guide",
                            source_role="SUPPLEMENTARY_OFFICIAL",
                            source_origin="EXTERNAL_REMOTE",
                            conflict_status="SAFETY_OVERRIDE_REQUIRED",
                            conflict_with=["SRC-01"],
                            local_path="",
                            url="https://docs.example.org/safety",
                            verification_status="ONLINE_VERIFIED",
                            topics=["reset"],
                            supported_local_topics=["reset"],
                            primary_source_ids=["SRC-01"],
                            limitations="Safety override active.",
                        )
                        (kb / "source-registry.json").write_text(
                            json.dumps({"schema_version": "2.0.0", "sources": [s1, s2, s_safe]}),
                            encoding="utf-8",
                        )
                        (kb / "claims.json").write_text(
                            json.dumps(
                                {
                                    "schema_version": "1.0.0",
                                    "claims": [
                                        {
                                            "claim_id": "CLM-01",
                                            "claim_category": "GENERAL_CONCEPT",
                                            "claim_type": "VERIFIED_FACT",
                                            "claim_text": "Reset initializes registers.",
                                            "research_question_ids": ["RQ1"],
                                            "supported_local_topics": ["reset"],
                                            "evidence": [{"source_id": "SRC-01", "source_content_hash": h_lec, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                                        },
                                        {
                                            "claim_id": "CLM-02",
                                            "claim_category": "GENERAL_CONCEPT",
                                            "claim_type": "VERIFIED_FACT",
                                            "claim_text": "Setup hold timing unchanged rule.",
                                            "research_question_ids": ["RQ1"],
                                            "supported_local_topics": ["setup hold"],
                                            "evidence": [{"source_id": "SRC-02", "source_content_hash": h_lab, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                                        },
                                    ],
                                }
                            ),
                            encoding="utf-8",
                        )
                        (kb / "topics" / "main.md").write_text(
                            "# Reset Notes\n[PRIMARY MATERIAL] [VERIFIED FACT] Reset initializes registers tokenResetUnique (SRC-01).\n\n"
                            "# Combined Notes\n[PRIMARY MATERIAL] [VERIFIED FACT] Reset and setup hold combined note (SRC-01, SRC-02).\n",
                            encoding="utf-8",
                        )
                        (kb / "topics" / "lab.md").write_text(
                            "# Lab Notes\n[PRIMARY MATERIAL] [VERIFIED FACT] Setup hold timing unchanged rule (SRC-02).\n",
                            encoding="utf-8",
                        )
                        (kb / "topics" / "safety.md").write_text(
                            "<!-- conflict_status: SAFETY_OVERRIDE_REQUIRED -->\n"
                            "# Reset Safety\n"
                            "[SUPPLEMENTARY] [SAFETY WARNING] Never leave reset floating (EXT-SAFE).\n",
                            encoding="utf-8",
                        )
                        BKI.build_index(proj, force_fallback=json_only)
                        init_res = BKI.search_index(proj, "tokenResetUnique", scope="local_only", force_fallback=json_only)
                        self.assertEqual(init_res["answerability"], "ANSWERABLE")
                        cid_1 = next(r["chunk_id"] for r in init_res["results"] if not r["is_metadata_only"])
                        cid_comb = next(
                            r["chunk_id"]
                            for r in BKI.search_index(proj, "combined note", scope="local_only", force_fallback=json_only)["results"]
                            if not r["is_metadata_only"]
                        )
                        cid_2 = next(
                            r["chunk_id"]
                            for r in BKI.search_index(proj, "Setup hold timing unchanged", scope="local_only", force_fallback=json_only)["results"]
                            if not r["is_metadata_only"]
                        )

                        mut = dict(s1)
                        if mode == "retracted":
                            mut["publication_stage"] = "RETRACTED"
                        elif mode == "unreviewed":
                            mut["semantic_review_status"] = "UNREVIEWED"
                        else:
                            mut["verification_status"] = "REJECTED"
                        (kb / "source-registry.json").write_text(
                            json.dumps({"schema_version": "2.0.0", "sources": [mut, s2, s_safe]}),
                            encoding="utf-8",
                        )

                        fb_modes = (True,) if json_only else (False, True)
                        for scope in ("local_first", "local_only"):
                            for fb in fb_modes:
                                hashed_names: list[str] = []
                                orig_sha = C.sha256_file

                                def _spy_sha(p: Path) -> str:
                                    hashed_names.append(Path(p).name)
                                    return orig_sha(p)

                                with patch.object(C, "sha256_file", side_effect=_spy_sha):
                                    res_1 = BKI.search_index(proj, "tokenResetUnique", scope=scope, force_fallback=fb)
                                self.assertEqual(hashed_names.count("lecture.md"), 0, hashed_names)
                                self.assertEqual(res_1["answerability"], "STALE_EVIDENCE", res_1)
                                self.assertFalse(res_1["results"])
                                self.assertTrue(
                                    any("Never leave reset floating" in w["warning"] for w in res_1["safety_warnings"]),
                                    res_1,
                                )

                                hashed_comb: list[str] = []

                                def _spy_comb(p: Path) -> str:
                                    hashed_comb.append(Path(p).name)
                                    return orig_sha(p)

                                with patch.object(C, "sha256_file", side_effect=_spy_comb):
                                    res_comb = BKI.search_index(proj, "combined note", scope=scope, force_fallback=fb)
                                self.assertLessEqual(hashed_comb.count("lab.md"), 1, hashed_comb)
                                self.assertEqual(res_comb["answerability"], "STALE_EVIDENCE")
                                self.assertFalse(res_comb["results"])

                                res_2 = BKI.search_index(proj, "Setup hold timing unchanged", scope=scope, force_fallback=fb)
                                self.assertEqual(res_2["answerability"], "ANSWERABLE")
                                self.assertEqual(res_2["results"][0]["evidence_posture"], "VERIFIED_ELIGIBLE")

                            for f_scope in (None, scope):
                                with self.assertRaises(ValueError) as ctx_f1:
                                    BKI.fetch_chunk(proj, cid_1, scope=f_scope)
                                self.assertIn("STALE_SOURCE_DRIFT", str(ctx_f1.exception))
                                with self.assertRaises(ValueError) as ctx_fc:
                                    BKI.fetch_chunk(proj, cid_comb, scope=f_scope)
                                self.assertIn("STALE_SOURCE_DRIFT", str(ctx_fc.exception))
                                ok_2 = BKI.fetch_chunk(proj, cid_2, scope=f_scope)
                                self.assertEqual(ok_2["chunk"]["evidence_posture"], "VERIFIED_ELIGIBLE")

                        # Legacy indexed_source_hashes (without eligibility keys) still blocks RETRACTED & UNREVIEWED
                        idx_p = kb / "index.json"
                        idx_data = json.loads(idx_p.read_text(encoding="utf-8"))
                        legacy_sh = {
                            sid: {
                                "content_hash": info["content_hash"],
                                "local_path": info["local_path"],
                                "verification_status": info["verification_status"],
                            }
                            for sid, info in idx_data["indexed_source_hashes"].items()
                        }
                        idx_data["indexed_source_hashes"] = legacy_sh
                        idx_p.write_text(json.dumps(idx_data), encoding="utf-8")
                        if not json_only:
                            conn = sqlite3.connect(str(kb / "kb.sqlite"))
                            conn.execute(
                                "UPDATE kb_meta SET value = ? WHERE key = 'indexed_source_hashes'",
                                (json.dumps(legacy_sh, sort_keys=True),),
                            )
                            conn.commit()
                            conn.close()
                        res_leg = BKI.search_index(proj, "tokenResetUnique", scope="local_first", force_fallback=json_only)
                        self.assertEqual(res_leg["answerability"], "STALE_EVIDENCE")
                        self.assertFalse(res_leg["results"])
                        with self.assertRaises(ValueError):
                            BKI.fetch_chunk(proj, cid_1, scope="local_only")

                        # Rebuild with downgraded SRC-01: single-source becomes UNVERIFIED/PARTIALLY_ELIGIBLE, multi-source becomes PARTIALLY_ELIGIBLE
                        BKI.build_index(proj, force_fallback=json_only)
                        reb_comb = BKI.search_index(proj, "combined note", scope="local_only", force_fallback=json_only)
                        self.assertTrue(reb_comb["results"])
                        self.assertEqual(reb_comb["results"][0]["evidence_posture"], "PARTIALLY_ELIGIBLE")
                        self.assertEqual(reb_comb["answerability"], "PARTIALLY_ANSWERABLE")
                        reb_1 = BKI.search_index(proj, "tokenResetUnique", scope="local_only", force_fallback=json_only)
                        for row in reb_1["results"]:
                            self.assertNotEqual(row["evidence_posture"], "VERIFIED_ELIGIBLE")

            # Historical material (OUTDATED + historical_use_only=True + limitations) vs non-historical OUTDATED
            with tempfile.TemporaryDirectory() as td:
                proj_h = Path(td) / f"db4_03_hist_{storage}"
                _init_git_repo(proj_h)
                GP.apply_git_exclude(proj_h)
                hist_doc = proj_h / "v1_spec.md"
                cur_doc = proj_h / "v2_spec.md"
                hist_doc.write_text("# Spec v1\nLegacy reset timing rule tokenHistV1.\n", encoding="utf-8")
                cur_doc.write_text("# Spec v2\nCurrent reset timing rule tokenCurV2.\n", encoding="utf-8")
                h1, h2 = C.sha256_file(hist_doc), C.sha256_file(cur_doc)
                kb_h = proj_h / ".domain-kb"
                (kb_h / "topics").mkdir(parents=True)
                sh1 = _make_source(
                    "SRC-01",
                    source_type="UNIVERSITY_MATERIAL",
                    title="Spec v1",
                    source_origin="LOCAL_USER_PROVIDED",
                    source_role="PRIMARY_USER_MATERIAL",
                    local_path="v1_spec.md",
                    content_hash=h1,
                    topics=["reset"],
                )
                sh2 = _make_source(
                    "SRC-02",
                    source_type="UNIVERSITY_MATERIAL",
                    title="Spec v2",
                    source_origin="LOCAL_USER_PROVIDED",
                    source_role="PRIMARY_USER_MATERIAL",
                    local_path="v2_spec.md",
                    content_hash=h2,
                    topics=["reset"],
                )
                (kb_h / "source-registry.json").write_text(
                    json.dumps({"schema_version": "2.0.0", "sources": [sh1, sh2]}),
                    encoding="utf-8",
                )
                (kb_h / "topics" / "specs.md").write_text(
                    "# Spec v1 Section\n[PRIMARY MATERIAL] [VERIFIED FACT] Reset timing rule tokenHistV1 (SRC-01).\n\n"
                    "# Spec v2 Section\n[PRIMARY MATERIAL] [VERIFIED FACT] Reset timing rule tokenCurV2 (SRC-02).\n",
                    encoding="utf-8",
                )
                BKI.build_index(proj_h, force_fallback=json_only)
                cid_h = next(
                    r["chunk_id"]
                    for r in BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=json_only)["results"]
                    if not r["is_metadata_only"]
                )

                # Mark SRC-01 OUTDATED WITHOUT historical_use_only -> refused as stale drift
                sh1_out = dict(sh1, verification_status="OUTDATED", limitations="Superseded without historical flag.")
                (kb_h / "source-registry.json").write_text(
                    json.dumps({"schema_version": "2.0.0", "sources": [sh1_out, sh2]}),
                    encoding="utf-8",
                )
                res_out = BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=json_only)
                self.assertEqual(res_out["answerability"], "STALE_EVIDENCE")
                self.assertFalse(res_out["results"])
                with self.assertRaises(ValueError):
                    BKI.fetch_chunk(proj_h, cid_h, scope="local_only")

                # Mark SRC-01 OUTDATED WITH historical_use_only=True -> viewable with HISTORICAL_ONLY posture
                sh1_hist = dict(sh1, verification_status="OUTDATED", historical_use_only=True, limitations="Superseded by v2; retained for historical reference.")
                (kb_h / "source-registry.json").write_text(
                    json.dumps({"schema_version": "2.0.0", "sources": [sh1_hist, sh2]}),
                    encoding="utf-8",
                )
                for fb in ((True,) if json_only else (False, True)):
                    r_hist = BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=fb)
                    self.assertEqual(r_hist["answerability"], "HISTORICAL_ONLY", r_hist)
                    self.assertEqual(r_hist["results"][0]["evidence_posture"], "HISTORICAL_ONLY")
                    self.assertIn("historical-only", r_hist["primary_limitation_note"].lower())

                    r_mix = BKI.search_index(proj_h, "Reset timing rule", scope="local_first", force_fallback=fb)
                    self.assertEqual(r_mix["answerability"], "PARTIALLY_ANSWERABLE", r_mix)
                    self.assertEqual(r_mix["results"][0]["evidence_posture"], "VERIFIED_ELIGIBLE")
                    self.assertEqual(r_mix["results"][1]["evidence_posture"], "HISTORICAL_ONLY")

                fh = BKI.fetch_chunk(proj_h, cid_h, scope="local_only")
                self.assertEqual(fh["status"], "FOUND")
                self.assertTrue(fh["live_eligibility_reconciled"])
                self.assertEqual(fh["chunk"]["evidence_posture"], "HISTORICAL_ONLY")

                # Historical source rebuilt preserves HISTORICAL_ONLY, and later RETRACTED or file edit still blocks it
                BKI.build_index(proj_h, force_fallback=json_only)
                r_hist_reb = BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=json_only)
                self.assertEqual(r_hist_reb["answerability"], "HISTORICAL_ONLY")
                self.assertEqual(r_hist_reb["results"][0]["evidence_posture"], "HISTORICAL_ONLY")

                hist_doc.write_text("# Spec v1\nTampered.\n", encoding="utf-8")
                self.assertEqual(BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=json_only)["answerability"], "STALE_EVIDENCE")
                with self.assertRaises(ValueError):
                    BKI.fetch_chunk(proj_h, cid_h, scope="local_only")

                hist_doc.write_text("# Spec v1\nLegacy reset timing rule tokenHistV1.\n", encoding="utf-8")
                sh1_hist_ret = dict(sh1_hist, publication_stage="RETRACTED")
                (kb_h / "source-registry.json").write_text(
                    json.dumps({"schema_version": "2.0.0", "sources": [sh1_hist_ret, sh2]}),
                    encoding="utf-8",
                )
                self.assertEqual(BKI.search_index(proj_h, "tokenHistV1", scope="local_only", force_fallback=json_only)["answerability"], "STALE_EVIDENCE")
                with self.assertRaises(ValueError):
                    BKI.fetch_chunk(proj_h, cid_h, scope="local_only")


if __name__ == "__main__":
    unittest.main()
