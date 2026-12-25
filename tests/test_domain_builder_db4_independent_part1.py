"""db4 independent review fixes db4_01, db4_02, and portability guards."""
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


class TestDb4IndependentReviewFixesPart1(unittest.TestCase):
    def test_db4_01_live_source_drift_reconciliation_and_rebuild(self) -> None:
        custom_note_block = (
            "<!-- USER-NOTES:START -->\n"
            "## User Notes (Preserved Across Rebuilds)\n\n"
            "Keep custom user note intact across rebuilds.\n"
            "<!-- USER-NOTES:END -->\n"
        )
        for storage in ("sqlite_and_json", "json_only"):
            for action in ("edit", "delete"):
                with self.subTest(storage=storage, action=action):
                    with tempfile.TemporaryDirectory() as td:
                        proj = Path(td) / f"db4_01_{storage}_{action}"
                        _init_git_repo(proj)
                        GP.apply_git_exclude(proj)
                        slides = proj / "slides.md"
                        slides.write_text("# Section 1\nCourse clock skew convention follows rule A.\n", encoding="utf-8")
                        lab = proj / "lab.md"
                        lab.write_text("# Lab\nSetup hold unchanged lab rule.\n", encoding="utf-8")
                        h_a = C.sha256_file(slides)
                        h_lab = C.sha256_file(lab)

                        s1 = _make_source(
                            "SRC-01",
                            source_type="UNIVERSITY_MATERIAL",
                            title="Course Slides",
                            source_origin="LOCAL_USER_PROVIDED",
                            source_role="PRIMARY_USER_MATERIAL",
                            local_path="slides.md",
                            content_hash=h_a,
                            topics=["clock skew"],
                        )
                        s2 = _make_source(
                            "SRC-02",
                            source_type="UNIVERSITY_MATERIAL",
                            title="Lab Guide",
                            source_origin="LOCAL_USER_PROVIDED",
                            source_role="PRIMARY_USER_MATERIAL",
                            local_path="lab.md",
                            content_hash=h_lab,
                            topics=["setup hold"],
                        )
                        s_safe = _make_source(
                            "EXT-SAFE",
                            title="Electrical Safety Reference",
                            source_role="SUPPLEMENTARY_OFFICIAL",
                            source_origin="EXTERNAL_REMOTE",
                            authority_scope="SAFETY_CONSTRAINT",
                            conflict_status="SAFETY_OVERRIDE_REQUIRED",
                            conflict_with=["SRC-01"],
                            local_path="",
                            url="https://docs.example.org/safety",
                            verification_status="ONLINE_VERIFIED",
                            topics=["clock skew"],
                            supported_local_topics=["clock skew"],
                            primary_source_ids=["SRC-01"],
                            limitations="Safety override active for clock skew timing margin.",
                        )
                        kb = proj / ".domain-kb"
                        (kb / "topics").mkdir(parents=True)
                        (kb / "conflicts.md").write_text(
                            "# Conflicts\n[CONFLICT] Safety constraint active between SRC-01 and EXT-SAFE.\n",
                            encoding="utf-8",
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
                                            "claim_text": "Course clock skew convention follows rule A.",
                                            "research_question_ids": ["RQ1"],
                                            "supported_local_topics": ["clock skew"],
                                            "evidence": [
                                                {
                                                    "source_id": "SRC-01",
                                                    "source_content_hash": h_a,
                                                    "location": "Section 1",
                                                    "support_level": "DIRECTLY_SUPPORTED",
                                                }
                                            ],
                                        },
                                        {
                                            "claim_id": "CLM-02",
                                            "claim_category": "GENERAL_CONCEPT",
                                            "claim_type": "VERIFIED_FACT",
                                            "claim_text": "Setup hold unchanged lab rule.",
                                            "research_question_ids": ["RQ1"],
                                            "supported_local_topics": ["setup hold"],
                                            "evidence": [
                                                {
                                                    "source_id": "SRC-02",
                                                    "source_content_hash": h_lab,
                                                    "location": "Section 1",
                                                    "support_level": "DIRECTLY_SUPPORTED",
                                                }
                                            ],
                                        },
                                    ],
                                }
                            ),
                            encoding="utf-8",
                        )
                        (kb / "topics" / "main.md").write_text(
                            "# Rule Alpha\n"
                            "[PRIMARY MATERIAL] [VERIFIED FACT] Clock skew rule A tokenAlphaRev section one (SRC-01).\n\n"
                            "# Rule Beta\n"
                            "[PRIMARY MATERIAL] [VERIFIED FACT] Clock skew rule A tokenAlphaRev section two (SRC-01).\n\n"
                            "# Rule Gamma\n"
                            "[PRIMARY MATERIAL] [VERIFIED FACT] Clock skew rule A tokenAlphaRev section three (SRC-01).\n",
                            encoding="utf-8",
                        )
                        (kb / "topics" / "lab.md").write_text(
                            "# Lab Guide\n[PRIMARY MATERIAL] [VERIFIED FACT] Setup hold unchanged lab rule (SRC-02).\n",
                            encoding="utf-8",
                        )
                        (kb / "topics" / "safety.md").write_text(
                            "<!-- conflict_status: SAFETY_OVERRIDE_REQUIRED -->\n"
                            "# Safety Caution\n"
                            "[SUPPLEMENTARY] [SAFETY WARNING] Keep clock skew margin strictly positive (EXT-SAFE).\n",
                            encoding="utf-8",
                        )
                        (kb / "index.md").write_text(custom_note_block, encoding="utf-8")

                        json_only = storage == "json_only"
                        build_1 = BKI.build_index(proj, force_fallback=json_only)
                        if json_only:
                            self.assertFalse((kb / "kb.sqlite").exists())
                            self.assertEqual(build_1["backend"], "json-fallback")
                        else:
                            self.assertTrue((kb / "kb.sqlite").is_file())
                            self.assertEqual(build_1["backend"], "sqlite-fts5")

                        init_a = BKI.search_index(proj, "clock skew rule A", scope="local_only", force_fallback=json_only)
                        self.assertEqual(init_a["answerability"], "ANSWERABLE")
                        row_a = next(r for r in init_a["results"] if not r["is_metadata_only"])
                        cid_a = row_a["chunk_id"]
                        sha_a = row_a["content_sha256"]
                        gen_a = init_a["index_generation_id"]

                        init_lab = BKI.search_index(proj, "Setup hold unchanged", scope="local_only", force_fallback=json_only)
                        self.assertEqual(init_lab["answerability"], "ANSWERABLE")
                        cid_lab = next(r for r in init_lab["results"] if not r["is_metadata_only"])["chunk_id"]

                        if action == "edit":
                            slides.write_text("# Section 1\nCourse clock skew convention follows rule B.\n", encoding="utf-8")
                        else:
                            slides.unlink()

                        fb_modes = (True,) if json_only else (False, True)
                        for scope in ("local_first", "local_only"):
                            for fb in fb_modes:
                                hashed_paths: list[str] = []
                                orig_sha = C.sha256_file

                                def _spy_sha(p: Path) -> str:
                                    hashed_paths.append(Path(p).name)
                                    return orig_sha(p)

                                with patch.object(C, "sha256_file", side_effect=_spy_sha):
                                    res_a = BKI.search_index(proj, "clock skew rule A", scope=scope, force_fallback=fb)
                                if action == "edit":
                                    self.assertLessEqual(hashed_paths.count("slides.md"), 1, hashed_paths)
                                stale_hits = [
                                    r["chunk_id"]
                                    for r in res_a["results"]
                                    if "rule A" in r["snippet"] and r["evidence_posture"] == "VERIFIED_ELIGIBLE"
                                ]
                                self.assertFalse(stale_hits, res_a)
                                self.assertEqual(res_a["answerability"], "STALE_EVIDENCE", res_a)
                                self.assertEqual(res_a["excluded_stale_count"], 3, res_a)
                                self.assertTrue(any(d["source_id"] == "SRC-01" for d in res_a["stale_sources"]), res_a)
                                self.assertIn("SRC-01", res_a["primary_limitation_note"])
                                self.assertTrue(
                                    any("Keep clock skew margin strictly positive" in w["warning"] for w in res_a["safety_warnings"]),
                                    res_a,
                                )

                                res_lab = BKI.search_index(proj, "Setup hold unchanged", scope=scope, force_fallback=fb)
                                self.assertEqual(res_lab["answerability"], "ANSWERABLE", res_lab)
                                self.assertEqual(res_lab["results"][0]["rel_path"], "topics/lab.md")
                                self.assertEqual(res_lab["results"][0]["evidence_posture"], "VERIFIED_ELIGIBLE")

                            for fetch_scope in (None, scope):
                                with self.assertRaises(ValueError) as ctx_stale:
                                    BKI.fetch_chunk(proj, cid_a, scope=fetch_scope)
                                self.assertRegex(
                                    str(ctx_stale.exception),
                                    r"(?i)stale|drift|missing|scope_violation|source.changed|hash.mismatch",
                                )
                                ok_lab = BKI.fetch_chunk(proj, cid_lab, scope=fetch_scope)
                                self.assertEqual(ok_lab["status"], "FOUND")
                                self.assertEqual(ok_lab["chunk"]["evidence_posture"], "VERIFIED_ELIGIBLE")

                        # Registry updated to rule B hash WITHOUT rebuilding index must still block stale rule A chunks
                        if action == "edit":
                            h_b = C.sha256_file(slides)
                            s1_b = dict(s1, content_hash=h_b)
                            (kb / "source-registry.json").write_text(
                                json.dumps({"schema_version": "2.0.0", "sources": [s1_b, s2, s_safe]}),
                                encoding="utf-8",
                            )
                            res_reg_drift = BKI.search_index(proj, "clock skew rule A", scope="local_first", force_fallback=json_only)
                            self.assertEqual(res_reg_drift["answerability"], "STALE_EVIDENCE")
                            self.assertFalse(res_reg_drift["results"])
                            with self.assertRaises(ValueError) as ctx_reg_drift:
                                BKI.fetch_chunk(proj, cid_a, scope="local_first")
                            self.assertIn("STALE_SOURCE_DRIFT", str(ctx_reg_drift.exception))
                        else:
                            slides.write_text("# Section 1\nCourse clock skew convention follows rule B.\n", encoding="utf-8")
                            h_b = C.sha256_file(slides)
                            s1_b = dict(s1, content_hash=h_b)
                            (kb / "source-registry.json").write_text(
                                json.dumps({"schema_version": "2.0.0", "sources": [s1_b, s2, s_safe]}),
                                encoding="utf-8",
                            )

                        # Update evidence + KB prose to rule B and rebuild index -> only rule B answers as current
                        claims_b = json.loads((kb / "claims.json").read_text(encoding="utf-8"))
                        claims_b["claims"][0]["claim_text"] = "Course clock skew convention follows rule B."
                        claims_b["claims"][0]["evidence"][0]["source_content_hash"] = h_b
                        (kb / "claims.json").write_text(json.dumps(claims_b), encoding="utf-8")
                        (kb / "topics" / "main.md").write_text(
                            "# Rule Beta Revised\n[PRIMARY MATERIAL] [VERIFIED FACT] Clock skew rule B tokenBetaRev revised convention (SRC-01).\n",
                            encoding="utf-8",
                        )
                        BKI.build_index(proj, force_fallback=json_only)
                        for scope in ("local_first", "local_only"):
                            for fb in fb_modes:
                                res_b = BKI.search_index(proj, "clock skew rule B", scope=scope, force_fallback=fb)
                                self.assertEqual(res_b["answerability"], "ANSWERABLE", res_b)
                                self.assertEqual(res_b["excluded_stale_count"], 0)
                                b_hits = [r for r in res_b["results"] if "rule B" in r["snippet"]]
                                self.assertTrue(b_hits, res_b)
                                self.assertEqual(b_hits[0]["evidence_posture"], "VERIFIED_ELIGIBLE")
                                old_a = BKI.search_index(proj, "clock skew rule A", scope=scope, force_fallback=fb)
                                self.assertFalse(any("rule A" in r["snippet"] or "tokenAlphaRev" in r["snippet"] for r in old_a["results"]), old_a)
                                old_tok = BKI.search_index(proj, "tokenAlphaRev", scope=scope, force_fallback=fb)
                                self.assertEqual(old_tok["count"], 0)
                                self.assertEqual(old_tok["answerability"], "INSUFFICIENT_KNOWLEDGE")

                        new_cid_b = next(
                            r["chunk_id"]
                            for r in BKI.search_index(proj, "clock skew rule B", scope="local_only", force_fallback=json_only)["results"]
                            if not r["is_metadata_only"]
                        )
                        fetched_b = BKI.fetch_chunk(proj, new_cid_b, scope="local_only")
                        self.assertEqual(fetched_b["status"], "FOUND")
                        self.assertEqual(fetched_b["chunk"]["evidence_posture"], "VERIFIED_ELIGIBLE")
                        self.assertIn("rule B", fetched_b["chunk"]["body"])
                        with self.assertRaises(ValueError):
                            BKI.fetch_chunk(proj, new_cid_b, expected_generation=gen_a, scope="local_only")
                        with self.assertRaises(ValueError):
                            BKI.fetch_chunk(proj, new_cid_b, expected_sha256=sha_a, scope="local_only")
                        self.assertIn("Keep custom user note intact across rebuilds.", (kb / "index.md").read_text(encoding="utf-8"))

    def test_db4_02_question_wording_cannot_expand_claim_topic_coverage(self) -> None:
        a_topic, b_topic = "clock skew", "asynchronous reset"

        def _run_case(depth: str, *, rq: str, claim_text: str, supported_topics: list[str] | None) -> dict:
            with tempfile.TemporaryDirectory() as td:
                proj = Path(td) / f"db4_02_{depth.lower()}"
                _init_git_repo(proj)
                GP.apply_git_exclude(proj)
                doc = proj / "slides.md"
                doc.write_text(
                    "# Section 1\nCourse clock skew convention follows rule A. "
                    "An asynchronous reset is independent of the clock edge.\n",
                    encoding="utf-8",
                )
                h_doc = C.sha256_file(doc)
                kb = proj / ".domain-kb"
                (kb / "topics").mkdir(parents=True)
                src = _make_source(
                    "SRC-01",
                    source_type="UNIVERSITY_MATERIAL",
                    title="Course",
                    source_origin="LOCAL_USER_PROVIDED",
                    source_role="PRIMARY_USER_MATERIAL",
                    local_path="slides.md",
                    content_hash=h_doc,
                    topics=[a_topic, b_topic],
                )
                claim_obj: dict = {
                    "claim_id": "CLM-01",
                    "claim_category": "GENERAL_CONCEPT",
                    "claim_type": "VERIFIED_FACT",
                    "claim_text": claim_text,
                    "research_question_ids": ["RQ1"],
                    "evidence": [
                        {
                            "source_id": "SRC-01",
                            "source_content_hash": h_doc,
                            "location": "Section 1",
                            "support_level": "DIRECTLY_SUPPORTED",
                        }
                    ],
                }
                if supported_topics is not None:
                    claim_obj["supported_local_topics"] = supported_topics
                (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [src]}), encoding="utf-8")
                (kb / "claims.json").write_text(json.dumps({"schema_version": "1.0.0", "claims": [claim_obj]}), encoding="utf-8")
                (kb / "topics" / "main.md").write_text(f"# Notes\n[PRIMARY MATERIAL] [VERIFIED FACT] {claim_text} (SRC-01).\n", encoding="utf-8")
                RP.init_plan(
                    proj,
                    depth=depth,
                    modes=["B"],
                    core_topics=[a_topic, b_topic],
                    research_questions=[rq],
                    core_source_ids=["SRC-01"],
                    primary_source_ids=["SRC-01"],
                    required_primary_source_ids=["SRC-01"],
                    required_primary_topics=[a_topic, b_topic],
                )
                RP.record_progress(proj, completed_unit=rq, sources_delta=1, documents_delta=1)
                return RP.validate_depth_completion(proj)

        for depth in ("STANDARD", "DEEP"):
            with self.subTest(depth=depth, case="short_question_control"):
                v = _run_case(depth, rq="RQ1: Clock skew", claim_text="Clock skew follows rule A.", supported_topics=[a_topic])
                self.assertFalse(v["ready"], v)
                self.assertIn(b_topic, v["missing_required_primary_topics"])

            with self.subTest(depth=depth, case="compound_question_explicit_single_topic"):
                v = _run_case(depth, rq="RQ1: Clock skew and asynchronous reset", claim_text="Clock skew follows rule A.", supported_topics=[a_topic])
                self.assertFalse(v["ready"], v)
                self.assertIn(b_topic, v["missing_required_primary_topics"])

            with self.subTest(depth=depth, case="compound_question_omitted_supported_topics"):
                v = _run_case(depth, rq="RQ1: Clock skew and asynchronous reset", claim_text="Clock skew follows rule A.", supported_topics=None)
                self.assertFalse(v["ready"], v)
                self.assertIn(b_topic, v["missing_required_primary_topics"])

            with self.subTest(depth=depth, case="explicit_supported_topics_blocks_contrastive_text_expansion"):
                v = _run_case(
                    depth,
                    rq="RQ1: Clock skew and asynchronous reset",
                    claim_text="Unlike asynchronous reset, clock skew follows rule A.",
                    supported_topics=[a_topic],
                )
                self.assertFalse(v["ready"], v)
                self.assertIn(b_topic, v["missing_required_primary_topics"])

            with self.subTest(depth=depth, case="multi_topic_explicit_supported_control"):
                v = _run_case(
                    depth,
                    rq="RQ1: Clock skew and asynchronous reset",
                    claim_text="Clock skew follows rule A and asynchronous reset is independent of the clock edge.",
                    supported_topics=[a_topic, b_topic],
                )
                self.assertTrue(v["ready"], v)
                self.assertEqual(v["missing_required_primary_topics"], [])

            with self.subTest(depth=depth, case="multi_topic_claim_text_omitted_supported_topics_control"):
                v = _run_case(
                    depth,
                    rq="RQ1: Clock skew and asynchronous reset",
                    claim_text="Clock skew follows rule A and asynchronous reset is independent of the clock edge.",
                    supported_topics=None,
                )
                self.assertTrue(v["ready"], v)
                self.assertEqual(v["missing_required_primary_topics"], [])

    def test_r2_12_and_r2_15_portability_guards(self) -> None:
        orig_plat = sys.platform
        with patch.object(DKC, "_is_case_insensitive_fs", return_value=True):
            self.assertEqual(sys.platform, orig_plat)
            self.assertEqual(DKC._fs_key("RESEARCH-STATE.JSON"), "research-state.json")
        with self.assertRaises(unittest.SkipTest) as ctx_ps:
            _resolve_powershell_exe(platform_name="linux", which_fn=lambda _cmd: None)
        self.assertIn("BLOCKED_ENVIRONMENT", str(ctx_ps.exception))

if __name__ == "__main__":
    unittest.main()
