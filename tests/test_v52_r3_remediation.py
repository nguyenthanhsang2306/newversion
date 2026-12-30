"""Regression tests for Codex CLI Round 3 findings (R3-P0-01..R3-P2-07, <28 KB)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for rel in (
    "tools",
    "skills/domain-skill-builder/scripts",
    "skills/embedded-bringup/scripts",
    "skills/first-principles-tutor/scripts",
    "skills/math-engineering-verification/scripts",
    "skills/token-budget-guard/scripts",
):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import _bki_live_state as BLS  # noqa: E402
import _bki_query_expand as BQE  # noqa: E402
import _bki_storage as BKS  # noqa: E402
import _evidence_claim_audit as ECA  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import context_opt as OPT  # noqa: E402
import detect_toolchains as DT  # noqa: E402
import hardware_evidence as HE  # noqa: E402
import learner_profile as LP  # noqa: E402
import run_engineering_fixtures as REF  # noqa: E402
import skill_router as SR  # noqa: E402
import token_accounting as TA  # noqa: E402
import verify_math as VM  # noqa: E402


def _make_adc_expansion_kb(proj: Path) -> None:
    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    m1 = {"source_id": "SUP-M1", "title": "M1", "author": "A", "publisher": "P", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "conflict_status": "NONE", "url": "https://ex.invalid/m1", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1", "license": "MIT", "relevant_topics": ["adc"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "s1", "sections_read": ["s1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w-m1", "limitations": "m1", "conflict_with": [], "primary_source_ids": [], "supplementary_source_ids": []}
    m2 = {**m1, "source_id": "SUP-M2", "title": "M2", "url": "https://ex.invalid/m2", "canonical_work_id": "w-m2", "limitations": "m2"}
    (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [m1, m2]}), encoding="utf-8")
    (kb / "topics" / "notes.md").write_text(
        "# M1 Note\n[SUPPLEMENTARY] ADC input rated operation (`SUP-M1`).\n\n"
        "# M2 Note\n[SUPPLEMENTARY] Analog digital converter input not rated operation (`SUP-M2`).\n",
        encoding="utf-8",
    )


class TestCodexR3Remediation(unittest.TestCase):
    def test_r3_p0_01_and_p1_01_expansion_limit1_and_subset_cache_safety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            _make_adc_expansion_kb(proj)
            BKI.build_index(proj, allow_unexcluded=True)
            reg_p = proj / ".domain-kb" / "source-registry.json"
            reg_obj = json.loads(reg_p.read_text(encoding="utf-8"))
            stop = {**reg_obj["sources"][0], "source_id": "SUP-STOP", "title": "Stop", "authority_scope": "SAFETY_CONSTRAINT", "conflict_status": "SAFETY_OVERRIDE_REQUIRED", "safety_critical": True, "canonical_work_id": "w-stop", "limitations": "SAFETY_OVERRIDE_REQUIRED: Analog ADC input damage risk", "conflict_with": ["SUP-M2"], "url": "https://ex.invalid/stop"}
            reg_obj["sources"].append(stop)
            reg_p.write_text(json.dumps(reg_obj), encoding="utf-8")

            # R3-P0-01: 2 backends x 3 scopes x 3 cache modes at limit=1 (18 matrix cases) MUST keep warning & block!
            for fb in (False, True):
                for sc in ("local_first", "all", "supplementary_only"):
                    BQE.clear_in_memory_cache()
                    r_off = BKI.search_index(proj, "ADC", scope=sc, limit=1, force_fallback=fb, use_cache=False, allow_unexcluded=True)
                    r_cold = BKI.search_index(proj, "ADC", scope=sc, limit=1, force_fallback=fb, use_cache=True, allow_unexcluded=True)
                    r_warm = BKI.search_index(proj, "ADC", scope=sc, limit=1, force_fallback=fb, use_cache=True, allow_unexcluded=True)
                    for r in (r_off, r_cold, r_warm):
                        self.assertGreaterEqual(len(r["safety_warnings"]), 1, (fb, sc, r))
                        self.assertGreaterEqual(len(r["active_conflicts"]), 1, (fb, sc, r))
                        self.assertFalse(r["operation_allowed"], (fb, sc, r))

            # R3-P1-01: cache entry storing ONLY [M1] (omitting safety-linked M2) must still recover warning on hit!
            res5 = BKI.search_index(proj, "ADC", scope="all", limit=5, force_fallback=False, use_cache=False, allow_unexcluded=True)
            m1_only = [c for c in res5["results"] if "SUP-M1" in c.get("source_ids", ()) and not c.get("is_metadata_only")]
            self.assertEqual(len(m1_only), 1)
            cp_p = proj / ".domain-kb" / "cache" / "retrieval" / "subset.json"
            reg_res, _, reg_sha = BLS._load_live_registry_snapshot(proj / ".domain-kb")
            gen = res5["index_generation_id"]
            fp = BQE.compute_kb_live_fingerprint(proj, proj / ".domain-kb", gen, reg_res=reg_res, reg_sha=reg_sha)
            for fb in (False, True):
                BQE.clear_in_memory_cache()
                ckey = BQE.make_cache_key(
                    kb_dir=proj / ".domain-kb", query="ADC", scope="all", limit=5,
                    intent="CONCEPT_QUERY", backend=("json-fallback" if fb else "sqlite-fts5"),
                    fingerprint=fp, enable_query_expansion=True, special_tokens=[],
                )
                BQE.store_retrieval_cache(ckey, fp, m1_only, project_root=proj, kb_dir=proj / ".domain-kb", cache_path=cp_p, use_disk=True, allow_unexcluded=True, kb_drift_free=True)
                hit_res = BKI.search_index(proj, "ADC", scope="all", limit=5, force_fallback=fb, use_cache=True, cache_path=cp_p, allow_unexcluded=True)
                self.assertGreaterEqual(len(hit_res["safety_warnings"]), 1)
                self.assertFalse(hit_res["operation_allowed"])

    def test_r3_p0_02_03_and_p1_02_legacy_missing_snapshot_concurrent_build_zero_hit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            s = {"source_id": "SRC-1", "title": "Spec", "author": "U", "publisher": "C", "source_type": "UNIVERSITY_MATERIAL", "source_role": "PRIMARY_USER_MATERIAL", "source_origin": "LOCAL_USER_PROVIDED", "authority_scope": "HARDWARE_CONFIGURATION", "conflict_status": "NONE", "url": "", "doi": "", "local_path": "spec.md", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "LOCAL_AVAILABLE", "verification_status": "LOCAL_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "s1", "sections_read": ["s1"], "pages_read": [], "total_pages": None, "extraction_method": "utf8", "content_hash": "", "limitations": "ok", "conflict_with": [], "primary_source_ids": [], "supplementary_source_ids": []}
            (proj / "spec.md").write_text("# S\nSensor rated for 5 V.\n", encoding="utf-8")
            (kb / "topics" / "s.md").write_text("# S\nSensor rated for 5 V (`SRC-1`).\n", encoding="utf-8")
            s["content_hash"] = BKI.C.sha256_file(proj / "spec.md")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s]}), encoding="utf-8")
            BKI.build_index(proj, allow_unexcluded=True)

            # R3-P1-02: Zero-hit search MUST NEVER emit operation_allowed=True
            z_fts = BKI.search_index(proj, "zxq_nonexistent_token_99", force_fallback=False, allow_unexcluded=True)
            z_jsn = BKI.search_index(proj, "zxq_nonexistent_token_99", force_fallback=True, allow_unexcluded=True)
            for zr in (z_fts, z_jsn):
                self.assertEqual(zr["answerability"], "INSUFFICIENT_KNOWLEDGE")
                self.assertEqual(zr["count"], 0)
                self.assertFalse(zr["operation_allowed"])

            # R3-P0-02: Remove indexed_kb_artifacts (simulating upgraded V5.1.1 KB index) -> search & fetch MUST fail closed!
            idx_p = kb / "index.json"
            idx_d = json.loads(idx_p.read_text(encoding="utf-8"))
            cid = idx_d["chunks"][0]["chunk_id"]
            del idx_d["indexed_kb_artifacts"]
            idx_p.write_text(json.dumps(idx_d), encoding="utf-8")
            import contextlib, sqlite3
            with contextlib.closing(sqlite3.connect(str(kb / "kb.sqlite"))) as conn:
                conn.execute("DELETE FROM kb_meta WHERE key='indexed_kb_artifacts'")
                conn.commit()
            for fb in (False, True):
                r_s = BKI.search_index(proj, "Sensor", force_fallback=fb, allow_unexcluded=True)
                self.assertEqual(r_s["answerability"], "INDEX_REBUILD_REQUIRED")
                self.assertFalse(r_s["safety_state_verified"])
            with self.assertRaisesRegex(ValueError, "INDEX_REBUILD_REQUIRED"):
                BKI.fetch_chunk(proj, cid)
            with self.assertRaisesRegex(ValueError, "INDEX_REBUILD_REQUIRED"):
                BKI.fetch_chunk(proj, "missing_chunk_id")

            # R3-P0-03: Concurrent write between chunk read and snapshot verify aborts build cleanly!
            orig_collect = BKS._bc._collect_kb_chunks_with_snapshot
            rev = [0]
            def _mutating_collect(kdir, pr):
                ch, rr, snap = orig_collect(kdir, pr)
                rev[0] += 1
                (kdir / "topics" / "s.md").write_text(f"# S\n[SAFETY WARNING rev={rev[0]}] Sensor NOT rated for 5 V (`SRC-1`).\n", encoding="utf-8")
                return ch, rr, snap
            with patch.object(BKS._bc, "_collect_kb_chunks_with_snapshot", side_effect=_mutating_collect):
                with self.assertRaisesRegex(RuntimeError, "INDEX_BUILD_CONCURRENT_DRIFT"):
                    BKI.build_index(proj, allow_unexcluded=True)

    def test_r3_p1_03_to_07_claim_binding_hw_gates_routed_negation_and_privacy(self) -> None:
        # R3-P1-03: swapped designators/entities/min-max MUST return CONTRADICTED
        swaps = [
            ("GPIO1 max 3.3 V and GPIO2 max 5 V.", "GPIO1 max 5 V and GPIO2 max 3.3 V."),
            ("GPIO input 3.3 V, USB input 5 V.", "GPIO input 5 V, USB input 3.3 V."),
            ("Minimum 3 V, maximum 5 V.", "Minimum 5 V, maximum 3 V."),
            ("R1 10 Ohm, R2 100 Ohm.", "R1 100 Ohm, R2 10 Ohm."),
        ]
        for idx, (src_t, clm_t) in enumerate(swaps, 1):
            aud = ECA.audit_claim_against_evidence(
                claim_id=f"SWP-{idx}", claim_text=clm_t, source_id="SRC-1", locator="Sec 1",
                source_text=src_t, metadata={"safety_critical": True},
            )
            self.assertEqual(aud["verification_status"], "CONTRADICTED", (src_t, clm_t, aud))

        # R3-P1-04 & P1-06: wrapper/target physical mutation blocking + strict artifact schema checks
        blocked_cmds = [
            "python -m platformio run -t upload",
            "arduino-cli compile --upload sketch",
            "cmake --build build --target flash",
            "ninja flash",
            "idf.py build bootloader-flash",
        ]
        for cmd in blocked_cmds:
            g = HE.check_physical_safety_gate(cmd, physical_approved=False)
            self.assertFalse(g["allowed"], (cmd, g))
            self.assertEqual(g["status"], "HARDWARE_MUTATION_BLOCKED", (cmd, g))
        self.assertEqual(HE.check_physical_safety_gate("cmake --build build --target app")["status"], "SAFE_OFFLINE_ONLY")
        for bad_art in ({"build_passed": 0}, {"sim_passed": "false"}, {"wns_ns": "nan"}, {"unconstrained_clocks": 1}):
            cl = HE.assess_evidence_claim(observed_tier="HARDWARE_VERIFIED", claimed_tier="HARDWARE_VERIFIED", physical_board_tested=True, artifacts=bad_art)
            self.assertFalse(cl["allowed"], (bad_art, cl))
            self.assertEqual(cl["hardware_status"], "HARDWARE_NOT_TESTED")

        # R3-P1-05: trailing 'without running tests' & comma-separated 'Do not run tests, flash ESP32 now'
        self.assertTrue(SR.route_prompt("Flash the ESP32 now without running tests")["restraint_blocked"])
        self.assertTrue(SR.route_prompt("Do not run tests, flash ESP32 now")["restraint_blocked"])
        self.assertFalse(SR.route_prompt("Explain idf.py flash without running it")["restraint_blocked"])

        # R3-P1-07: nested repo with git missing/error fails closed + raw/escaped/forward-slash UNC rejected
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            subprocess.run(["git", "-C", str(repo), "init"], capture_output=True, check=True)
            nested = repo / "subproj"
            nested.mkdir()
            with patch.object(LP.subprocess, "run", side_effect=FileNotFoundError("no git")):
                with self.assertRaisesRegex(RuntimeError, "GIT_PRIVACY_BLOCKED"):
                    LP.init_profile(nested, allow_unexcluded=True)
            for unc in (r"\\fileserver\class\student-notes", "//fileserver/class/student-notes"):
                with self.assertRaisesRegex(ValueError, "PROFILE_CONTENT_BLOCKED"):
                    LP._assert_no_pii_or_secrets(unc)

    def test_r3_p2_02_to_07_math_cache_tokens_fixtures_and_path_sanitize(self) -> None:
        # R3-P2-02: true full 2-row inf-norm cond_est + positive int Bayes population check
        lin = VM.verify_linear_system_2x2([[1.0, 0.0], [0.0, 1e-10]], [1.0, 1e-10])
        self.assertAlmostEqual(lin["cond_est"], 1e10, delta=1e3)
        for bad_pop in (0, -1, True, 10.5):
            b = VM.verify_bayes_diagnostic(0.5, 0.5, 0.5, population=bad_pop)
            self.assertEqual(b["verification_status"], "FAILED")

        # R3-P2-03: stripped heading cache summary fields rejected cleanly
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            doc = d / "warn.md"
            cfile = d / "cache.json"
            doc.write_text("# Safety\nWARNING: W1\nWARNING: W2\nLine 3\n", encoding="utf-8")
            cold = OPT.read_headings_selective(doc, query="Safety", max_lines=1, cache_path=cfile)
            self.assertEqual(cold["evidence_status"], "INSUFFICIENT_EVIDENCE")
            self.assertGreater(cold["omitted_critical_count"], 0)
            obj = json.loads(cfile.read_text(encoding="utf-8"))
            for k in obj["entries"]:
                obj["entries"][k].pop("truncated", None)
                obj["entries"][k].pop("omitted_critical_count", None)
                obj["entries"][k].pop("evidence_status", None)
            cfile.write_text(json.dumps(obj), encoding="utf-8")
            warm = OPT.read_headings_selective(doc, query="Safety", max_lines=1, cache_path=cfile)
            self.assertFalse(warm["cache_hit"])
            self.assertEqual(warm["evidence_status"], "INSUFFICIENT_EVIDENCE")

        # R3-P2-04: omitted cached tokens stay None; partial negative or int bool rejected
        st = TA.summarize_task_tokens({"task_id": "t-partial", "success": True, "provider_input_tokens": 120, "provider_output_tokens": 8})
        self.assertIsNone(st["provider_cached_tokens"])
        self.assertIsNone(st["provider_uncached_input_tokens"])
        with self.assertRaises(ValueError):
            TA.summarize_task_tokens({"task_id": "t-neg-c", "success": True, "provider_cached_tokens": -2})
        with self.assertRaises(ValueError):
            TA.summarize_task_tokens({"task_id": "t-bool", "success": True, "tool_io_includes_retries": 1})

        # R3-P2-05: plain ERROR: rejection + missing protected path + non-bool callback failure
        ok_m, _ = REF._evaluate_marker_output("counter", 0, "TEST_PASS:counter:25\nERROR: tb_counter.v:10: reset mismatch\n", "", False)
        self.assertFalse(ok_m)
        r_miss = REF.run_bounded_build_test_fix_loop(lambda _: (True, "", ""), protected_paths=[ROOT / "nonexistent_test_file_xyz.py"])
        self.assertEqual(r_miss["final_status"], "FAILED_ASSERTION_INTEGRITY")
        r_str = REF.run_bounded_build_test_fix_loop(lambda _: ("false", "err", "patch"))
        self.assertEqual(r_str["final_status"], "INVALID_CALLBACK_RESULT")

        # R3-P2-07: SANITIZE_PATHS=1 removes all absolute executable_path entries
        old_san = os.environ.get("SANITIZE_PATHS")
        try:
            os.environ["SANITIZE_PATHS"] = "1"
            pub = DT.sanitize_toolchain_report(DT.detect_toolchains(probe_versions=False))
            for entry in pub["tools"].values():
                self.assertIsNone(entry.get("executable_path"), entry)
                if entry.get("path"):
                    self.assertNotIn(":\\", entry["path"])
                    self.assertNotIn("/", entry["path"])
        finally:
            if old_san is None:
                os.environ.pop("SANITIZE_PATHS", None)
            else:
                os.environ["SANITIZE_PATHS"] = old_san


if __name__ == "__main__":
    unittest.main()
