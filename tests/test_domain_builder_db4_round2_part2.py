"""Codex db4 Round 2 remediation tests r2_10 to r2_22."""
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


class TestCodexDb4Round2RemediationPart2(unittest.TestCase):
    def test_r2_10_stale_claim_survives_upgrade_legacy_format_and_unreconciled_completion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_10"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            doc_p = proj / "pri.md"
            doc_p.write_text("Timing v1.\n", encoding="utf-8")
            h1 = C.sha256_file(doc_p)
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=h1, topics=["timing"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing v1 margin.", "research_question_ids": ["RQ1"], "evidence": [{"source_id": "SRC-01", "source_content_hash": h1, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["timing"], research_questions=["RQ1: Timing"], core_source_ids=["SRC-01"], primary_source_ids=["SRC-01"], allow_unexcluded=True)
            RP.record_progress(proj, completed_unit="RQ1: Timing", sources_delta=1, documents_delta=1, allow_unexcluded=True)
            self.assertTrue(RP.validate_depth_completion(proj)["ready"])

            # Mutate local file & update registry -> skip record_progress and call validate_depth_completion directly -> blocked!
            doc_p.write_text("Timing v2 changed.\n", encoding="utf-8")
            h2 = C.sha256_file(doc_p)
            s1_v2 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=h2, topics=["timing"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1_v2]}), encoding="utf-8")
            comp_unrec = RP.validate_depth_completion(proj)
            self.assertFalse(comp_unrec["ready"])
            self.assertTrue(any("unreconciled source drift" in b.lower() for b in comp_unrec["blockers"]), comp_unrec["blockers"])

            # Reconcile -> CLM-01 invalidated -> upgrade_depth CANNOT clear it -> legacy flat source_ids CANNOT clear it!
            st1 = RP.record_progress(proj, reconcile_registry=True, allow_unexcluded=True)
            self.assertIn("CLM-01", st1["invalidated_claims"])
            up = RP.upgrade_depth(proj, target_depth="DEEP", allow_unexcluded=True)
            self.assertIn("CLM-01", up["invalidated_claims"])
            self.assertFalse(RP.validate_depth_completion(proj)["ready"])

            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing v2 legacy.", "research_question_ids": ["RQ1"], "source_ids": ["SRC-01"], "evidence_locations": ["Section 1"], "support_level": "DIRECTLY_SUPPORTED"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            st2 = RP.record_progress(proj, reconcile_registry=True, allow_unexcluded=True)
            self.assertIn("CLM-01", st2["invalidated_claims"])
            self.assertFalse(RP.validate_depth_completion(proj)["ready"])

    def test_r2_11_fuzzy_topic_and_removed_primary_supplementary_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # Case A: Fuzzy topic ("timing" vs "timing model") marks EXT-01 stale in BOTH detector AND planner
            proj = Path(td) / "r2_11a"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            doc_p = proj / "pri.md"
            doc_p.write_text("Timing v1.\n", encoding="utf-8")
            h1 = C.sha256_file(doc_p)
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=h1, topics=["timing"])
            s_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/t", verification_status="ONLINE_VERIFIED", topics=["timing model"], supported_local_topics=["timing model"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s_ext]}), encoding="utf-8")
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["timing"], primary_source_ids=["SRC-01"], allow_unexcluded=True)
            doc_p.write_text("Timing v2.\n", encoding="utf-8")
            h2 = C.sha256_file(doc_p)
            s1_v2 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=h2, topics=["timing"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1_v2, s_ext]}), encoding="utf-8")
            det = DKC._find_stale_supplementary_mappings(kb, {"pri.md"}, set(), {"pri.md": {"sha256": h2}}, project_root=proj)
            st = RP.record_progress(proj, reconcile_registry=True, allow_unexcluded=True)
            self.assertEqual([x["source_id"] for x in det["stale_supplementary_mappings"]], ["EXT-01"])
            self.assertIn("EXT-01", st["stale_external_mappings"])

            # Case B: Removing SRC-01 from registry while EXT-01 declares primary_source_ids=["SRC-01"] stays flagged
            proj_b = Path(td) / "r2_11b"
            kb_b = proj_b / ".domain-kb"
            (kb_b / "topics").mkdir(parents=True)
            doc_b = proj_b / "pri.md"
            doc_b.write_text("Timing v1.\n", encoding="utf-8")
            hb = C.sha256_file(doc_b)
            sb_1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hb, topics=["timing"])
            sb_ext = _make_source("EXT-01", source_role="SUPPLEMENTARY_OFFICIAL", source_origin="EXTERNAL_REMOTE", local_path="", url="https://docs.python.org/t", verification_status="ONLINE_VERIFIED", topics=["timing"], supported_local_topics=["timing"], primary_source_ids=["SRC-01"])
            (kb_b / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [sb_1, sb_ext]}), encoding="utf-8")
            RP.init_plan(proj_b, depth="STANDARD", modes=["B"], core_topics=["timing"], allow_unexcluded=True)
            (kb_b / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [sb_ext]}), encoding="utf-8")
            st_b = RP.record_progress(proj_b, reconcile_registry=True, allow_unexcluded=True)
            self.assertIn("SRC-01", st_b["invalidated_sources"])
            self.assertIn("EXT-01", st_b["stale_external_mappings"])

    def test_r2_12_windows_protected_kb_case_and_dotfile_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "r2_12"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "notes.md").write_text("# Normal notes\n", encoding="utf-8")
            (kb / "research-state.json").write_text('{"keep": true}\n', encoding="utf-8")
            (kb / "index.md").write_text("# Protected Index\n", encoding="utf-8")
            DKC.take_snapshot(proj, allow_unexcluded=True)

            prop = root / "prop_r2_12"
            (prop / "kb" / "Backups").mkdir(parents=True)
            (prop / "kb" / "RESEARCH-STATE.JSON").write_text('{"pwn": true}\n', encoding="utf-8")
            (prop / "kb" / "INDEX.MD").write_text("# PWNED\n", encoding="utf-8")
            (prop / "kb" / "Backups" / "a.md").write_text("# PWNED BACKUP\n", encoding="utf-8")
            (prop / "kb" / ".notes.md").write_text("# Dotfile note\n", encoding="utf-8")

            orig_platform = sys.platform
            if sys.platform == "win32":
                self.assertTrue(DKC._is_case_insensitive_fs())
                fs_ctx = contextlib.nullcontext()
            else:
                fs_ctx = patch.object(DKC, "_is_case_insensitive_fs", return_value=True)

            with fs_ctx:
                self.assertEqual(sys.platform, orig_platform)
                ap = DKC.apply_update(proj, prop, allow_unexcluded=True)
                self.assertIn(".domain-kb/.notes.md", ap["updated"])
                self.assertNotIn(".domain-kb/RESEARCH-STATE.JSON", ap["updated"])
                self.assertNotIn(".domain-kb/INDEX.MD", ap["updated"])
                self.assertNotIn(".domain-kb/Backups/a.md", ap["updated"])
                self.assertTrue((kb / ".notes.md").is_file())
                self.assertEqual((kb / "notes.md").read_text(encoding="utf-8"), "# Normal notes\n")
                self.assertEqual((kb / "research-state.json").read_text(encoding="utf-8"), '{"keep": true}\n')
                self.assertEqual((kb / "index.md").read_text(encoding="utf-8"), "# Protected Index\n")

    def test_r2_13_classification_to_plan_and_post_journal_concurrent_edit_protection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "r2_13"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            guide = kb / "topics" / "Guide.md"
            guide.write_text("# A\n", encoding="utf-8")
            DKC.take_snapshot(proj, allow_unexcluded=True)
            prop = root / "prop_r2_13"
            (prop / "kb" / "topics").mkdir(parents=True)
            (prop / "kb" / "topics" / "Guide.md").write_text("# B\n", encoding="utf-8")

            # Case 1: Concurrent edit between classification in _diff_changes_internal and _plan pre_hash check -> aborts!
            orig_diff = DKC._diff_changes_internal
            def race_after_diff(*args, **kwargs):
                res = orig_diff(*args, **kwargs)
                guide.write_text("# USER_EDIT_BETWEEN_DIFF_AND_PLAN\n", encoding="utf-8")
                return res

            with patch.object(DKC, "_diff_changes_internal", side_effect=race_after_diff):
                with self.assertRaises(RuntimeError) as ctx_d:
                    DKC.apply_update(proj, prop, dry_run=True, allow_unexcluded=True)
            self.assertIn("CONCURRENT_MODIFICATION", str(ctx_d.exception))
            self.assertEqual(guide.read_text(encoding="utf-8"), "# USER_EDIT_BETWEEN_DIFF_AND_PLAN\n")

            # Case 2: Reset Guide to A, then inject concurrent edit AFTER journal write right before payload write -> rolls back & keeps edit!
            guide.write_text("# A\n", encoding="utf-8")
            DKC.take_snapshot(proj, allow_unexcluded=True)
            orig_wjson = C.atomic_write_json
            race_j = {"fired": False}

            def race_post_journal(p: Path, obj, **kwargs):
                orig_wjson(p, obj, **kwargs)
                if p.name == "journal.json" and isinstance(obj, dict) and obj.get("kb_touched_files") and not race_j["fired"]:
                    race_j["fired"] = True
                    guide.write_text("# USER_EDIT_AFTER_JOURNAL\n", encoding="utf-8")

            with patch.object(C, "atomic_write_json", side_effect=race_post_journal):
                with self.assertRaises(RuntimeError) as ctx_j:
                    DKC.apply_update(proj, prop, allow_unexcluded=True)
            self.assertIn("CONCURRENT_MODIFICATION", str(ctx_j.exception))
            self.assertEqual(guide.read_text(encoding="utf-8"), "# USER_EDIT_AFTER_JOURNAL\n")

    def test_r2_14_claim_secret_personal_path_and_recursive_json_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_14"
            kb = proj / ".domain-kb"
            kb.mkdir(parents=True)
            (proj / "pri.md").write_text("Primary rule.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            fake_tok = "GITHUB_TOKEN=" + "DemoOnly12345Abc"
            fake_path = "C:\\Us" + "ers\\Example\\abc.txt"
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {
                                "claim_id": "CLM-SEC",
                                "claim_category": "METHOD_DETAIL",
                                "claim_type": "VERIFIED_FACT",
                                "claim_text": f"Bad text {fake_tok} from {fake_path}",
                                "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            vs_out = VS.validate_registry(kb / "source-registry.json", project_root=proj)
            self.assertFalse(vs_out["claims_validation"]["valid"])
            serialized = json.dumps(vs_out)
            self.assertNotIn("DemoOnly12345Abc", serialized)
            self.assertNotIn("Example", serialized)
            summary_txt = vs_out["claims_validation"]["claims_summary"][0]["claim_text"]
            self.assertIn("[REDACTED]", summary_txt)
            self.assertIn("<USER_PATH>", summary_txt)

    def test_r2_15_git_privacy_tracked_builder_skill_and_central_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Negative: tracked generated skill .agents/skills/demo/SKILL.md -> TRACKED_PRIVATE_KNOWLEDGE
            proj_bad = root / "tracked_skill"
            _init_git_repo(proj_bad)
            GP.apply_git_exclude(proj_bad)
            (proj_bad / ".agents" / "skills" / "demo").mkdir(parents=True)
            (proj_bad / ".agents" / "skills" / "demo" / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
            _git(proj_bad, "add", "-f", ".agents/skills/demo/SKILL.md")
            priv_bad = GP.inspect_git_privacy(proj_bad)
            self.assertEqual(priv_bad["status"], "TRACKED_PRIVATE_KNOWLEDGE")
            self.assertFalse(priv_bad["safe_to_write_kb"])
            self.assertIn(".agents/skills/demo/SKILL.md", priv_bad["tracked_skill_files"])

            # Positive control: tracked central skill .agents/skills/pdf/SKILL.md without builder metadata stays PROTECTED
            proj_cen = root / "tracked_central"
            _init_git_repo(proj_cen)
            GP.apply_git_exclude(proj_cen)
            (proj_cen / ".agents" / "skills" / "pdf").mkdir(parents=True)
            (proj_cen / ".agents" / "skills" / "pdf" / "SKILL.md").write_text("# Central PDF\n", encoding="utf-8")
            _git(proj_cen, "add", "-f", ".agents/skills/pdf/SKILL.md")
            priv_cen = GP.inspect_git_privacy(proj_cen)
            self.assertEqual(priv_cen["status"], "PROTECTED")
            self.assertTrue(priv_cen["safe_to_write_kb"])
            self.assertEqual(priv_cen["tracked_skill_files"], [])

            # Verify use-skills.ps1 ALSO warns TRACKED_PRIVATE_KNOWLEDGE on tracked builder-scoped skill
            with self.subTest(installer="use-skills.ps1"):
                ps_exe = _resolve_powershell_exe()
                ps_res = subprocess.run(
                    [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(LAUNCHER), "-Skill", "pdf", "-Target", str(proj_bad), "-Force", "-SkipLanguagePolicy", "-WarningAction", "Continue"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=60,
                    check=False,
                )
                self.assertEqual(ps_res.returncode, 0, ps_res.stderr)
                self.assertIn("TRACKED_PRIVATE_KNOWLEDGE", ps_res.stdout + ps_res.stderr)

    def test_r2_16_unicode_compatibility_micro_mu_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_16"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Microamp measurement.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["power"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "topics" / "power.md").write_text("# Power\n[PRIMARY MATERIAL] Deep-sleep draw is 15 \u00b5A (SRC-01).\n", encoding="utf-8")
            BKI.build_index(proj)
            r_fts = BKI.search_index(proj, "15 \u03bcA", force_fallback=False)
            r_jsn = BKI.search_index(proj, "15 \u03bcA", force_fallback=True)
            self.assertEqual(r_fts["backend"], "sqlite-fts5")
            self.assertEqual(r_jsn["backend"], "json-fallback")
            self.assertEqual(r_fts["answerability"], "ANSWERABLE")
            self.assertEqual(r_jsn["answerability"], "ANSWERABLE")
            self.assertEqual(r_fts["results"][0]["chunk_id"], r_jsn["results"][0]["chunk_id"])

    def test_r2_17_malformed_distinction_tag_and_unresolved_declared_source_ids(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_17"
            proj.mkdir(parents=True)
            (proj / "pri.md").write_text("Primary.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp)
            reg = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s1]}, project_root=proj)

            for bad_tag in (False, []):
                clm_res = E.validate_claims_data(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-1", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "distinction_tag": bad_tag, "claim_text": "Fact.", "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    },
                    reg["sources_by_id"],
                    reg["eligibility_by_id"],
                    reg["work_groups"],
                )
                self.assertFalse(clm_res["valid"])
                self.assertTrue(any("distinction_tag must be a string" in e for e in clm_res["errors"]), clm_res["errors"])

            clm_unk = E.validate_claims_data(
                {
                    "schema_version": "1.0.0",
                    "claims": [
                        {"claim_id": "CLM-2", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "primary_source_ids": ["NOT-HERE"], "claim_text": "Fact.", "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                    ],
                },
                reg["sources_by_id"],
                reg["eligibility_by_id"],
                reg["work_groups"],
            )
            self.assertFalse(clm_unk["valid"])
            self.assertTrue(any("NOT-HERE" in e for e in clm_unk["errors"]), clm_unk["errors"])

    def test_r2_18_zero_substantive_claims_blocks_ready_status(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_18"
            proj.mkdir(parents=True)
            (proj / "pri.md").write_text("Primary.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp)
            reg = E.validate_source_registry_data({"schema_version": "2.0.0", "sources": [s1]}, project_root=proj)
            for ctype in ("ASSUMPTION", "PROJECT_POLICY"):
                clm_res = E.validate_claims_data(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-NONSUB", "claim_category": "METHOD_DETAIL", "claim_type": ctype, "claim_text": "Assumption or policy with evidence.", "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    },
                    reg["sources_by_id"],
                    reg["eligibility_by_id"],
                    reg["work_groups"],
                )
                dims, readiness = E.evaluate_dimensions_and_readiness(reg, clm_res, checked_skills=1)
                self.assertEqual(dims["claim_grounding"], "INSUFFICIENT")
                self.assertNotEqual(readiness, "READY")

    def test_r2_19_reconcile_prunes_removed_unreferenced_cached_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_19"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            pri_p = proj / "pri.md"
            pri_p.write_text("Primary timing.\n", encoding="utf-8")
            hp = C.sha256_file(pri_p)
            sup_pdf = proj / "external" / "sup.pdf"
            _make_pdf(sup_pdf, ["Sup page 1", "Sup page 2"])
            hs = C.sha256_file(sup_pdf)
            s_pri = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing"])
            s_sup = _make_source("EXT-PDF", source_type="PEER_REVIEWED", source_role="SUPPLEMENTARY_ACADEMIC", source_origin="EXTERNAL_DOWNLOADED_LOCAL", local_path="external/sup.pdf", content_hash=hs, total_pages=2, pages_read=[1, 2], topics=["timing"], supported_local_topics=["timing"], primary_source_ids=["SRC-01"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri, s_sup]}), encoding="utf-8")
            (kb / "claims.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "claims": [
                            {"claim_id": "CLM-01", "claim_category": "METHOD_DETAIL", "claim_type": "VERIFIED_FACT", "claim_text": "Timing fact.", "evidence": [{"source_id": "SRC-01", "source_content_hash": hp, "location": "Section 1", "support_level": "DIRECTLY_SUPPORTED"}]}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            RP.init_plan(proj, depth="STANDARD", modes=["B"], core_topics=["timing"], primary_source_ids=["SRC-01"], allow_unexcluded=True)
            RP.record_progress(proj, completed_unit="timing", sources_delta=1, documents_delta=1, cached_reuse_entries=[{"source_id": "EXT-PDF", "content_hash": hs, "pages": [1, 2]}], allow_unexcluded=True)

            # Remove unreferenced cached EXT-PDF from registry and reconcile -> ledger pruned cleanly & STANDARD_COMPLETE!
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s_pri]}), encoding="utf-8")
            st = RP.record_progress(proj, reconcile_registry=True, allow_unexcluded=True)
            self.assertEqual(st["cache_reuse_ledger"], [])
            comp = RP.validate_depth_completion(proj)
            self.assertTrue(comp["ready"], comp["blockers"])
            self.assertEqual(comp["completion_status"], "STANDARD_COMPLETE")

    def test_r2_20_backup_and_skills_ancestor_reparse_containment(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_20"
            kb = proj / ".domain-kb"
            (kb / "backups" / "20261224T000000-deadbeef").mkdir(parents=True)
            (kb / "backups" / "20261224T000000-deadbeef" / "journal.json").write_text(json.dumps({"phase": "staging"}), encoding="utf-8")
            (proj / ".agents" / "skills").mkdir(parents=True)

            orig_hra = C.has_reparse_ancestor
            def _targeted_reparse(path, *, stop_at=None):
                p_str = str(path).replace("\\", "/")
                if p_str.endswith("/.domain-kb/backups") or p_str.endswith("/.agents/skills"):
                    return True
                return orig_hra(path, stop_at=stop_at)

            with patch.object(C, "has_reparse_ancestor", side_effect=_targeted_reparse):
                with self.assertRaises(ValueError):
                    DKC.inspect_pending_tx(proj)
                with self.assertRaises(ValueError):
                    DKC.recover_interrupted(proj, allow_unexcluded=True)
                with self.assertRaises(ValueError):
                    VGS.validate_project_skills(proj)
                iw = IW.inspect_workspace(proj)
                self.assertIn(".agents/skills", iw["skipped_reparse_points"])

    def test_r2_22_fetch_chunk_sqlite_avoids_full_index_json_parse_when_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "r2_22"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (proj / "pri.md").write_text("Primary rule.\n", encoding="utf-8")
            hp = C.sha256_file(proj / "pri.md")
            s1 = _make_source("SRC-01", source_role="PRIMARY_USER_MATERIAL", source_origin="LOCAL_USER_PROVIDED", local_path="pri.md", content_hash=hp, topics=["timing"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1]}), encoding="utf-8")
            (kb / "topics" / "rule.md").write_text("# Rule\n[PRIMARY MATERIAL] Timing margin is 3ns (SRC-01).\n", encoding="utf-8")
            BKI.build_index(proj)
            idx_data = json.loads((kb / "index.json").read_text(encoding="utf-8"))
            cid = next(c["chunk_id"] for c in idx_data["chunks"] if c["rel_path"] == "topics/rule.md")

            orig_loads = json.loads
            idx_parse_calls = {"count": 0}
            def guarded_loads(s, *a, **kw):
                if isinstance(s, str) and '"chunks"' in s and '"index_generation_id"' in s:
                    idx_parse_calls["count"] += 1
                return orig_loads(s, *a, **kw)

            with patch.object(json, "loads", side_effect=guarded_loads):
                fetched = BKI.fetch_chunk(proj, cid, scope="local_only")
            self.assertEqual(fetched["status"], "FOUND")
            self.assertEqual(idx_parse_calls["count"], 0)

if __name__ == "__main__":
    unittest.main()
