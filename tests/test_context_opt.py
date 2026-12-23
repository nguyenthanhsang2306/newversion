"""Unit tests for candidate/skills/token-budget-guard/scripts/context_opt.py."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "token-budget-guard" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import context_opt  # noqa: E402


class TestContextOpt(unittest.TestCase):
    def test_read_guard_dedup_delta_and_raw_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "module.py"
            ledger = root / "ledger.json"
            lines = [f"line_{i} = {i}" for i in range(1, 201)]
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")
            orig_sha = hashlib.sha256(target.read_bytes()).hexdigest()

            r1 = context_opt.read_guard(target, start=1, end=50, ledger_path=ledger)
            self.assertEqual(r1["status"], "FIRST_READ")
            self.assertEqual(r1["sha256"], orig_sha)

            r2 = context_opt.read_guard(target, ledger_path=ledger)
            self.assertEqual(r2["status"], "UNCHANGED_STUB")
            self.assertGreater(r2["saved_chars_est"], 1500)

            r_raw = context_opt.read_guard(target, ledger_path=ledger, raw=True)
            self.assertEqual(r_raw["status"], "RAW_BYPASS")
            self.assertIn("200: line_200 = 200", r_raw["content"])

            lines[140] = "line_141 = 9999  # fixed"
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")
            r3 = context_opt.read_guard(target, ledger_path=ledger)
            self.assertEqual(r3["status"], "DELTA_CHANGED")
            self.assertIn("line_141 = 9999", r3["content"])
            self.assertLess(len(r3["content"]), len(target.read_text(encoding="utf-8")) // 2)

    def test_symbols_python_and_c_verilog_outline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            py_f = root / "trainer.py"
            py_f.write_text(
                "import math\n\nclass Trainer:\n    def step(self, x: float) -> float:\n        return x * 2.0\n\ndef eval_acc() -> int:\n    return 1\n",
                encoding="utf-8",
            )
            out = context_opt.inspect_symbols(py_f)
            self.assertEqual(out["status"], "OUTLINE")
            names = [s["name"] for s in out["symbols"]]
            self.assertEqual(names, ["Trainer", "Trainer.step", "eval_acc"])

            ext = context_opt.inspect_symbols(py_f, symbol_name="step")
            self.assertEqual(ext["status"], "SYMBOL_EXTRACTED")
            self.assertIn("return x * 2.0", ext["content"])

            v_f = root / "fifo.v"
            v_f.write_text("module sync_fifo #(parameter D=8) (input clk);\nendmodule\n", encoding="utf-8")
            v_out = context_opt.inspect_symbols(v_f)
            self.assertEqual(v_out["symbols"][0]["name"], "sync_fifo")

    def test_compress_log_preserves_errors_warnings_math_citations_and_redacts_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw_out = root / "redacted.log"
            noisy = [f"tests/test_ok.py::test_case_{i} PASSED" for i in range(180)]
            noisy.insert(40, "src/model.c:18:5: warning: unused variable 'tmp' [-Wunused-variable]")
            noisy.insert(90, "AssertionError: expected loss <= 0.1, got 0.95 (see API_KEY=sk-proj-secret1234567890abcd)")
            noisy.insert(110, "$$\\mathcal{L}_{total} = \\mathcal{L}_{CE} + \\lambda \\sum_i F_i (\\theta_i - \\theta_i^*)^2$$")
            noisy.insert(111, "Reference check doi:10.1145/1234567.8901234 verified")
            noisy.append("Summary: 1 failed, 179 passed, 1 warning in 2.34s")
            raw_text = "\n".join(noisy)

            res = context_opt.compress_log(raw_text, profile="pytest", raw_out=raw_out)
            self.assertEqual(res["status"], "COMPRESSED")
            self.assertLess(res["compressed_bytes"], res["raw_bytes"])
            self.assertIn("warning: unused variable", res["content"])
            self.assertIn("AssertionError: expected loss", res["content"])
            self.assertIn("\\mathcal{L}_{total}", res["content"])
            self.assertIn("doi:10.1145/1234567.8901234", res["content"])
            self.assertIn("1 failed, 179 passed, 1 warning", res["content"])
            self.assertNotIn("sk-proj-secret1234567890abcd", res["content"])
            self.assertTrue(raw_out.exists())
            saved_raw = raw_out.read_text(encoding="utf-8")
            self.assertNotIn("sk-proj-secret1234567890abcd", saved_raw)
            self.assertIn("[REDACTED_API_KEY]", saved_raw)

            full_res = context_opt.compress_log(raw_text, profile="pytest", full=True)
            self.assertEqual(full_res["status"], "FULL_LOSSLESS")
            self.assertIn("test_case_99 PASSED", full_res["content"])

    def test_repo_delta_and_handoff_pack(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "proj"
            (repo / "src").mkdir(parents=True)
            (repo / "node_modules" / "pkg").mkdir(parents=True)
            (repo / "src" / "main.py").write_text("print('v1')\n", encoding="utf-8")
            (repo / "node_modules" / "pkg" / "huge.js").write_text("x" * 10000, encoding="utf-8")
            ledger = root / "repo_ledger.json"

            d1 = context_opt.repo_delta(repo, ledger_path=ledger)
            self.assertEqual(d1["added"], ["src/main.py"])
            self.assertIn("node_modules", d1["skipped_dirs"])

            (repo / "src" / "main.py").write_text("print('v2')\n", encoding="utf-8")
            d2 = context_opt.repo_delta(repo, ledger_path=ledger)
            self.assertEqual(d2["modified"], ["src/main.py"])

            md = context_opt.handoff_pack(
                {
                    "task_id": "M5-TO",
                    "status": "VERIFIED",
                    "artifacts": [{"path": "scripts/context_opt.py", "sha256": "abcdef0123456789"}],
                    "checks": [{"cmd": "python -B -m unittest", "exit_code": 0, "summary": "4/4 OK"}],
                    "next_action": "Run Step 4 benchmark",
                },
                out_format="md",
            )
            self.assertIn("TASK: M5-TO | STATUS: VERIFIED", md)
            self.assertIn("exit=0", md)


if __name__ == "__main__":
    unittest.main()
