"""Round 2 Codex cross-checks for UI-09 and UI-10a (stdlib only)."""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills/token-budget-guard/scripts/context_opt.py"
sys.path.insert(0, str(SCRIPT.parent))
import context_opt as opt  # noqa: E402


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ContextOptRound2(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "input.txt"
        self.ledger = self.root / "state.json"

    def cli(self, *args, expected=0):
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                              capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        return proc

    def read_cli(self, path, *flags):
        return self.cli("read-guard", "--file", path, "--ledger", self.ledger, *flags)

    def test_profiles_preserve_order_multiplicity_and_counts(self):
        exits = ["exit code: 0", "exit code: 0", "exit code: 1", "exit status 2", "rc=137",
                 "returned 3 exit status", "return code: -1", "exited with 42", "returncode=5"]
        warnings = [f"{kind}Warning: batch {i}" for kind in ("User", "Runtime", "Deprecation", "Future")
                    for i in (1, 1, 2, 3)]
        errors = [f"{kind}: {i}" for kind in ("ValueError", "KeyError", "AssertionError", "FAIL",
                  "fatal", "panic", "undefined reference", "segmentation fault", "exception", "assertion")
                  for i in (2, 2, 3)]
        for profile, noise in (("auto", "Downloading pkg"), ("pytest", "t.py::test_1 PASSED"),
                               ("gcc", "[ 42%] Building foo"), ("modelsim", "# Loading work.tb"),
                               ("generic", "Fetching files")):
            with self.subTest(profile=profile):
                signals = exits + warnings + errors
                lines = [exits[0]] + [noise] * 20 + signals + [f"tick {i}" for i in range(20)] + [warnings[0]]
                text = "\n".join(lines)
                self.src.write_bytes(text.encode())
                api = opt.compress_log(text, profile=profile, process_exit_code=0)
                cli = self.cli("compress-log", "--file", self.src, "--profile", profile, "--exit-code", 0)
                self.assertEqual(json.loads(cli.stdout), api)
                self.assertIn("\n".join(signals), api["content"])
                self.assertEqual(api["content"].count("exit code: 0"), 3)
                self.assertIn("process_exit_code=0", api["content"].splitlines()[-1])
                self.assertEqual(api["evidence_status"], "INSUFFICIENT_EVIDENCE")
                summary = api["diagnostics_summary"]
                self.assertEqual(summary["exit_code_lines"], [1, *range(22, 22 + len(exits))])
                self.assertEqual(summary["critical_line_numbers"], [1, *range(22, 22 + len(signals)), len(lines)])
                self.assertEqual(summary["error_count"], len(errors))
                self.assertEqual(summary["warning_count"], len(warnings) + 1)
                self.assertEqual(summary["template_counts"], {"tick <N>": 20})

    def test_chained_tracebacks_and_nested_science(self):
        frames = [f'  File "f{i}.py", line {i}' for i in range(7)] + ["    run(1)"] * 8
        trace = ["Traceback (most recent call last):", *frames, "KeyError: 'x'", "",
                 "During handling of the above exception, another exception occurred:", "",
                 "Traceback (most recent call last):", *frames, "RuntimeError: stop", "",
                 "The above exception was the direct cause of the following exception:", "",
                 "Traceback (most recent call last):", *frames, "pkg.CustomFailure: stop"]
        repeated = [f"  term {i}  " for i in range(8)]
        science = ["@article{key,", "  title = {{A nested", *repeated, "  title}},", *repeated, "}",
                   r"\begin{align*}", r"\begin{split}", *repeated, r"\end{split}", *repeated, r"\end{align*}",
                   "$$", *repeated, "$$", r"\[", *repeated, r"\]"]
        for formula in (r"\frac{1}{2}", r"\sum_i", r"\int_0^1", "$x+2$", "doi:10.1/x", "https://doi.org/10.1/y"):
            science.extend([formula] * 5)
        noise = ["Downloading item"] * 25
        res = opt.compress_log("\n".join(noise + trace + noise + science + noise), head_lines=0, tail_lines=0)
        self.assertIn("\n".join(trace), res["content"])
        self.assertIn("\n".join(science), res["content"])
        self.assertGreaterEqual(res["dropped_lines"], 70)

    def test_cli_sidecar_hash_full_crlf_and_separate_exit_code(self):
        secret = "sk-proj-dummy1234567890"
        raw = ("exit status 42\r\n" + "Downloading package\r\n" * 80 + f"TOKEN={secret}\r\n")
        self.src.write_bytes(raw.encode())
        sidecar = self.root / "copy.log"
        for full in (False, True):
            with self.subTest(full=full):
                proc = self.cli("compress-log", "--file", self.src, "--exit-code", -9, "--raw-out", sidecar,
                                *(["--full"] if full else []))
                result = json.loads(proc.stdout)
                self.assertEqual(result, opt.compress_log(raw, raw_out=sidecar, full=full, process_exit_code=-9))
                self.assertEqual(result["process_exit_code"], -9)
                self.assertEqual(result["evidence_status"], "FULL_LOSSLESS" if full else "COMPLETE_WITH_REDACTED_RAW")
                self.assertEqual(result["raw_out_sha256"], digest(sidecar.read_bytes()))
                self.assertNotIn(secret, proc.stderr + proc.stdout + sidecar.read_text(encoding="utf-8"))
                self.assertEqual(sidecar.read_bytes(), raw.replace(secret, "[REDACTED_API_KEY]").encode())
                if full:
                    self.assertEqual(result["content"].encode(), sidecar.read_bytes())
        simple = opt.compress_log("exit code 17")
        self.assertIsNone(simple["process_exit_code"])
        self.assertEqual(simple["evidence_status"], "COMPLETE_NO_LINES_DROPPED")

    def test_quoted_and_colored_credentials_and_pem_line_numbers(self):
        text = ("password='hidden phrase, with spaces'\n"
                "\x1b[31mAPI_KEY\x1b[0m=hidden_colored_key\n"
                "-----BEGIN PRIVATE KEY-----\nhidden_body\n-----END PRIVATE KEY-----\n"
                "\x1b[32mRuntimeWarning: giữ nguyên\x1b[0m\nrc=2\n")
        raw = self.root / "safe.log"
        res = opt.compress_log(text, raw_out=raw, full=True)
        self.assertNotIn("hidden", json.dumps(res))
        self.assertNotIn("phrase", raw.read_text(encoding="utf-8"))
        self.assertIn("\x1b[32mRuntimeWarning: giữ nguyên\x1b[0m", res["content"])
        self.assertEqual(res["diagnostics_summary"]["critical_line_numbers"], [6, 7])
        self.assertEqual(res["diagnostics_summary"]["exit_code_lines"], [7])

    def test_failed_or_unverified_raw_output(self):
        for failure in (OSError("private detail"), b"partial"):
            with self.subTest(failure=failure), patch.object(Path, "read_bytes", side_effect=[failure]):
                result = opt.compress_log("Downloading pkg\n" * 80, raw_out=self.root / "out.log")
                self.assertEqual(result["evidence_status"], "INSUFFICIENT_EVIDENCE")
                self.assertNotIn("raw_out_sha256", result)
                self.assertNotIn("private detail", json.dumps(result))

    def test_cli_sessions_paths_raw_bounds_and_canaries(self):
        other = self.root / "other" / self.src.name
        other.parent.mkdir()
        other.write_bytes(b"another project")
        markers = ["HEAD_canary_123", "MIDDLE_canary_456", "TAIL_canary_789", "password=demo_value_123"]
        rows = [f"row {i}" for i in range(160)]
        rows[0], rows[80], rows[-1], rows[90] = markers
        self.src.write_bytes(("\n".join(rows) + "\n").encode())
        first = self.read_cli(self.src, "--start", 2, "--end", 4)
        self.assertEqual(json.loads(first.stdout)["content"], "2: row 1\n3: row 2\n4: row 3")
        self.assertEqual(json.loads(self.read_cli(other).stdout)["status"], "FIRST_READ")
        # Policy change (V5.0-RC3 Hardening CG-01):
        # read-guard --raw now applies strict redaction by default in BOTH JSON and compact formats.
        # Unredacted local source requires explicit --raw-source opt-in.
        raw = self.read_cli(self.src, "--raw")
        raw_json = json.loads(raw.stdout)
        self.assertEqual(raw_json["status"], "RAW_BYPASS")
        self.assertEqual(raw_json["redaction_mode"], "strict")
        self.assertNotIn("demo_value_123", raw.stdout)
        self.assertIn("[REDACTED_SECRET]", raw.stdout)
        raw_unredacted = self.read_cli(self.src, "--raw", "--raw-source")
        self.assertEqual(json.loads(raw_unredacted.stdout)["redaction_mode"], "raw_source")
        rows[81] = "update in new session"
        self.src.write_bytes(("\n".join(rows) + "\n").encode())
        changed = self.read_cli(self.src)
        delta = json.loads(changed.stdout)
        self.assertEqual(delta["status"], "DELTA_CHANGED")
        self.assertEqual(delta["diff_mode"], "block_hash_refetch")
        self.assertTrue(delta["refetched_from_source"])
        self.assertIn("82: update in new session", delta["content"])
        self.assertNotIn(markers[0], delta["content"])
        self.assertNotIn(markers[2], delta["content"])
        self.assertEqual(json.loads(self.read_cli(other).stdout)["status"], "UNCHANGED_STUB")
        storage = self.ledger.read_text(encoding="utf-8")
        for marker in markers[:3]:
            self.assertIn(marker, raw.stdout)
        for marker in markers:
            self.assertIn(marker, raw_unredacted.stdout)
            self.assertNotIn(marker, storage + first.stderr + raw.stderr + raw_unredacted.stderr + changed.stderr)
        state = json.loads(storage)
        self.assertEqual(state["schema_version"], 2)
        self.assertEqual(set(state["files"]), {opt.normalize_path(p) for p in (self.src, other)})
        entry = state["files"][opt.normalize_path(self.src)]
        self.assertEqual(set(entry), {"bytes", "total_lines", "sha256", "block_size", "block_hashes"})
        self.assertEqual(entry["sha256"], digest(self.src.read_bytes()))
        self.assertEqual(entry["block_hashes"][5], {"start": 81, "end": 96,
                         "sha256": digest(("\n".join(rows[80:96]) + "\n").encode())})

    def test_edits_append_delete_and_explicit_range(self):
        rows = [f"value {i}" for i in range(160)]

        def read(**opts):
            self.src.write_bytes(("\n".join(rows) + "\n").encode())
            return opt.read_guard(self.src, ledger_path=self.ledger, **opts)

        read()
        rows[25] = "edit one"
        rows[134] = "edit two"
        r = read()
        self.assertEqual(r["returned_ranges"], [[15, 34], [127, 146]])
        self.assertIn("26: edit one", r["content"])
        self.assertIn("135: edit two", r["content"])
        rows.extend(["added"] * 16)
        self.assertIn("176: added", read()["content"])
        del rows[-16:]
        deleted = read()
        self.assertEqual(deleted["previous_total_lines"], 176)
        self.assertEqual(deleted["total_lines"], 160)
        self.assertIn("160: value 159", deleted["content"])
        self.assertNotIn("added", deleted["content"])
        rows[0] = "out of scope"
        self.assertEqual(read(start=5, end=6)["content"], "5: value 4\n6: value 5")

    def test_bounded_fallback_for_missing_blocks_and_shift(self):
        rows = [f"line {i}" for i in range(200)]
        self.src.write_bytes("\n".join(rows).encode())
        self.ledger.write_text(json.dumps({"files": {opt.normalize_path(self.src): {"sha256": "0" * 64}}}))
        for i in range(2):
            r = opt.read_guard(self.src, ledger_path=self.ledger, max_lines=8)
            self.assertEqual(r["status"], "DELTA_CHANGED")
            self.assertEqual(r["diff_mode"], "fallback_bounded_reread")
            self.assertTrue(r["refetched_from_source"])
            self.assertEqual(len(r["content"].splitlines()), 8)
            rows.insert(0, "shift")
            self.src.write_bytes("\n".join(rows).encode())

    def test_shift_fallback_starts_near_first_changed_block(self):
        rows = [f"data {i}" for i in range(1000)]
        self.src.write_bytes("\n".join(rows).encode())
        opt.read_guard(self.src, ledger_path=self.ledger)
        rows.insert(300, "new shifted row")
        self.src.write_bytes("\n".join(rows).encode())
        changed = opt.read_guard(self.src, ledger_path=self.ledger, max_lines=32)
        self.assertEqual(changed["diff_mode"], "fallback_bounded_reread")
        self.assertIn("301: new shifted row", changed["content"])
        self.assertLessEqual(len(changed["content"].splitlines()), 32)

    def test_legacy_other_entries_never_echoed_or_modified(self):
        self.src.write_bytes(b"current source")
        marker = "NEVER_PRINT_THIS_991"
        before = json.dumps({"files": {"other": {"snapshot_lines": [marker]}, "empty": {"snapshot_lines": None},
                            opt.normalize_path(self.src): {"sha256": digest(self.src.read_bytes())}}}).encode()
        self.ledger.write_bytes(before)
        for flags in ([], ["--raw"], ["--start", 1, "--end", 1]):
            proc = self.read_cli(self.src, *flags)
            result = json.loads(proc.stdout)
            self.assertIn("current source", result["content"])
            self.assertTrue(result["legacy_snapshot_detected"])
            self.assertEqual(result["legacy_snapshot_entries"], 2)
            self.assertEqual(result["legacy_ledger_path"], f"<external>/{self.ledger.name}")
            self.assertEqual(result["legacy_remediation"], "Legacy ledger contains plaintext snapshot_lines and was left untouched. Inspect/remove manually or pass a new --ledger path.")
            self.assertIn(f"<external>/{self.ledger.name}", proc.stderr)
            self.assertNotIn(marker, proc.stderr + proc.stdout)
            self.assertEqual(self.ledger.read_bytes(), before)
        # Explicit --path-mode absolute keeps full path compatibility for local callers
        proc_abs = self.read_cli(self.src, "--path-mode", "absolute")
        self.assertEqual(json.loads(proc_abs.stdout)["legacy_ledger_path"], str(self.ledger))
        self.assertIn(str(self.ledger), proc_abs.stderr)

    def test_failed_replace_leaves_no_temp_or_plaintext(self):
        self.src.write_bytes(b"CANARY_HEAD\npassword=private_test_string\nCANARY_TAIL")
        self.ledger.write_bytes(b"{}")
        output = io.StringIO()

        def fail_replace(tmp, target):
            self.assertNotIn("CANARY", Path(tmp).read_text())
            self.assertNotIn("private_test_string", Path(tmp).read_text())
            raise OSError("simulated")

        with redirect_stderr(output), redirect_stdout(output), patch.object(opt.os, "replace", fail_replace):
            with self.assertRaises(OSError):
                opt.read_guard(self.src, raw=True, ledger_path=self.ledger)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(self.ledger.read_bytes(), b"{}")
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_handoff_masks_all_fields_in_both_formats(self):
        value = "sk-proj-example987654321"
        payload = {"task_id": value, "status": "token=private_status", "blockers": ["SECRET=private_blocker"],
                   "next_action": "password=private_next", "artifacts": [{"path": value, "sha256": value}],
                   "checks": [{"cmd": "Bearer private_cmd", "summary": "api_key=private_summary", "exit_code": 1}]}
        self.src.write_text(json.dumps(payload), encoding="utf-8")
        for fmt in ("json", "md"):
            proc = self.cli("handoff-pack", "--input", self.src, "--format", fmt)
            self.assertEqual(proc.stdout.rstrip(), opt.handoff_pack(payload, out_format=fmt))
            self.assertNotIn("private_", proc.stdout + proc.stderr)
            self.assertNotIn("sk-proj-example", proc.stdout + proc.stderr)
            self.assertIn("[REDACTED", proc.stdout)


if __name__ == "__main__":
    unittest.main()
