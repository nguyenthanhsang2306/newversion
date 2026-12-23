"""Independent Antigravity RC2 tests for UI-09 (compress_log) and UI-10a (read_guard).

Locked BEFORE Round 2 fixes. Covers signal preservation, multi-line tracebacks/BibTeX,
hash-only ledger, legacy snapshot handling, secret containment, and cross-mode parity.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "token-budget-guard" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import context_opt  # noqa: E402


class TestRC2AgyContextOpt(unittest.TestCase):
    def test_ui09_exit_code_0_0_1_in_middle_and_other_exit_codes(self) -> None:
        lines = [f"step header {i}" for i in range(6)]
        lines.extend(
            [
                "exit code: 0",
                "exit code: 0",
                "exit code: 1",
                "worker 1 exit status 0",
                "worker 2 exit status 0",
                "worker 3 exit status 2",
                "subtask rc=0",
                "subtask rc=0",
                "subtask rc=137",
                "collect2: ld returned 1 exit status",
            ]
        )
        lines.extend([f"tail noise {i}" for i in range(12)])
        raw = "\n".join(lines)

        with tempfile.TemporaryDirectory() as td:
            raw_out = Path(td) / "exit_raw.log"
            res = context_opt.compress_log(raw, profile="auto", raw_out=raw_out)
            out = res["content"]
            self.assertIn("exit code: 1", out)
            self.assertIn("worker 3 exit status 2", out)
            self.assertIn("subtask rc=137", out)
            self.assertIn("returned 1 exit status", out)
            self.assertEqual(res.get("evidence_status"), "COMPLETE_WITH_REDACTED_RAW")

    def test_ui09_templated_warnings_different_values_and_near_tail(self) -> None:
        lines = [f"start {i}" for i in range(6)]
        lines.extend(
            [
                "RuntimeWarning: overflow in batch 0",
                "RuntimeWarning: overflow in batch 0",
                "RuntimeWarning: overflow in batch 1",
                "UserWarning: learning rate clamped at epoch 10",
                "UserWarning: learning rate clamped at epoch 20",
                "UserWarning: learning rate clamped at epoch 30",
                "src/a.c:11:2: warning: conversion to uint8_t from int [-Wconversion]",
                "src/b.c:22:4: warning: conversion to uint16_t from int [-Wconversion]",
                "src/c.c:33:6: warning: conversion to int16_t from long [-Wconversion]",
            ]
        )
        lines.extend([f"tests/t.py::test_ok_{i} PASSED" for i in range(20)])
        lines.append("DeprecationWarning: near-tail warning epoch 99")
        lines.extend([f"tail {i}" for i in range(12)])
        raw = "\n".join(lines)

        with tempfile.TemporaryDirectory() as td:
            raw_out = Path(td) / "warn_raw.log"
            res = context_opt.compress_log(raw, profile="auto", raw_out=raw_out)
            out = res["content"]
            self.assertIn("RuntimeWarning: overflow in batch 1", out)
            self.assertIn("UserWarning: learning rate clamped at epoch 30", out)
            self.assertIn("src/c.c:33:6: warning:", out)
            self.assertIn("DeprecationWarning: near-tail warning epoch 99", out)

    def test_ui09_multiline_traceback_full_preservation(self) -> None:
        lines = [f"info {i}" for i in range(6)]
        lines.extend([f"tests/t.py::test_pass_{i} PASSED" for i in range(10)])
        tb = [
            "Traceback (most recent call last):",
            '  File "src/train.py", line 101, in run_epoch',
            "    loss = step_batch(x, y)",
            "    note_frame = check(0, loss)",
            "    note_frame = check(1, loss)",
            "    note_frame = check(2, loss)",
            "    note_frame = check(3, loss)",
            "  During handling of the above exception, another context:",
            "    inner_diag = verify_stage(0)",
            "    inner_diag = verify_stage(1)",
            "    inner_diag = verify_stage(2)",
            "KeyError: 'missing_adapter_key'",
        ]
        lines.extend(tb)
        lines.extend([f"tests/t.py::test_after_{i} PASSED" for i in range(10)])
        lines.extend([f"end {i}" for i in range(12)])
        raw = "\n".join(lines)

        with tempfile.TemporaryDirectory() as td:
            res = context_opt.compress_log(raw, profile="pytest", raw_out=Path(td) / "tb.log")
            out = res["content"]
            for expected_line in tb:
                self.assertIn(expected_line, out)

    def test_ui09_formulas_doi_and_multiline_bibtex(self) -> None:
        lines = [f"head {i}" for i in range(6)]
        bib = [
            "@article{ref_a_2024,",
            "  year = {2024},",
            "  journal = {Journal 1},",
            "}",
            "@article{ref_b_2025,",
            "  year = {2025},",
            "  journal = {Journal 2},",
            "}",
            "@article{kirkpatrick2017overcoming,",
            "  author = {Kirkpatrick, James and others},",
            "  title = {Overcoming catastrophic forgetting in neural networks},",
            "  journal = {Journal 3},",
            "  year = {2017},",
            "  doi = {10.1073/pnas.1611835114}",
            "}",
        ]
        formulas = [
            r"\begin{equation}",
            r"L_{total} = \mathcal{L}_{CE} + \frac{\lambda}{2} \sum_{i} F_i (\theta_i - \theta_i^*)^2",
            r"\end{equation}",
            r"Inline margin $x_1 + y_1 \le \kappa$",
            r"Inline margin $x_2 + y_2 \le \kappa$",
            r"Inline margin $x_3 + y_3 \le \kappa$",
            r"Block $$\int_0^1 f(t)\,dt = 1$$",
            "Primary reference https://doi.org/10.1145/3534678.3539390 checked.",
        ]
        lines.extend([f"noise step {i}" for i in range(10)])
        lines.extend(formulas)
        lines.extend(bib)
        lines.extend([f"noise post {i}" for i in range(10)])
        lines.extend([f"tail {i}" for i in range(12)])
        raw = "\n".join(lines)

        with tempfile.TemporaryDirectory() as td:
            res = context_opt.compress_log(raw, profile="generic", raw_out=Path(td) / "sci.log")
            out = res["content"]
            for line in formulas + bib:
                self.assertIn(line, out)

    def test_ui09_process_exit_code_and_insufficient_evidence_mode(self) -> None:
        lines = [f"head {i}" for i in range(6)] + [f"tests/t.py::test_{i} PASSED" for i in range(30)] + [f"tail {i}" for i in range(12)]
        raw = "\n".join(lines)
        res_no_raw = context_opt.compress_log(raw, profile="pytest", process_exit_code=1)
        self.assertEqual(res_no_raw.get("process_exit_code"), 1)
        self.assertEqual(res_no_raw.get("evidence_status"), "INSUFFICIENT_EVIDENCE")

        res_full = context_opt.compress_log(raw, profile="pytest", full=True, process_exit_code=1)
        self.assertEqual(res_full["status"], "FULL_LOSSLESS")
        self.assertEqual(res_full.get("process_exit_code"), 1)
        self.assertIn("test_15 PASSED", res_full["content"])

        with tempfile.TemporaryDirectory() as td:
            raw_out = Path(td) / "full_copy.log"
            res_with_raw = context_opt.compress_log(raw, profile="pytest", raw_out=raw_out, process_exit_code=1)
            self.assertEqual(res_with_raw.get("evidence_status"), "COMPLETE_WITH_REDACTED_RAW")
            self.assertTrue(raw_out.exists())
            self.assertEqual(raw_out.read_text(encoding="utf-8"), raw)

    def test_ui10a_hash_only_ledger_never_stores_plaintext_or_canaries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "secret_sample.py"
            ledger = root / "rg_ledger.json"
            body = (
                ["# FAKE_CANARY_HEAD_9911", "API_KEY = 'sk-proj-fake1234567890abcd'"]
                + [f"val_{i} = {i}" for i in range(50)]
                + ["# FAKE_CANARY_MID_8822"]
                + [f"val_{i} = {i}" for i in range(51, 120)]
                + ["# FAKE_CANARY_TAIL_7733"]
            )
            target.write_text("\n".join(body) + "\n", encoding="utf-8")

            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                r1 = context_opt.read_guard(target, start=1, end=10, ledger_path=ledger)
                r_raw = context_opt.read_guard(target, ledger_path=ledger, raw=True)

            self.assertEqual(r1["status"], "FIRST_READ")
            self.assertEqual(r_raw["status"], "RAW_BYPASS")
            # Authorized caller sees requested content, while persistent ledger stores ZERO plaintext
            self.assertIn("FAKE_CANARY_TAIL_7733", r_raw["content"])

            ledger_text = ledger.read_text(encoding="utf-8")
            ledger_obj = json.loads(ledger_text)
            for canary in ("snapshot_lines", "FAKE_CANARY_HEAD_9911", "FAKE_CANARY_MID_8822", "FAKE_CANARY_TAIL_7733", "sk-proj-fake1234567890abcd"):
                self.assertNotIn(canary, ledger_text)
                self.assertNotIn(canary, err_buf.getvalue())
            entry = next(iter(ledger_obj["files"].values()))
            self.assertIn("block_hashes", entry)
            self.assertNotIn("snapshot_lines", entry)
            # Zero leftover temp files
            self.assertEqual([p.name for p in root.iterdir() if ".tmp" in p.name], [])

    def test_ui10a_legacy_snapshot_ledger_warned_not_printed_not_deleted(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "module.py"
            target.write_text("x = 1\ny = 2\n", encoding="utf-8")
            legacy_ledger = root / "legacy_ledger.json"
            norm_key = context_opt.normalize_path(target)
            legacy_payload = {
                "files": {
                    norm_key: {
                        "sha256": "0" * 64,
                        "total_lines": 2,
                        "bytes": 12,
                        "snapshot_lines": ["LEGACY_SECRET_CANARY_DO_NOT_PRINT_4242", "line2"],
                    }
                }
            }
            raw_legacy = json.dumps(legacy_payload, indent=2) + "\n"
            legacy_ledger.write_text(raw_legacy, encoding="utf-8")

            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                res = context_opt.read_guard(target, ledger_path=legacy_ledger)

            self.assertTrue(legacy_ledger.exists(), "Legacy ledger must NOT be auto-deleted")
            self.assertEqual(legacy_ledger.read_text(encoding="utf-8"), raw_legacy, "Legacy ledger must NOT be silently wiped")
            self.assertTrue(res.get("legacy_snapshot_detected"))
            # Policy change (V5.0-RC3 Hardening CG-02): default path_mode="relative" hides absolute user paths.
            self.assertIn(f"<external>/{legacy_ledger.name}", str(res.get("legacy_ledger_path", "")) + err_buf.getvalue())
            self.assertNotIn("LEGACY_SECRET_CANARY_DO_NOT_PRINT_4242", json.dumps(res) + err_buf.getvalue())
            err_abs = io.StringIO()
            with redirect_stderr(err_abs):
                res_abs = context_opt.read_guard(target, ledger_path=legacy_ledger, path_mode="absolute")
            self.assertIn(str(legacy_ledger), str(res_abs.get("legacy_ledger_path", "")) + err_abs.getvalue())

    def test_ui10a_same_filename_two_projects_edit_and_new_session(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p1 = root / "proj_a" / "app.py"
            p2 = root / "proj_b" / "app.py"
            p1.parent.mkdir()
            p2.parent.mkdir()
            ledger = root / "shared_ledger.json"

            lines1 = [f"a_{i} = {i}" for i in range(1, 80)]
            lines2 = [f"b_{i} = {i}" for i in range(1, 80)]
            p1.write_text("\n".join(lines1) + "\n", encoding="utf-8")
            p2.write_text("\n".join(lines2) + "\n", encoding="utf-8")

            self.assertEqual(context_opt.read_guard(p1, ledger_path=ledger)["status"], "FIRST_READ")
            self.assertEqual(context_opt.read_guard(p2, ledger_path=ledger)["status"], "FIRST_READ")

            # Modify p1 only; p2 must remain UNCHANGED_STUB even across a separate process/session
            lines1[45] = "a_46 = 99999  # modified_in_session_2"
            p1.write_text("\n".join(lines1) + "\n", encoding="utf-8")

            cli_p1 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "context_opt.py"), "read-guard", "--file", str(p1), "--ledger", str(ledger)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            d1 = json.loads(cli_p1.stdout)
            self.assertEqual(d1["status"], "DELTA_CHANGED")
            self.assertIn("modified_in_session_2", d1["content"])
            self.assertNotIn("snapshot_lines", ledger.read_text(encoding="utf-8"))

            cli_p2 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "context_opt.py"), "read-guard", "--file", str(p2), "--ledger", str(ledger)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            d2 = json.loads(cli_p2.stdout)
            self.assertEqual(d2["status"], "UNCHANGED_STUB")

    def test_ui10a_secret_redaction_in_raw_out_full_handoff_and_error_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            raw_out = root / "out.log"
            secret = "sk-proj-fake1234567890abcd"
            res = context_opt.compress_log(f"start\nTOKEN={secret}\nend\n", full=True, raw_out=raw_out)
            self.assertNotIn(secret, res["content"])
            self.assertNotIn(secret, raw_out.read_text(encoding="utf-8"))

            hp = context_opt.handoff_pack(
                {
                    "task_id": "RC2-SEC",
                    "status": "OK",
                    "artifacts": [],
                    "checks": [{"cmd": "check", "exit_code": 0, "summary": f"Bearer {secret}abc123456"}],
                    "blockers": [f"api_key={secret}"],
                    "next_action": f"password={secret}",
                },
                out_format="json",
            )
            self.assertNotIn(secret, hp)

            ledger = root / "fail_ledger.json"
            with patch("os.replace", side_effect=OSError("simulated disk error")):
                with self.assertRaises(OSError):
                    context_opt._save_json(ledger, {"k": "v"})
            self.assertEqual([p.name for p in root.iterdir() if ".tmp" in p.name], [])


if __name__ == "__main__":
    unittest.main()
