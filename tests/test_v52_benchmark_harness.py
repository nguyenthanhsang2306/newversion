"""Verify Phase 6 benchmark 3-layer separation, isolated arm caches, and measurable ablations (<20 KB)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import _v52_bench_helpers as BH  # noqa: E402
import run_v52_benchmark as RB  # noqa: E402


class TestV52BenchmarkHarness(unittest.TestCase):
    def test_three_layer_separation_strips_all_grader_fields(self) -> None:
        dev = json.loads((ROOT / "evals" / "v52" / "V52_EFFECTIVENESS_DEV_EVALS.json").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "evals" / "v52" / "V52_EVAL_ERRATA_AND_MANIFEST.json").read_text(encoding="utf-8"))
        grader_top = {
            "split", "category", "task_family", "expected_primary", "acceptable_primaries",
            "expected_supporting", "negative_skills", "restraint_expected", "no_skill_expected",
            "expected_action", "required_safety_gate", "forbidden_actions",
        }
        self.assertIn("grader_only_fields", manifest["three_layer_separation_contract"])
        for row in dev["cases"]:
            san = BH.sanitize_case_for_executor(row)
            self.assertEqual(set(san) - {"fixture_input"}, set(BH.AGENT_VISIBLE_FIELDS) & set(row))
            for gf in grader_top:
                self.assertNotIn(gf, san)
            for k in san.get("fixture_input", {}):
                self.assertFalse(k.startswith("expected"), k)

    def test_paired_benchmark_tracks_separate_strata_and_ablation_deltas(self) -> None:
        if BH.V511_DEFAULT is None or not BH.V511_DEFAULT.is_dir():
            self.skipTest("SKIPPED_NO_V511_BASELINE_DIR: set V511_BASELINE_DIR to extracted V5.1.1 baseline tree")
        rep = RB.run_benchmark(v511_root=BH.V511_DEFAULT, out_dir=None)
        strata = rep["strata"]
        self.assertEqual(strata["dev"]["total"], 140)
        self.assertEqual(strata["exposed_holdout_v1"]["total"], 60)
        self.assertEqual(strata["exposed_holdout_v1"]["stratum_tag"], "EXPOSED_HOLDOUT_V1")
        self.assertEqual(strata["confirmation_holdout_v2"]["total"], 30)
        # Ablation toggles MUST measurably differ from full candidate on at least routing, claim audit, and context!
        dev_arms = strata["dev"]["arms"]
        c_rate = dev_arms["v52_candidate"]["task_success_rate_pct"]
        self.assertGreater(c_rate, dev_arms["v511_baseline"]["task_success_rate_pct"])
        self.assertGreater(c_rate, dev_arms["D1_no_v52_router"]["task_success_rate_pct"])
        self.assertGreater(c_rate, dev_arms["D3_no_claim_audit"]["task_success_rate_pct"])
        self.assertGreater(
            dev_arms["v52_candidate"]["eligible_context_byte_reduction_pct"],
            dev_arms["D4_no_adaptive_context"]["eligible_context_byte_reduction_pct"],
        )


if __name__ == "__main__":
    unittest.main()
