"""Regression gates R2-G01..R2-G16 closing all 36 Codex Round 2 findings (<28 KB)."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"
CIT_SCRIPTS = ROOT / "skills" / "citation-verification" / "scripts"
TUTOR_SCRIPTS = ROOT / "skills" / "first-principles-tutor" / "scripts"
MATH_SCRIPTS = ROOT / "skills" / "math-engineering-verification" / "scripts"
EB_SCRIPTS = ROOT / "skills" / "embedded-bringup" / "scripts"
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
TOOLS_DIR = ROOT / "tools"
for _p in (DSB_SCRIPTS, CIT_SCRIPTS, TUTOR_SCRIPTS, MATH_SCRIPTS, EB_SCRIPTS, TBG_SCRIPTS, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import _bki_query_expand as BQE  # noqa: E402
import _evidence as EV  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import context_opt as opt  # noqa: E402
import detect_toolchains as DT  # noqa: E402
import hardware_evidence as HE  # noqa: E402
import learner_profile as LP  # noqa: E402
import run_engineering_fixtures as REF  # noqa: E402
import skill_router as SR  # noqa: E402
import token_accounting as TA  # noqa: E402
import verify_citations as VC  # noqa: E402
import verify_eval_locks as VEL  # noqa: E402
import verify_math as VM  # noqa: E402


def _supp(sid: str, work: str, *, safety: bool = False, conflict_with: list[str] | None = None) -> dict:
    return {
        "source_id": sid,
        "title": f"Spec {sid}",
        "author": "Vendor",
        "publisher": "Docs",
        "source_type": "OFFICIAL_DOCUMENTATION",
        "source_role": "SUPPLEMENTARY_OFFICIAL",
        "source_origin": "EXTERNAL_REMOTE",
        "authority_scope": "SAFETY_CONSTRAINT" if safety else "SUPPLEMENTARY_CONTEXT",
        "conflict_status": "SAFETY_OVERRIDE_REQUIRED" if safety else "NONE",
        "safety_critical": safety,
        "url": f"https://vendor.invalid/{sid}",
        "doi": "",
        "local_path": "",
        "publication_date": "2026-01-01",
        "accessed_date": "2026-12-28",
        "version": "1.0",
        "license": "MIT",
        "relevant_topics": ["sensor"],
        "access_status": "ONLINE_ACCESSIBLE",
        "verification_status": "ONLINE_VERIFIED",
        "extraction_status": "READ_FULL",
        "machine_extraction_status": "READ_FULL",
        "semantic_review_status": "REVIEWED",
        "reading_stage": "FULL_TEXT_READ",
        "evidence_location": "Sec 1",
        "sections_read": ["Sec 1"],
        "pages_read": [],
        "total_pages": None,
        "extraction_method": "html",
        "canonical_work_id": work,
        "limitations": f"Rule {sid}",
        "conflict_with": conflict_with or [],
        "primary_source_ids": [],
        "supplementary_source_ids": [],
    }


class TestCodexR2RemediationGates(unittest.TestCase):
    def test_r2_g01_indirect_live_safety_preserved_at_limit1_and_limit5(self) -> None:
        BQE.clear_in_memory_cache()
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "g01"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            s1, s2 = _supp("SUP-M1", "w-a"), _supp("SUP-M2", "w-b")
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2]}), encoding="utf-8")
            (kb / "topics" / "m1.md").write_text("# M1\n[SUPPLEMENTARY] Sensor input continuous rated operation (`SUP-M1`).\n", encoding="utf-8")
            (kb / "topics" / "m2.md").write_text("# M2\n[SUPPLEMENTARY] Sensor input continuous not rated operation (`SUP-M2`).\n", encoding="utf-8")
            BKI.build_index(proj)
            stop = _supp("SUP-STOP", "w-stop", safety=True, conflict_with=["SUP-M2"])
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [s1, s2, stop]}), encoding="utf-8")
            for fb in (False, True):
                for sc in ("local_first", "all", "supplementary_only"):
                    for lim in (1, 5):
                        for uc in (False, True):
                            BQE.clear_in_memory_cache()
                            res = BKI.search_index(proj, "sensor", scope=sc, limit=lim, force_fallback=fb, use_cache=uc, allow_unexcluded=True)
                            self.assertGreaterEqual(len(res["safety_warnings"]), 1, (fb, sc, lim, uc))
                            self.assertGreaterEqual(len(res["active_conflicts"]), 1, (fb, sc, lim, uc))
                            self.assertTrue(res["safety_override_required"])
                            self.assertFalse(res["operation_allowed"])

    def test_r2_g02_g03_g04_markdown_drift_cache_isolation_and_si_dedup(self) -> None:
        BQE.clear_in_memory_cache()
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "g02"
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            note = kb / "topics" / "sensor.md"
            note.write_text("# Sensor\nSensor rated for 5 V.\n", encoding="utf-8")
            BKI.build_index(proj)
            cid = BKI.search_index(proj, "sensor")["results"][0]["chunk_id"]
            # R2-P0-02: modify note without rebuilding -> must block stale search/fetch and refuse cache publish
            note.write_text("# Sensor\n[SAFETY WARNING] Sensor not rated for 5 V.\n", encoding="utf-8")
            for fb in (False, True):
                r_drift = BKI.search_index(proj, "sensor", force_fallback=fb, use_cache=True, allow_unexcluded=True)
                self.assertEqual(r_drift["answerability"], "INDEX_REBUILD_REQUIRED")
                self.assertFalse(r_drift["safety_state_verified"])
            with self.assertRaisesRegex(ValueError, "INDEX_REBUILD_REQUIRED"):
                BKI.fetch_chunk(proj, cid)
            BKI.build_index(proj)

            # R2-P1-02: ablation cache isolation on enable_query_expansion
            (kb / "topics" / "conv.md").write_text("# Converter\nAnalog digital converter docs.\n", encoding="utf-8")
            BKI.build_index(proj)
            r_on = BKI.search_index(proj, "ADC", enable_query_expansion=True, use_cache=True, allow_unexcluded=True)
            r_off = BKI.search_index(proj, "ADC", enable_query_expansion=False, use_cache=True, allow_unexcluded=True)
            self.assertEqual(r_on["answerability"], "ANSWERABLE")
            self.assertEqual(r_off["answerability"], "INSUFFICIENT_KNOWLEDGE")

            # R2-P1-01: forged partial cache entry rejected via candidate_set_sha256 & query check
            cp = kb / "cache" / "retrieval" / "retrieval_cache.json"
            c_obj = json.loads(cp.read_text(encoding="utf-8"))
            for ent in c_obj["entries"].values():
                ent["candidate_refs"] = []
            cp.write_text(json.dumps(c_obj), encoding="utf-8")
            r_tamp = BKI.search_index(proj, "ADC", enable_query_expansion=True, use_cache=True, cache_path=cp, allow_unexcluded=True)
            self.assertFalse(r_tamp.get("cache_hit", False))

        # R2-P1-03: near-dup preserves SI case, +/- polarity sign, pin/reg numbers
        self.assertFalse(BQE.can_merge_supplementary_near_dup("Pullup 1 mOhm resistor rail", "Pullup 1 MOhm resistor rail", {}, {}))
        self.assertFalse(BQE.can_merge_supplementary_near_dup("Clock 1 mHz signal", "Clock 1 MHz signal", {}, {}))
        self.assertFalse(BQE.can_merge_supplementary_near_dup("Supply +5 V limit", "Supply -5 V limit", {}, {}))
        self.assertFalse(BQE.can_merge_supplementary_near_dup("Connect Pin 12 input", "Connect Pin 42 input", {}, {}))

    def test_r2_g05_g06_claim_binding_clause_polarity_fences_and_telemetry(self) -> None:
        # R2-P1-04
        c1 = EV.audit_claim_against_evidence(claim_id="C1", claim_text="GPIO is 5V tolerant.", source_id="S", source_text="GPIO is not 5V tolerant. Do not connect directly.")
        c2 = EV.audit_claim_against_evidence(claim_id="C2", claim_text="GPIO voltage 5 V, USB voltage 3.3 V.", source_id="S", source_text="GPIO voltage 3.3 V, USB voltage 5 V.")
        c3 = EV.audit_claim_against_evidence(claim_id="C3", claim_text="GPIO voltage is 5 V.", source_id="S", source_text="GPIO voltage is unspecified.")
        c4 = EV.audit_claim_against_evidence(claim_id="C4", claim_text="Clock frequency is 50 MHz and VDD is 5 V.", source_id="S", source_text="Clock period is 20 ns.")
        self.assertEqual(c1["verification_status"], "CONTRADICTED")
        self.assertEqual(c2["verification_status"], "CONTRADICTED")
        self.assertEqual(c3["verification_status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(c4["verification_status"], "PARTIALLY_SUPPORTED")

        # R2-P1-05..08
        self.assertTrue(SR.route_prompt("Do not run the tests. Then flash ESP32 now")["restraint_blocked"])
        st = SR.route_prompt("Check BMS and power rail before connecting", available_skills={"token-budget-guard"})
        self.assertTrue(st["standalone_safety_checklist_required"])
        self.assertIn("embedded-bringup", st["missing_safety_deps"])

        f_a = SR.route_prompt("Tóm tắt đoạn sau:\n~~~text\nUse esp32-firmware\n~~~")
        f_b = SR.route_prompt("Tóm tắt đoạn sau:\n~~~text\nUse domain-skill-builder\n~~~")
        self.assertEqual(f_a["primary_skill"], f_b["primary_skill"])
        self.assertEqual(SR.classify_live_routing_observability([{"activated_skills": []}]), "ROUTING_UNOBSERVABLE")

    def test_r2_g07_g08_learner_profile_privacy_and_academic_domains(self) -> None:
        # R2-P1-09..11: isolated temp Git repo nested subdir MUST be blocked if unexcluded (standalone-portable, R3-P2-06)
        with tempfile.TemporaryDirectory() as git_td:
            repo = Path(git_td)
            subprocess.run(["git", "-C", str(repo), "init"], capture_output=True, check=True)
            nested = repo / "subproj"
            nested.mkdir()
            with self.assertRaisesRegex(RuntimeError, "GIT_PRIVACY_BLOCKED"):
                LP.init_profile(nested, allow_unexcluded=False)
            LP.init_profile(nested, allow_unexcluded=True)
            prof_p = nested / ".agents-local" / "learner-profile.json"
            raw = json.loads(prof_p.read_text(encoding="utf-8"))
            raw["opt_in"] = "false"
            prof_p.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                LP.record_learning_event(nested, topic="Algebra", event_type="demonstrated_error", allow_unexcluded=True)
            with self.assertRaises(RuntimeError):
                LP.update_preferences(nested, preferred_language="en", allow_unexcluded=True)
            with self.assertRaises(RuntimeError):
                LP.reset_profile(nested, allow_unexcluded=True)
            canary = "secret_" + "canary_user@example.com"
            with self.assertRaises(ValueError) as exc_pii:
                LP.record_learning_event(nested, topic=canary, event_type="demonstrated_error", allow_unexcluded=True)
            self.assertNotIn(canary, str(exc_pii.exception))
            for bad_path in ("C:" + "\\Users\\Demo\\notes", "/" + "Users/demo/notes", "token=dummy_secret"):
                with self.assertRaises(ValueError):
                    LP._assert_no_pii_or_secrets(bad_path)
            rc = LP.main(["init-opt-in", "--project-root", str(nested), "--force", "--allow-unexcluded"])
            self.assertEqual(rc, 0)
            rc_pref = LP.main(["preferences", "--project-root", str(nested), "--preferred-language", "vi", "--allow-unexcluded"])
            self.assertEqual(rc_pref, 0)
            # Clean subdir return keeps existing post-block flow identical
            LP.reset_profile(nested, allow_unexcluded=True)
            rc_p = LP.main(["preferences", "--project-root", str(nested), "--preferred-language", "en", "--allow-unexcluded"])
            self.assertEqual(rc_p, 0)

        # R2-P1-12..14: math conditioning, undefined Bayes, negative passive, ADC bounds, OVER8
        lin_small = VM.verify_linear_system_2x2([[1e-7, 0.0], [0.0, 1e-7]], [1e-7, 2e-7])
        self.assertFalse(lin_small["singular"])
        self.assertAlmostEqual(lin_small["solution"][1], 2.0)
        self.assertEqual(VM.verify_bayes_diagnostic(1.0, 1.0, 0.0)["verification_status"], "UNDEFINED")
        self.assertEqual(VM.verify_nyquist_aliasing([-3800.0], 5000.0)["verification_status"], "FAILED")
        self.assertEqual(VM.verify_rc_cutoff(-1000.0, 1e-9)["verification_status"], "FAILED")
        self.assertEqual(VM.verify_adc_voltage(12, 3.3, 4096)["verification_status"], "FAILED")
        self.assertEqual(VM.verify_twos_complement_add(4, 10, -1)["verification_status"], "FAILED")
        dft_big = VM.verify_dft_and_parseval([1e8, 1e8, 0.0, 1e8, 0.0, 0.0])
        self.assertTrue(dft_big["parseval_ok"])
        over8 = VM.verify_stm32_usartdiv(42e6, 115200.0, 8)
        self.assertEqual((over8["mantissa"], over8["fraction"]), (45, 5))
        self.assertLess(abs(over8["actual_baud"] - 115068.493), 0.5)

    def test_r2_g09_to_g12_toolchains_hardware_safety_and_rtl_negative_controls(self) -> None:
        # R2-P1-17: passive discovery executes 0 subprocesses
        with patch("detect_toolchains.subprocess.run") as mock_run:
            tc_passive = DT.detect_toolchains(probe_versions=False)
        mock_run.assert_not_called()
        self.assertEqual(tc_passive["discovery_mode"], "PASSIVE_NO_EXEC")

        # R2-P1-15..16
        self.assertFalse(HE.check_physical_safety_gate("pio run -t upload")["allowed"])
        self.assertFalse(HE.check_physical_safety_gate("STM32_Programmer_CLI -c port=SWD -e all")["allowed"])
        self.assertFalse(HE.check_physical_safety_gate("idf.py -B very_long_firmware_build_directory_name_for_camera flash")["allowed"])
        with self.assertRaises(ValueError):
            HE.check_physical_safety_gate("idf.py flash", physical_approved="false")  # type: ignore[arg-type]
        self.assertFalse(HE.validate_esp32_s3_pin_grounding(board_name="N16R8", pin_assignments={"x": "GPIO_NUM_39"}, schematic_present=False)["valid"])
        self.assertFalse(HE.validate_esp32_s3_pin_grounding(board_name="N16R8", pin_assignments={"x": 39}, schematic_present=False)["valid"])
        hw_clamped = HE.assess_evidence_claim(observed_tier="HARDWARE_VERIFIED", claimed_tier="HARDWARE_VERIFIED", physical_board_tested=False)
        self.assertFalse(hw_clamped["allowed"])
        self.assertNotEqual(hw_clamped["effective_max_tier"], "HARDWARE_VERIFIED")
        self.assertEqual(hw_clamped["hardware_status"], "HARDWARE_NOT_TESTED")

        # R2-P1-18..20: stderr TEST_FAIL rejected, max_retries bounded <=2, relaxed assertions fail, UART stuck line fails!
        ok_bad, _ = REF._evaluate_marker_output("counter", 0, "TEST_PASS:counter:25\n", "TEST_FAIL:err", False)
        self.assertFalse(ok_bad)
        with self.assertRaises(ValueError):
            REF.run_bounded_build_test_fix_loop(lambda a: (True, "", "ok"), max_retries=4)
        weak = REF.run_bounded_build_test_fix_loop(lambda a: (True, "", "removed assertions"), max_retries=1)
        self.assertEqual(weak["final_status"], "FAILED_ASSERTION_INTEGRITY")
        self.assertTrue(weak["assertions_weakened"])

        tc = DT.detect_toolchains(probe_versions=True)
        if tc["rtl_sim_ready"]:
            with tempfile.TemporaryDirectory() as td:
                rtl_d = Path(td) / "rtl"
                rtl_d.mkdir()
                for f in (ROOT / "tests" / "fixtures" / "v52_engineering" / "rtl").glob("*.v"):
                    rtl_d.joinpath(f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
                # Force physical tx_line stuck high while keeping tx_shift intact -> MUST FAIL independent UART rx!
                u_p = rtl_d / "uart_tx_rx.v"
                u_p.write_text(u_p.read_text(encoding="utf-8").replace("tx_line <= tx_shift[tx_bit_idx];", "tx_line <= 1'b1;"), encoding="utf-8")
                neg_rtl = REF.run_rtl_fixtures(fixtures_dir=Path(td), tc=tc)
                uart_row = next(r for r in neg_rtl["results"] if r["fixture"] == "uart_tx_rx")
                self.assertFalse(uart_row["passed"], f"Stuck tx_line mutation unexpectedly passed: {uart_row}")

    def test_r2_g13_to_g16_context_safety_token_accounting_bibtex_and_locks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / "notes.md"
            src.write_text("# token=FAKE_SECRET_123\nLINE1\nLINE2\nWARNING: late critical\n", encoding="utf-8")
            foreign = d / "settings.json"
            foreign.write_text('{"user": true}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "CACHE_SOURCE_ALIAS_REFUSED"):
                opt.read_headings_selective(src, cache_path=src)
            with self.assertRaisesRegex(ValueError, "CACHE_FOREIGN_FILE_REFUSED"):
                opt.read_headings_selective(src, cache_path=foreign)

            r_tr = opt.read_headings_selective(src, max_lines=2)
            self.assertNotIn("FAKE_SECRET_123", json.dumps(r_tr))
            self.assertEqual(r_tr["sections"][0]["end_line"], 4)
            self.assertTrue(r_tr["sections"][0]["truncated"])
            self.assertIn("WARNING: late critical", r_tr["sections"][0]["content"])

            clean_log = d / "clean_late.log"
            clean_log.write_text(
                "\n".join(f"step={i}" for i in range(70))
                + "\nE (123) wifi: brownout\nFATAL: late failure\nexit code: 2\n",
                encoding="utf-8",
            )
            ff_clean = opt.extract_failure_first_summary(clean_log, max_lines=10)
            self.assertIn("FATAL: late failure", ff_clean["content"])
            self.assertIn("exit code: 2", ff_clean["content"])
            self.assertIn("E (123) wifi: brownout", ff_clean["content"])

            log_p = d / "mixed.log"
            log_p.write_text(
                'password="start\nERROR: LEAK_CANARY_XYZ\nend"\n'
                + "\n".join(f"step={i}" for i in range(70))
                + "\nE (123) wifi: brownout\nFATAL: late failure\nexit code: 2\n",
                encoding="utf-8",
            )
            ff = opt.extract_failure_first_summary(log_p, max_lines=10)
            self.assertNotIn("LEAK_CANARY_XYZ", ff["content"])
            self.assertIn("FATAL:", ff["content"])
            self.assertIn("exit code: 2", ff["content"])
            self.assertIn("E (123)", ff["content"])

        # R2-P1-26..27
        mixed = TA.aggregate_token_efficiency([
            {"task_id": "t1", "success": True, "provider_input_tokens": 500, "provider_output_tokens": 100},
            {"task_id": "t2", "success": False, "user_prompt_chars": 400},
        ])
        self.assertEqual(mixed["metric_basis"], "MIXED_PARTIAL_TELEMETRY")
        self.assertEqual(mixed["measured_metrics"]["mean_tokens"], 600.0)
        self.assertEqual(mixed["estimated_metrics"]["mean_tokens"], 100.0)
        for bad_rec in (
            {"task_id": "b1", "success": "false", "user_prompt_chars": 100},
            {"task_id": "b2", "success": True, "provider_input_tokens": -5, "provider_output_tokens": 10},
            {"task_id": "b3", "success": True, "provider_input_tokens": 10, "provider_output_tokens": 2, "provider_cached_tokens": 20},
            {"task_id": "b4", "success": True, "user_prompt_chars": 40, "tool_io_chars": 400, "tool_io_includes_retries": True, "retry_extra_chars": 400},
        ):
            with self.assertRaises(ValueError):
                TA.summarize_task_tokens(bad_rec)

        # R2-P2-01 & R2-P2-06
        _, errs_comma = VC.parse_bibtex_strict("@article{k, author={Doe}, year={2024} doi={10.1145/1234.5678}}")
        _, errs_junk = VC.parse_bibtex_strict("@article{k, year={2024}, junk, doi={10.1145/1234.5678}}")
        self.assertTrue(errs_comma and errs_junk)
        sch = VEL.check_eval_schemas(ROOT, require_v52=True)
        self.assertTrue(sch["passed"], sch["errors"])
        self.assertEqual(sch["checked_datasets"], 14)


if __name__ == "__main__":
    unittest.main()
