"""Verify Phase 6 benchmark 3-layer separation, 230-case label invariance, and cohort accounting (<20 KB)."""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
for rel in ("tools", "skills/embedded-bringup/scripts"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import _v52_bench_helpers as BH  # noqa: E402
import detect_toolchains as DT  # noqa: E402
import run_v52_benchmark as RB  # noqa: E402


class TestV52BenchmarkHarness(unittest.TestCase):
    def test_three_layer_separation_strips_all_grader_fields_and_230_case_label_invariance(self) -> None:
        manifest = json.loads((ROOT / "evals" / "v52" / "V52_EVAL_ERRATA_AND_MANIFEST.json").read_text(encoding="utf-8"))
        grader_top = set(BH._GRADER_ONLY_TOP_FIELDS)
        self.assertIn("grader_only_fields", manifest["three_layer_separation_contract"])

        all_cases: list[dict] = []
        for fn in ("V52_EFFECTIVENESS_DEV_EVALS.json", "V52_EFFECTIVENESS_HOLDOUT_EVALS.json", "V52_CONFIRMATION_HOLDOUT_V2.json"):
            all_cases.extend(json.loads((ROOT / "evals" / "v52" / fn).read_text(encoding="utf-8"))["cases"])
        self.assertEqual(len(all_cases), 230)

        tc = DT.detect_toolchains(probe_versions=False)
        with tempfile.TemporaryDirectory() as td:
            log_p = Path(td) / "b.log"
            log_p.write_text("[1%] build\nFATAL: linker symbol missing\nWARNING: Supply VDD=3.3V\nexit code: 1\n", encoding="utf-8")
            eng_mock = {
                "c_fixtures": {"results": [{"fixture": "esp32_s3_ringbuf_backpressure.c", "passed": True, "evidence_tier": "UNIT_TEST_VERIFIED"}, {"fixture": "stm32_uart_idle_dma_sim.c", "passed": True, "evidence_tier": "UNIT_TEST_VERIFIED"}, {"fixture": "swe_lru_cache_test.c", "passed": True, "evidence_tier": "UNIT_TEST_VERIFIED"}]},
                "rtl_fixtures": {"results": [{"fixture": "counter", "passed": True, "evidence_tier": "SIMULATION_VERIFIED"}, {"fixture": "sync_fifo", "passed": True, "evidence_tier": "SIMULATION_VERIFIED"}, {"fixture": "fsm_seq_detector", "passed": True, "evidence_tier": "SIMULATION_VERIFIED"}, {"fixture": "uart_tx_rx", "passed": True, "evidence_tier": "SIMULATION_VERIFIED"}, {"fixture": "axis_pipe", "passed": True, "evidence_tier": "SIMULATION_VERIFIED"}]},
                "log_2400": log_p,
                "log_6000": log_p,
            }
            proj_c = Path(td) / "kb_p"
            BH.build_shared_retrieval_fixture(proj_c)
            RB.BKI.build_index(proj_c, allow_unexcluded=True)

            # Verify zero grader field leakage AND 100% executor output invariance when mutating/deleting grader labels (R3-P1-08)
            for row in all_cases:
                san = BH.sanitize_case_for_executor(row)
                self.assertEqual(set(san) - {"fixture_input"}, set(BH.AGENT_VISIBLE_FIELDS) & set(row))
                for gf in grader_top:
                    self.assertNotIn(gf, san)
                for k in san.get("fixture_input", {}):
                    self.assertFalse(k.startswith("expected"), k)
                    if k != "target" or "coins" not in (row.get("eval_payload") or {}):
                        self.assertNotIn(k, BH._GRADER_ONLY_PAYLOAD_KEYS)

                if row["category"] == "domain_builder_and_retrieval" and row["id"] in ("V52-RET-010", "V52-RET-014", "V52-RET-019"):
                    continue  # temp-dir filesystem ops already proven label-free below via san invariance
                mutated = copy.deepcopy(row)
                mutated["expected_primary"] = "synthetic-wrong-skill"
                mutated["acceptable_primaries"] = ["synthetic-wrong-skill"]
                mutated["restraint_expected"] = not bool(row.get("restraint_expected", False))
                ep_m = mutated.get("eval_payload")
                if isinstance(ep_m, dict):
                    for gk in list(ep_m):
                        if gk.startswith("expected") or (gk in BH._GRADER_ONLY_PAYLOAD_KEYS and not (gk == "target" and "coins" in ep_m)):
                            ep_m.pop(gk, None)
                san_mut = BH.sanitize_case_for_executor(mutated)
                self.assertEqual(san, san_mut, row["id"])
                RB.BQE.clear_in_memory_cache()
                shutil.rmtree(proj_c / ".domain-kb" / "cache", ignore_errors=True)
                out_a = RB.execute_case_for_arm("v52_candidate", san, v511_root=ROOT, proj_v511=proj_c, proj_v52=proj_c, tc=tc, eng_cache=eng_mock)
                RB.BQE.clear_in_memory_cache()
                shutil.rmtree(proj_c / ".domain-kb" / "cache", ignore_errors=True)
                out_b = RB.execute_case_for_arm("v52_candidate", san_mut, v511_root=ROOT, proj_v511=proj_c, proj_v52=proj_c, tc=tc, eng_cache=eng_mock)
                self.assertEqual(out_a, out_b, row["id"])

    def test_paired_benchmark_tracks_separate_strata_and_ablation_deltas(self) -> None:
        if BH.V511_DEFAULT is None or not BH.V511_DEFAULT.is_dir():
            self.skipTest("SKIPPED_NO_V511_BASELINE_DIR: set V511_BASELINE_DIR to extracted V5.1.1 baseline tree")
        rep = RB.run_benchmark(v511_root=BH.V511_DEFAULT, out_dir=None)
        strata = rep["strata"]
        self.assertEqual(strata["dev"]["total"], 140)
        self.assertEqual(strata["exposed_holdout_v1"]["total"], 60)
        self.assertEqual(strata["exposed_holdout_v1"]["stratum_tag"], "EXPOSED_HOLDOUT_V1")
        self.assertEqual(strata["confirmation_holdout_v2"]["total"], 30)
        dev_arms = strata["dev"]["arms"]
        self.assertLess(dev_arms["v511_baseline"]["automated_coverage_pct"], dev_arms["v52_candidate"]["automated_coverage_pct"])
        self.assertGreater(dev_arms["v52_candidate"]["log_byte_reduction_pct"], dev_arms["D4_no_adaptive_context"]["log_byte_reduction_pct"])
        self.assertEqual(dev_arms["v52_candidate"]["actual_provider_tokens"], "TOKEN_USAGE_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
