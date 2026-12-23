"""RC3 adaptive recommendations, compact evidence and project-file safety."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/token-budget-guard/scripts/context_opt.py"
FIXTURE = ROOT / "tests/fixtures/synthetic_repo"
SOURCE = FIXTURE / "src/ml/continual_learner.py"
LOG = FIXTURE / "logs/pytest_verbose.log"
with patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
    import context_opt as opt


class Recommendations(unittest.TestCase):
    def check_mode(self, expected, **kwargs):
        result = opt.recommend_mode(**kwargs)
        self.assertEqual(set(result), {"mode", "reason", "threshold_basis", "use_context_opt",
                                       "estimated_direct_bytes", "estimated_mode_bytes"})
        self.assertEqual(result["mode"], expected)
        self.assertEqual(result["use_context_opt"], expected not in {"RAW", "DIRECT"})
        self.assertTrue(result["reason"])
        self.assertIn("rc3_threshold_sweep.json", result["threshold_basis"])
        if expected in {"RAW", "DIRECT"}:
            self.assertEqual(result["estimated_direct_bytes"], result["estimated_mode_bytes"])
        return result

    def test_break_even_lines_and_bytes(self):
        for task, size, mode in (("symbols", 2330, "COMPACT"), ("log", 2293, "COMPRESSED"),
                                 ("handoff", 2330, "COMPACT")):
            with self.subTest(task=task):
                self.check_mode("DIRECT", task_kind=task, lines=49)
                self.check_mode("DIRECT", task_kind=task, bytes_size=size - 1)
                self.check_mode(mode, task_kind=task, lines=50)
                res = self.check_mode(mode, task_kind=task, bytes_size=size)
                self.assertLess(res["estimated_mode_bytes"], size)
        self.check_mode("COMPACT", file_path=FIXTURE / "handoff_fixture.json", task_kind="handoff")

    def test_incremental_requires_size_repeat_and_ledger(self):
        self.check_mode("DIRECT", lines=1000, has_ledger=True)
        self.check_mode("DIRECT", lines=1000, repeat_count=2)
        repeat = dict(repeat_count=2, has_ledger=True)
        self.check_mode("DIRECT", lines=49, **repeat)
        self.check_mode("INCREMENTAL", lines=50, **repeat)
        self.check_mode("INCREMENTAL", bytes_size=2330, **repeat)
        self.check_mode("DIRECT", task_kind="repo", repo_files=59, **repeat)
        self.check_mode("INCREMENTAL", task_kind="repo", repo_files=60, **repeat)
        self.check_mode("COMPACT", task_kind="repo", repo_files=60, repeat_count=2)

    def test_clutter_must_be_observed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(20):
                (root / str(i)).touch()
            args = dict(task_kind="repo", file_path=root, repeat_count=2, has_ledger=True)
            self.check_mode("DIRECT", **args)
            (root / "build").mkdir()
            for i in range(45):
                (root / "build" / str(i)).touch()
            self.check_mode("INCREMENTAL", **args)

    def test_raw_precedence(self):
        for flags in (dict(task_kind="log", needs_verbatim=True), dict(is_research_or_math=True),
                      dict(task_kind="research")):
            result = self.check_mode("RAW", lines=5000, repeat_count=3, has_ledger=True, **flags)
            self.assertIn("citations", result["reason"])
            self.assertIn("formulas", result["reason"])

    def test_recommend_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", str(SCRIPT), "recommend", *map(str, args)],
                                  capture_output=True, encoding="utf-8", check=True, timeout=20).stdout

        result = json.loads(run("--file", LOG, "--task", "log"))
        self.assertEqual(result["mode"], "COMPRESSED")
        self.assertEqual(result["estimated_direct_bytes"], LOG.stat().st_size)
        self.assertTrue(run("--task", "repo", "--repo-files", 60, "--repeat", 2, "--has-ledger",
                            "--format", "compact").startswith("INCREMENTAL "))
        self.assertEqual(json.loads(run("--lines", 100, "--research"))["mode"], "RAW")
        self.assertEqual(json.loads(run("--bytes", 9000, "--needs-verbatim"))["mode"], "RAW")


class CompactCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "input.py"
        self.state = self.root / "ledger.json"

    def cli(self, *args, fmt="compact"):
        out, err = io.StringIO(), io.StringIO()
        flags = ["--format", fmt] if fmt else []
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(opt.main([*map(str, args), *flags]), 0)
        self.stderr = err.getvalue()
        return out.getvalue()

    def test_real_fixture_savings_and_defaults(self):
        cases = [
            ("read-guard", "--file", SOURCE, "--start", 995, "--end", 1020),
            ("symbols", "--file", SOURCE),
            ("symbols", "--file", SOURCE, "--symbol", "compute_forgetting_rate"),
            ("compress-log", "--file", LOG, "--profile", "pytest"),
            ("repo-delta", "--root", FIXTURE),
            ("handoff-pack", "--input", FIXTURE / "handoff_fixture.json"),
        ]
        for args in cases:
            with self.subTest(command=args):
                compact = self.cli(*args)
                encoded = self.cli(*args, fmt="json")
                self.assertEqual(self.cli(*args, fmt=None), compact if args[0] == "handoff-pack" else encoded)
                self.assertLess(len(compact.encode()), 0.90 * len(encoded.encode()))
                result = json.loads(encoded)
                if args[0] == "read-guard" or result.get("status") == "SYMBOL_EXTRACTED":
                    self.assertEqual(compact.split("\n", 1)[1], result["content"] + "\n")
                if args[0] == "compress-log":
                    self.assertEqual(compact.splitlines()[1:], result["content"].splitlines()[:-1])

    def test_read_statuses_and_hash_only_ledger(self):
        rows = [f"unique_value_{i}" for i in range(80)]
        self.src.write_text("\n".join(rows), encoding="utf-8")
        args = ("read-guard", "--file", self.src, "--ledger", self.state)
        first = self.cli(*args)
        self.assertRegex(first, r"^SOURCE_RANGE .* sha256=[a-f0-9]{12} range=1-80/80")
        stub = self.cli(*args)
        self.assertTrue(stub.startswith("UNCHANGED_STUB "))
        self.assertEqual(len(stub.splitlines()), 1)
        rows[30] = "changed_value"
        self.src.write_text("\n".join(rows), encoding="utf-8")
        delta = self.cli(*args)
        self.assertTrue(delta.startswith("BLOCK_DELTA "))
        self.assertIn("31: changed_value", delta)
        self.src.write_text("unique_value_new\n" * 80, encoding="utf-8")
        self.assertTrue(self.cli(*args, "--max-lines", 3).startswith("BOUNDED_REREAD "))
        self.assertTrue(self.cli(*args, "--raw").startswith("RAW "))
        data = self.state.read_text(encoding="utf-8")
        self.assertEqual(json.loads(data)["schema_version"], 2)
        self.assertNotIn("snapshot_lines", data)
        self.assertNotIn("unique_value", data)

    def test_legacy_warning_never_prints_snapshot(self):
        self.src.write_text("safe", encoding="utf-8")
        old = json.dumps({"files": {"x": {"snapshot_lines": ["PRIVATE_LEGACY_CONTENT"]}}})
        self.state.write_text(old, encoding="utf-8")
        out = self.cli("read-guard", "--file", self.src, "--ledger", self.state)
        self.assertIn("legacy_snapshot_entries=1", out.splitlines()[0])
        self.assertNotIn("PRIVATE_LEGACY_CONTENT", out + self.stderr)
        self.assertEqual(self.state.read_text(encoding="utf-8"), old)

    def test_symbol_decorators_docstring_and_redaction(self):
        self.src.write_text('@wrap\nclass C:\n    @staticmethod\n    def run():\n'
                            '        """Keep me."""\n        token = "CANARY_SYMBOL"\n', encoding="utf-8")
        args = ("symbols", "--file", self.src)
        self.assertEqual(self.cli(*args), "class C L1-6\nmethod C.run L3-6\n")
        out = self.cli(*args, "--symbol", "run")
        self.assertIn('method C.run L3-6\n3:     @staticmethod', out)
        self.assertIn('5:         """Keep me."""', out)
        self.assertNotIn("CANARY_SYMBOL", out)
        self.assertEqual(opt.inspect_symbols(self.src)["symbols"][1]["start_line"], 4)
        self.assertIn("SYMBOL_NOT_FOUND", self.cli(*args, "--symbol", "missing"))

    def test_diagnostics_multiplicity_chained_trace_and_scientific_evidence(self):
        evidence = [
            "exit code 0", "exit code 0", "exit code 1", "RuntimeWarning: check 1",
            "RuntimeWarning: check 1", "Traceback (most recent call last):", '  File "first.py", line 1',
            "    load()", "KeyError: missing", "During handling of the above exception, another exception occurred:",
            "Traceback (most recent call last):", '  File "second.py", line 9', "    retry()", "ValueError: bad",
            "@article{ref,", "  title = {Preserve {nested} braces},", "  year = {2026}", "}",
            r"\begin{equation}", "  x = y + z", r"\end{equation}", "DOI: 10.1234/abc.123",
        ]
        noise = [f"test_unit.py::test_{i} PASSED" for i in range(80)]
        self.src.write_text("\n".join(noise + evidence + noise), encoding="utf-8")
        args = ("compress-log", "--file", self.src, "--profile", "pytest", "--exit-code", 1)
        output = self.cli(*args)
        header = output.splitlines()[0]
        for item in ("profile=pytest", "process_exit_code=1", "evidence_status=INSUFFICIENT_EVIDENCE",
                     "WARNING", "exit_code_lines=3", "warning=2", "critical=", "lines=182->"):
            self.assertIn(item, header)
        self.assertIn("\n".join(evidence), output)
        self.assertEqual(output.count("exit code 0"), 2)
        self.assertEqual(output.count("exit code 1"), 1)
        self.assertIn("COMPLETE_WITH_REDACTED_RAW", self.cli(*args, "--raw-out", self.state))
        full = self.cli(*args, "--full")
        self.assertIn("FULL_LOSSLESS", full)
        self.assertEqual(full.split("\n", 1)[1].encode(), self.src.read_bytes())
        stdout = subprocess.check_output([sys.executable, "-B", str(SCRIPT), *map(str, args),
                                          "--full", "--format", "compact"], timeout=20)
        self.assertEqual(stdout.split(b"\n", 1)[1], self.src.read_bytes())

    def test_partial_private_key_is_masked_before_slicing(self):
        self.src.write_bytes(b"-----BEGIN PRIVATE KEY-----\nSECRET_MATERIAL\n-----END PRIVATE KEY-----\nsafe")
        out = self.cli("read-guard", "--file", self.src, "--start", 2, "--end", 4)
        self.assertNotIn("SECRET_MATERIAL", out)
        self.assertIn("4: safe", out)

    def test_secret_canaries_at_head_middle_tail(self):
        markers = ['api_key="HEAD_CANARY with spaces"', "pass\x1b[31mword='MID_CANARY'",
                   "Bearer TAIL_CANARY_123456"]
        self.src.write_text("\n".join(markers), encoding="utf-8")
        packet = self.root / "packet.json"
        packet.write_text(json.dumps(dict(task_id=markers[0], checks=[dict(summary=markers[1])],
                                          next_action=markers[2])), encoding="utf-8")
        read = self.cli("read-guard", "--file", self.src, "--ledger", self.state)
        raw = self.root / "raw.txt"
        log = self.cli("compress-log", "--file", self.src, "--raw-out", raw, "--exit-code", 0)
        self.assertIn("process_exit_code=0", log)
        # Policy change (V5.0-RC3 Hardening CG-02): default path_mode="relative" emits <external>/<name>.
        self.assertIn(f"raw_out=<external>/{raw.name}", log)
        log_abs = self.cli("compress-log", "--file", self.src, "--raw-out", raw, "--exit-code", 0, "--path-mode", "absolute")
        self.assertIn(f"raw_out={raw}", log_abs)
        handoff = self.cli("handoff-pack", "--input", packet)
        for text in (read, log, handoff, raw.read_text(encoding="utf-8")):
            self.assertNotIn("CANARY", text)
            self.assertGreaterEqual(text.count("[REDACTED_"), 3)
        self.assertNotIn("CANARY", self.state.read_text(encoding="utf-8"))

    def test_raw_out_cannot_overwrite_source_or_hardlink(self):
        original = b"password=KEEP_ORIGINAL"
        self.src.write_bytes(original)
        alias = self.root / "hardlink.log"
        os.link(self.src, alias)
        for path in (self.src, alias):
            with self.subTest(path=path), self.assertRaises(SystemExit) as caught:
                self.cli("compress-log", "--file", self.src, "--raw-out", path)
            self.assertNotEqual(caught.exception.code, 0)
            self.assertEqual(self.src.read_bytes(), original)

    def test_repository_baseline_and_changed_paths_only(self):
        other = self.root / "old"
        other.mkdir()
        (other / "foreign").touch()
        repo = self.root / "current"
        repo.mkdir()
        ledger = repo / "ledger.json"
        opt.repo_delta(other, ledger_path=ledger)
        for name in ("same", "old", "del"):
            (repo / name).touch()
        args = ("repo-delta", "--root", repo, "--ledger", ledger)
        initial = self.cli(*args, fmt=None)
        self.assertEqual(json.loads(initial)["added"], ["del", "old", "same"])
        self.assertEqual(json.loads(initial)["removed"], [])
        (repo / "old").write_bytes(b"edit")
        (repo / "new").touch()
        (repo / "del").unlink()
        self.assertEqual(self.cli(*args).splitlines(), [
            "REPO_DELTA tracked=3 added=1 mod=1 rem=1 unch=1 skipped=0", "+ new", "M old", "- del"])
        self.assertEqual(self.cli(*args).strip(), "REPO_DELTA tracked=3 added=0 mod=0 rem=0 unch=3 skipped=0")
        self.assertNotIn("ledger.json", json.loads(ledger.read_text(encoding="utf-8"))["repo_files"])


if __name__ == "__main__":
    unittest.main()
