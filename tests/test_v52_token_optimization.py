"""Phase 5 tests for adaptive context modes, heading-aware reads, failure-first logs, and non-double-counted tokens (<25 KB)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
TOOLS_DIR = ROOT / "tools"

for _p in (TBG_SCRIPTS, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import context_opt as opt  # noqa: E402
import token_accounting as TA  # noqa: E402


class TestV52AdaptiveContextAndAccounting(unittest.TestCase):
    def test_auto_context_mode_selection(self) -> None:
        self.assertEqual(opt.plan_context_mode("What is Ohm's law?", num_files=1, total_bytes=300)["context_mode"], "DIRECT")
        self.assertEqual(opt.plan_context_mode("Debug traceback in uart.py and verify baud", num_files=1, total_bytes=5000)["context_mode"], "TARGETED")
        self.assertEqual(opt.plan_context_mode("Cross-check board schematic vs firmware", num_files=4, cross_document=True)["context_mode"], "MULTI_SOURCE")
        self.assertEqual(opt.plan_context_mode("Run full systematic review PRISMA across 12 papers", num_files=12, full_research=True)["context_mode"], "DEEP")

    def test_heading_aware_read_cache_invalidation_and_env_hash(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            doc = d / "lecture.md"
            cache = d / "head_cache.json"
            doc.write_text(
                "# Intro\nGeneral background filler text repeated.\n\n"
                "# Voltage Limit\nMax VDD = 3.3V nominal. SAFETY WARNING: not 5V tolerant.\n\n"
                "# Unrelated History\nOld notes from 2019.\n",
                encoding="utf-8",
            )
            r1 = opt.read_headings_selective(doc, query="voltage VDD", cache_path=cache, env_hash="env_v1")
            self.assertFalse(r1["cache_hit"])
            headings = [s["heading"] for s in r1["sections"]]
            self.assertIn("Voltage Limit", headings)
            self.assertEqual(headings[0], "Voltage Limit")

            # Identical hash + env_hash -> cache hit
            r2 = opt.read_headings_selective(doc, query="voltage VDD", cache_path=cache, env_hash="env_v1")
            self.assertTrue(r2["cache_hit"])

            # Environment hash changes -> invalidates cache immediately!
            r_env = opt.read_headings_selective(doc, query="voltage VDD", cache_path=cache, env_hash="env_v2")
            self.assertFalse(r_env["cache_hit"])

            # Source file mutates -> invalidates cache immediately!
            doc.write_text("# Voltage Limit\nChanged to 1.8V nominal.\n", encoding="utf-8")
            r_mut = opt.read_headings_selective(doc, query="voltage VDD", cache_path=cache, env_hash="env_v2")
            self.assertFalse(r_mut["cache_hit"])
            self.assertIn("1.8V", r_mut["sections"][0]["content"])

    def test_failure_first_log_reduction_preserves_errors_units_signatures(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log_p = Path(td) / "build.log"
            noise = "\n".join(f"[  {i}%] Building C object mod_{i}.o" for i in range(1, 200))
            payload = (
                noise + "\n"
                "src/uart.c:42:12: error: static assertion failed: VDD=3.3V\n"
                "Traceback (most recent call last):\n"
                "  File \"verify.py\", line 19, in check\n"
                "WARNING: Negative STA WNS = -0.45 ns on clk_spi\n"
                "def verify_crc32(buf: bytes) -> int:\n"
            )
            log_p.write_text(payload, encoding="utf-8")
            res = opt.extract_failure_first_summary(log_p)
            self.assertGreater(res["byte_reduction_pct"], 70.0)
            out = res["content"]
            self.assertIn("VDD=3.3V", out)
            self.assertIn("error:", out)
            self.assertIn("WNS = -0.45 ns", out)
            self.assertIn("def verify_crc32", out)

    def test_cli_additive_subcommands(self) -> None:
        cp = subprocess.run(
            [sys.executable, "-B", str(TBG_SCRIPTS / "context_opt.py"), "plan-context", "--prompt", "Check UART DMA error", "--format", "compact"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("CONTEXT_MODE=TARGETED", cp.stdout)

    def test_token_accounting_separates_actual_vs_unavailable_and_failed_waste(self) -> None:
        recs = [
            {"task_id": "t1", "workload": "short_question", "success": True, "user_prompt_chars": 80, "model_output_chars": 120},
            {"task_id": "t2", "workload": "long_compiler_log", "success": False, "user_prompt_chars": 400, "tool_io_chars": 2000, "model_output_chars": 800, "retries": 2},
            {"task_id": "t3", "workload": "academic_exercise", "success": True, "provider_input_tokens": 500, "provider_cached_tokens": 200, "provider_output_tokens": 100},
        ]
        s0 = TA.summarize_task_tokens(recs[0])
        self.assertEqual(s0["usage_status"], "TOKEN_USAGE_UNAVAILABLE")
        self.assertIsNone(s0["provider_total_tokens"])
        self.assertEqual(s0["estimated_tokens_chars4"], 50.0)

        s2 = TA.summarize_task_tokens(recs[2])
        self.assertEqual(s2["usage_status"], "MEASURED_PROVIDER_TOKENS")
        self.assertEqual(s2["provider_uncached_input_tokens"], 300)
        self.assertEqual(s2["provider_total_tokens"], 600)

        agg = TA.aggregate_token_efficiency(recs)
        self.assertEqual(agg["metric_basis"], "MIXED_PARTIAL_TELEMETRY")
        self.assertEqual(agg["actual_telemetry_count"], 1)
        self.assertEqual(agg["measured_metrics"]["mean_tokens"], 600.0)
        self.assertEqual(agg["estimated_metrics"]["count"], 2)
        self.assertEqual(agg["failed_tasks"], 1)
        self.assertGreater(agg["failed_task_token_waste"], 0.0)
        # <5 tasks give None for p90; 6 unique tasks give measured/estimated p90 cleanly
        self.assertIsNone(agg["p90_tokens"])
        recs2 = [dict(r, task_id=f"{r['task_id']}_b") for r in recs]
        agg_full = TA.aggregate_token_efficiency(recs + recs2)
        self.assertEqual(agg_full["measured_metrics"]["count"], 2)
        self.assertEqual(agg_full["estimated_metrics"]["count"], 4)


if __name__ == "__main__":
    unittest.main()
