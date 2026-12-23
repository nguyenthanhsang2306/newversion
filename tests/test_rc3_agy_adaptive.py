"""Independent Antigravity RC3 unit tests for adaptive context_opt.py.

Tests CRLF & Vietnamese Unicode preservation, compact secret redaction across
all subcommands, exit code / chained traceback / DOI / BibTeX / INSUFFICIENT_EVIDENCE
preservation, legacy snapshot warning without leaking content, all 5 recommend_mode
outputs, P0 safety guards, and RC2 JSON default backward compatibility.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "token-budget-guard" / "scripts" / "context_opt.py"
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic_repo"

sys.path.insert(0, str(SCRIPT.parent))
import context_opt as opt  # noqa: E402


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        check=False,
    )


class AgyRC3AdaptiveTests(unittest.TestCase):
    def test_vietnamese_unicode_and_crlf_compact_full_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "vn_log.log"
            payload = (
                "Bắt đầu kiểm thử tiếng Việt có dấu: đọc ghi đầy đủ\r\n"
                + ("tests/t.py::test_pass_001 PASSED\r\n" * 60)
                + "Cảnh báo: giá trị ngưỡng α = 0.05 bị vượt\r\n"
                + "exit code: 0\r\n"
                + "exit code: 1\r\n"
                + "Kết thúc: dữ liệu nguyên vẹn\r\n"
            )
            fp.write_bytes(payload.encode("utf-8"))

            p_comp = run_cli("compress-log", "--file", str(fp), "--profile", "pytest", "--exit-code", "1", "--format", "compact")
            self.assertEqual(p_comp.returncode, 0, p_comp.stderr)
            self.assertIn("Bắt đầu kiểm thử tiếng Việt có dấu: đọc ghi đầy đủ", p_comp.stdout)
            self.assertIn("Cảnh báo: giá trị ngưỡng α = 0.05 bị vượt", p_comp.stdout)
            self.assertIn("exit code: 0", p_comp.stdout)
            self.assertIn("exit code: 1", p_comp.stdout)
            self.assertIn("INSUFFICIENT_EVIDENCE", p_comp.stdout.splitlines()[0])

            # Binary check: --full --format compact preserves exact CRLF bytes without CRCRLF
            p_full = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "compress-log", "--file", str(fp), "--profile", "pytest", "--full", "--format", "compact"],
                capture_output=True,
                timeout=20,
                check=False,
            )
            self.assertEqual(p_full.returncode, 0)
            body = p_full.stdout.split(b"\n", 1)[1]
            self.assertEqual(body, payload.encode("utf-8"))
            self.assertNotIn(b"\r\r\n", body)

    def test_compact_secret_redaction_start_mid_end_and_ansi_quoted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            src = td / "sec.log"
            src.write_text(
                'api_key="AGY_HEAD_SECRET_999"\n'
                + ("tests/a.py::test_ok PASSED\n" * 40)
                + "Authorization: Bearer AGY_MID_BEARER_XYZ123\n"
                + ("tests/a.py::test_ok2 PASSED\n" * 40)
                + "\x1b[31mpassword\x1b[0m='AGY_TAIL_SECRET_777'\n",
                encoding="utf-8",
            )
            hp = td / "hp.json"
            hp.write_text(
                json.dumps({
                    "task_id": "T-SEC",
                    "status": "OK",
                    "artifacts": [{"path": "a.py", "sha256": "abcd1234abcd1234"}],
                    "checks": [{"cmd": "test", "exit_code": 0, "summary": 'secret="AGY_HP_SECRET"'}],
                    "blockers": [],
                    "next_action": "Bearer AGY_HP_BEARER",
                }),
                encoding="utf-8",
            )
            raw_out = td / "redacted.log"
            ledger = td / "rg.json"

            p_rg = run_cli("read-guard", "--file", str(src), "--start", "1", "--end", "90", "--ledger", str(ledger), "--format", "compact")
            p_cl = run_cli("compress-log", "--file", str(src), "--raw-out", str(raw_out), "--format", "compact")
            p_hp = run_cli("handoff-pack", "--input", str(hp), "--format", "compact")

            for p in (p_rg, p_cl, p_hp):
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertNotIn("AGY_HEAD_SECRET_999", p.stdout)
                self.assertNotIn("AGY_MID_BEARER_XYZ123", p.stdout)
                self.assertNotIn("AGY_TAIL_SECRET_777", p.stdout)
                self.assertNotIn("AGY_HP_SECRET", p.stdout)
                self.assertNotIn("AGY_HP_BEARER", p.stdout)
                self.assertIn("[REDACTED_", p.stdout)
            raw_txt = raw_out.read_text(encoding="utf-8")
            self.assertNotIn("AGY_HEAD_SECRET_999", raw_txt)
            self.assertNotIn("AGY_MID_BEARER_XYZ123", raw_txt)
            self.assertNotIn("AGY_TAIL_SECRET_777", raw_txt)
            self.assertNotIn("snapshot_lines", ledger.read_text(encoding="utf-8"))

    def test_compact_preserves_exit_multiplicity_traceback_doi_bibtex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "mixed.log"
            body = (
                [f"tests/m.py::test_pass_{i} PASSED" for i in range(60)]
                + [
                    "exit code: 0",
                    "exit code: 0",
                    "exit code: 1",
                    "Traceback (most recent call last):",
                    '  File "app/core.py", line 42, in run',
                    "    step()",
                    "RuntimeError: outer boom",
                    "During handling of the above exception, another exception occurred:",
                    "Traceback (most recent call last):",
                    '  File "app/io.py", line 17, in flush',
                    "    write()",
                    "OSError: disk full",
                    "doi:10.1073/pnas.1611835114",
                    "@article{k2017, title={Overcoming catastrophic forgetting}, year={2017}, doi={10.1073/pnas.1611835114}}",
                ]
                + [f"tests/m.py::test_tail_{i} PASSED" for i in range(60)]
            )
            fp.write_text("\n".join(body) + "\n", encoding="utf-8")
            p = run_cli("compress-log", "--file", str(fp), "--profile", "pytest", "--exit-code", "1", "--format", "compact")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout.count("exit code: 0"), 2)
            self.assertEqual(p.stdout.count("exit code: 1"), 1)
            self.assertIn("RuntimeError: outer boom", p.stdout)
            self.assertIn("OSError: disk full", p.stdout)
            self.assertIn("10.1073/pnas.1611835114", p.stdout)
            self.assertIn("Overcoming catastrophic forgetting", p.stdout)
            self.assertIn("process_exit_code=1", p.stdout.splitlines()[0])
            self.assertIn("INSUFFICIENT_EVIDENCE", p.stdout.splitlines()[0])

    def test_legacy_ledger_warning_in_compact_no_leak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            src = td / "a.py"
            src.write_text("x = 1\n", encoding="utf-8")
            leg = td / "legacy.json"
            original = json.dumps({"files": {str(src): {"snapshot_lines": ["DO_NOT_LEAK_VN_MẬT_MÃ"]}}})
            leg.write_text(original, encoding="utf-8")
            p = run_cli("read-guard", "--file", str(src), "--ledger", str(leg), "--format", "compact")
            self.assertEqual(p.returncode, 0)
            self.assertIn("legacy_snapshot_entries=1", p.stdout.splitlines()[0])
            self.assertNotIn("DO_NOT_LEAK_VN_MẬT_MÃ", p.stdout + p.stderr)
            self.assertEqual(leg.read_text(encoding="utf-8"), original)

    def test_recommend_five_modes_and_cli_default_json_compat(self) -> None:
        self.assertEqual(opt.recommend_mode(lines=30, bytes_size=900, task_kind="read")["mode"], "DIRECT")
        self.assertEqual(opt.recommend_mode(lines=200, task_kind="symbols")["mode"], "COMPACT")
        self.assertEqual(opt.recommend_mode(lines=200, task_kind="log")["mode"], "COMPRESSED")
        self.assertEqual(opt.recommend_mode(lines=200, task_kind="read", repeat_count=2, has_ledger=True)["mode"], "INCREMENTAL")
        self.assertEqual(opt.recommend_mode(lines=200, task_kind="log", is_research_or_math=True)["mode"], "RAW")
        self.assertEqual(opt.recommend_mode(lines=200, task_kind="log", needs_verbatim=True)["mode"], "RAW")

        # Default CLI without --format stays valid RC2 JSON
        p_def = run_cli("symbols", "--file", str(FIXTURE / "src" / "ml" / "continual_learner.py"), "--symbol", "compute_forgetting_rate")
        self.assertEqual(p_def.returncode, 0)
        obj = json.loads(p_def.stdout)
        self.assertEqual(obj["status"], "SYMBOL_EXTRACTED")

        # Compact CLI is strictly smaller than default JSON
        p_cmp = run_cli("symbols", "--file", str(FIXTURE / "src" / "ml" / "continual_learner.py"), "--symbol", "compute_forgetting_rate", "--format", "compact")
        self.assertEqual(p_cmp.returncode, 0)
        self.assertLess(len(p_cmp.stdout.encode("utf-8")), len(p_def.stdout.encode("utf-8")))

    def test_raw_out_samefile_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "orig.log"
            fp.write_text("important=1\n", encoding="utf-8")
            p = run_cli("compress-log", "--file", str(fp), "--raw-out", str(fp))
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(fp.read_text(encoding="utf-8"), "important=1\n")


if __name__ == "__main__":
    unittest.main()
