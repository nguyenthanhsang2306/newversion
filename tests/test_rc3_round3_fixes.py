"""Round 3 Codex review regression tests (R3-01..R3-04, R3-06..R3-08, privacy regex)."""
from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
TBG_PROTOCOLS = ROOT / "skills" / "token-budget-guard" / "references" / "token-optimization-protocols.md"
DOCX_SCRIPTS = ROOT / "skills" / "docx" / "scripts"
TESTS_DIR = ROOT / "tests"
ENGINE = ROOT / "tools" / "use-skills.ps1"
MENU = ROOT / "tools" / "use-skills-menu.ps1"
MANIFEST = ROOT / "manifests" / "skills-manifest.json"
SKILLS = ROOT / "skills"

with patch.object(sys, "path", [str(TBG_SCRIPTS), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
    import context_opt as opt  # noqa: E402

with patch.object(sys, "path", [str(DOCX_SCRIPTS), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
    import accept_changes as ac  # noqa: E402


def run_ps(cmd_args: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    if sys.platform == "win32":
        ps_exe = "powershell.exe"
    else:
        ps_exe = shutil.which("pwsh")
        if not ps_exe:
            raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable on non-Windows host")
    return subprocess.run(
        [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _ps_quote(val: str) -> str:
    return "'" + val.replace("'", "''") + "'"


def _make_docx_bytes(document_xml: str, extra_parts: dict[str, str] | None = None) -> bytes:
    import io

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            "</Types>",
        )
        zf.writestr("word/document.xml", document_xml)
        for name, content in (extra_parts or {}).items():
            zf.writestr(name, content)
    return buf.getvalue()


CLEAN_DOC_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:r><w:t>Hello accepted text</w:t></w:r></w:p></w:body>"
    "</w:document>"
)

TRACKED_INS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:ins w:id=\"1\" w:author=\"A\"><w:r><w:t>Inserted</w:t></w:r></w:ins></w:p></w:body>"
    "</w:document>"
)

TRACKED_DEL_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:del w:id=\"2\" w:author=\"A\"><w:r><w:delText>Deleted</w:delText></w:r></w:del></w:p></w:body>"
    "</w:document>"
)

TRACKED_RPR_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:r><w:rPr><w:b/><w:rPrChange w:id=\"3\" w:author=\"A\"><w:rPr/></w:rPrChange></w:rPr>"
    "<w:t>Formatted</w:t></w:r></w:p></w:body></w:document>"
)

HEADER_INS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:p><w:ins w:id="4" w:author="A"><w:r><w:t>Header edit</w:t></w:r></w:ins></w:p>'
    "</w:hdr>"
)


class TestR301MenuAndPathValidation(unittest.TestCase):
    def test_r3_01_menu_aborts_when_preview_writes_output_before_throwing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            proj = root / "proj"
            (proj / ".agents").mkdir(parents=True)
            (proj / ".agents" / "installed-skills.json").write_text(
                json.dumps(
                    {
                        "schema_version": "5.0.0",
                        "project_path": str(proj),
                        "agent_target": "shared-agents",
                        "installed_at": "2026-12-23T00:00:00Z",
                        "managed_skills": [
                            {
                                "skill_name": "first-principles-tutor",
                                "version": "4.1.0",
                                "implementation_version": "4.1.0",
                                "release_version": "V5.0-RC3",
                                "tier": "explicit",
                                "tree_sha256": "a" * 64,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            marker = root / "write_called.txt"
            fake_engine = root / "fake_engine.ps1"
            fake_engine.write_text(
                "param([switch]$Preview,[switch]$Backup,[string]$Target,[string]$Preset,"
                "[string[]]$Skill,[string[]]$Remove,[string]$Agent,[string]$ManifestPath,[string]$SkillsRoot)\n"
                'if ($Preview) { Write-Output "PREVIEW $Target (no changes)"; throw "MOCK preview error after output" }\n'
                f"Set-Content -LiteralPath {_ps_quote(str(marker))} -Value 'MUTATED'\n",
                encoding="utf-8",
            )
            inputs = [
                # Option 5: install skill -> target -> agent 1 -> skill 1 -> confirm 'y' if prompted
                "5", str(proj), "1", "1", "y",
                # Option 6: install preset -> target -> agent 1 -> preset 1 -> n/n/n -> confirm 'y' if prompted
                "6", str(proj), "1", "1", "n", "n", "n", "y",
                # Option 9: remove -> target -> skill name -> confirm 'y' if prompted
                "9", str(proj), "first-principles-tutor", "y",
                # Option 10 -> 1: backup -> target -> sub 1 -> confirm 'y' if prompted
                "10", str(proj), "1", "y",
                "0",
            ]
            ps_inputs = "@(" + ",".join(_ps_quote(x) for x in inputs) + ")"
            script = (
                f"& {_ps_quote(str(MENU))} -EnginePath {_ps_quote(str(fake_engine))} "
                f"-ManifestPath {_ps_quote(str(MANIFEST))} -SkillsRoot {_ps_quote(str(SKILLS))} "
                f"-ScriptedInputs {ps_inputs}"
            )
            proc = run_ps(["-Command", script])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(marker.exists(), "Menu invoked mutating command after preview printed output and threw!")
            self.assertEqual(proc.stdout.count("Xem trước thất bại"), 3, proc.stdout)
            self.assertEqual(proc.stdout.count("Xem trước backup thất bại"), 1, proc.stdout)

            # Real engine check: unmanaged existing skill causes preview to print PREVIEW ... then throw CONFLICT
            real_proj = root / "real_proj"
            unmanaged = real_proj / ".agents" / "skills" / "software-engineering-workflow" / "SKILL.md"
            unmanaged.parent.mkdir(parents=True)
            unmanaged.write_text("USER_CUSTOM_SKILL", encoding="utf-8")
            real_inputs = ["6", str(real_proj), "1", "software-engineering", "n", "n", "n", "y", "0"]
            real_ps_inputs = "@(" + ",".join(_ps_quote(x) for x in real_inputs) + ")"
            real_script = (
                f"& {_ps_quote(str(MENU))} -EnginePath {_ps_quote(str(ENGINE))} "
                f"-ManifestPath {_ps_quote(str(MANIFEST))} -SkillsRoot {_ps_quote(str(SKILLS))} "
                f"-ScriptedInputs {real_ps_inputs}"
            )
            p_real = run_ps(["-Command", real_script])
            self.assertEqual(p_real.returncode, 0, p_real.stdout + p_real.stderr)
            self.assertIn("Xem trước thất bại", p_real.stdout)
            self.assertEqual(unmanaged.read_text(encoding="utf-8"), "USER_CUSTOM_SKILL")

    def test_r3_01_menu_rejects_drive_relative_root_relative_and_bare_root_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            marker = root / "engine_called.txt"
            fake_engine = root / "fake_engine.ps1"
            fake_engine.write_text(
                "param([switch]$Preview,[string]$Target,[string[]]$Skill,[string]$Agent,[string]$ManifestPath,[string]$SkillsRoot)\n"
                f"Add-Content -LiteralPath {_ps_quote(str(marker))} -Value $Target\n",
                encoding="utf-8",
            )
            bad_paths = [
                "D:project",
                r"\project",
                "/",
                "relative-project",
            ]
            if sys.platform == "win32":
                bad_paths.extend(["/project", "D:\\", r"\\?\D:\proj"])
            inputs: list[str] = []
            for bp in bad_paths:
                inputs.extend(["5", bp])
            inputs.append("0")
            ps_inputs = "@(" + ",".join(_ps_quote(x) for x in inputs) + ")"
            script = (
                f"& {_ps_quote(str(MENU))} -EnginePath {_ps_quote(str(fake_engine))} "
                f"-ManifestPath {_ps_quote(str(MANIFEST))} -SkillsRoot {_ps_quote(str(SKILLS))} "
                f"-ScriptedInputs {ps_inputs}"
            )
            proc = run_ps(["-Command", script])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertFalse(
                marker.exists(),
                f"Invalid path reached engine: {marker.read_text(encoding='utf-8') if marker.exists() else ''}",
            )
            self.assertEqual(
                proc.stdout.count("Từ chối: phải nhập đường dẫn tuyệt đối đầy đủ"),
                len(bad_paths),
                proc.stdout,
            )


class TestR302R303R307ContextOpt(unittest.TestCase):
    def test_r3_02_rejects_nested_invalid_ledger_entries_in_read_guard_and_repo_delta(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            repo = root / "repo"
            repo.mkdir()
            src = repo / "app.py"
            src.write_bytes(b"print('ok')\n")
            abs_src = str(src)
            invalid_payloads = [
                ("nested_files_string", {"files": {"notes.txt": "CANARY"}}),
                ("nested_abs_files_string", {"files": {abs_src: "CANARY"}}),
                ("nested_files_extra_key", {"files": {abs_src: {"sha256": "0" * 64, "extra": "CANARY"}}}),
                ("v2_files_missing_blocks", {"schema_version": 2, "files": {abs_src: {"sha256": "0" * 64}}}),
                ("nested_repo_files_string", {"repo_files": {"notes.txt": "CANARY"}}),
                ("nested_repo_files_extra_key", {"repo_files": {"notes.txt": {"sha256": "0" * 64, "bytes": 1, "extra": "CANARY"}}}),
                ("nested_repo_files_traversal", {"repo_files": {"../escape.py": {"sha256": "0" * 64, "bytes": 1}}}),
                ("relative_repo_root", {"repo_root": "relative/repo"}),
                ("bool_schema_version", {"schema_version": True}),
            ]
            for label, payload in invalid_payloads:
                raw_bytes = json.dumps(payload).encode("utf-8")
                ledger_rg = root / f"rg_{label}.json"
                ledger_rd = root / f"rd_{label}.json"
                ledger_rg.write_bytes(raw_bytes)
                ledger_rd.write_bytes(raw_bytes)
                with self.subTest(cmd="read-guard", case=label):
                    with self.assertRaises(ValueError):
                        opt.read_guard(src, ledger_path=ledger_rg)
                    self.assertEqual(ledger_rg.read_bytes(), raw_bytes)
                with self.subTest(cmd="repo-delta", case=label):
                    with self.assertRaises(ValueError):
                        opt.repo_delta(repo, ledger_path=ledger_rd)
                    self.assertEqual(ledger_rd.read_bytes(), raw_bytes)

            # Valid combined ledger still round-trips cleanly
            combined = root / "combined.json"
            self.assertEqual(opt.read_guard(src, ledger_path=combined)["status"], "FIRST_READ")
            self.assertEqual(opt.repo_delta(repo, ledger_path=combined)["added"], ["app.py"])
            self.assertEqual(opt.read_guard(src, ledger_path=combined)["status"], "UNCHANGED_STUB")

    def test_r3_03_multiline_secret_over_4096_and_unclosed_quote_preserves_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()

            # Subtest A: multiline quoted secret > 4,096 chars
            body_a = "ok=1\npassword='FIRST_LINE\n" + ("A" * 5000) + "\nCANARY_OVER_4096'\nsafe=2\n"
            src_a = root / "a.log"
            raw_a = root / "a_raw.log"
            src_a.write_text(body_a, encoding="utf-8")
            with self.subTest(case="multiline_over_4096"):
                res_a = opt.compress_log(body_a, raw_out=raw_a)
                raw_a_txt = raw_a.read_text(encoding="utf-8")
                self.assertNotIn("CANARY_OVER_4096", res_a["content"])
                self.assertNotIn("A" * 100, res_a["content"])
                self.assertNotIn("CANARY_OVER_4096", raw_a_txt)
                self.assertNotIn("A" * 100, raw_a_txt)
                self.assertIn("safe=2", res_a["content"])
                self.assertEqual(len(raw_a_txt.splitlines()), len(body_a.splitlines()))

                rg_a = opt.read_guard(src_a, redact=True)
                self.assertNotIn("CANARY_OVER_4096", rg_a["content"])
                self.assertNotIn("A" * 100, rg_a["content"])
                self.assertIn("safe=2", rg_a["content"])

            # Subtest B: exact Round 3 diagnostic-swallowing repro tested separately in STRICT vs DIAGNOSTIC
            # Spec change (RC3 Final Security Patch R3-03):
            # - STRICT (default) masks ambiguous continuation text with [REDACTED_AMBIGUOUS_CONTENT]
            #   while retaining diagnostic classes, error_count, and exit_code_lines.
            # - DIAGNOSTIC (opt-in) retains verbatim ERROR: disk full / next='ok'.
            body_b = "password='incomplete\nERROR: disk full\nexit code: 1\nnext='ok'\n"
            src_b = root / "b.log"
            src_b.write_text(body_b, encoding="utf-8")
            with self.subTest(case="unclosed_quote_preserves_diagnostics"):
                res_bs = opt.compress_log(body_b)
                self.assertEqual(res_bs["redaction_mode"], "strict")
                self.assertNotIn("incomplete", res_bs["content"])
                self.assertNotIn("disk full", res_bs["content"])
                self.assertNotIn("next='ok'", res_bs["content"])
                self.assertIn("[REDACTED_SECRET]", res_bs["content"])
                self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", res_bs["content"])
                self.assertIn("exit code: 1", res_bs["content"])
                self.assertGreaterEqual(res_bs["diagnostics_summary"]["error_count"], 1)
                self.assertEqual(res_bs["diagnostics_summary"]["exit_code_lines"], [3])

                res_bd = opt.compress_log(body_b, redaction_mode="diagnostic")
                self.assertEqual(res_bd["redaction_mode"], "diagnostic")
                self.assertNotIn("incomplete", res_bd["content"])
                self.assertIn("[REDACTED_SECRET]", res_bd["content"])
                self.assertIn("ERROR: disk full", res_bd["content"])
                self.assertIn("exit code: 1", res_bd["content"])
                self.assertIn("next='ok'", res_bd["content"])
                self.assertGreaterEqual(res_bd["diagnostics_summary"]["error_count"], 1)
                self.assertEqual(res_bd["diagnostics_summary"]["exit_code_lines"], [3])

                noise = ["Downloading pkg"] * 30
                body_b_noisy = "\n".join(noise + body_b.splitlines() + noise) + "\n"
                res_bns = opt.compress_log(body_b_noisy, head_lines=0, tail_lines=0)
                self.assertNotIn("incomplete", res_bns["content"])
                self.assertNotIn("disk full", res_bns["content"])
                self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", res_bns["content"])
                self.assertIn("exit code: 1", res_bns["content"])
                res_bnd = opt.compress_log(body_b_noisy, head_lines=0, tail_lines=0, redaction_mode="diagnostic")
                self.assertNotIn("incomplete", res_bnd["content"])
                self.assertIn("ERROR: disk full", res_bnd["content"])
                self.assertIn("exit code: 1", res_bnd["content"])

                rg_bs = opt.read_guard(src_b, redact=True)
                self.assertNotIn("incomplete", rg_bs["content"])
                self.assertNotIn("disk full", rg_bs["content"])
                self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", rg_bs["content"])
                self.assertIn("exit code: 1", rg_bs["content"])
                rg_bd = opt.read_guard(src_b, redact=True, redaction_mode="diagnostic")
                self.assertNotIn("incomplete", rg_bd["content"])
                self.assertIn("ERROR: disk full", rg_bd["content"])
                self.assertIn("exit code: 1", rg_bd["content"])
                self.assertIn("next='ok'", rg_bd["content"])

            # Subtest C: triple-quoted multiline > 4,096 chars
            body_c = 'token="""LINE1\n' + ("B" * 5000) + '\nCANARY_TRIPLE"""\nsafe=3\n'
            with self.subTest(case="triple_quoted_over_4096"):
                res_c = opt.compress_log(body_c)
                self.assertNotIn("CANARY_TRIPLE", res_c["content"])
                self.assertNotIn("B" * 100, res_c["content"])
                self.assertIn("safe=3", res_c["content"])

            # Subtest D: contraction non-closing + fail-closed unclosed continuation
            body_d1 = "password='CANARY_UNCLOSED\nsafe=2\nit's done\n"
            with self.subTest(case="unclosed_quote_before_assignment_and_contraction"):
                # STRICT masks ambiguous lines after unclosed quote; DIAGNOSTIC preserves safe=2 / it's done.
                res_d1s = opt.compress_log(body_d1)
                self.assertNotIn("CANARY_UNCLOSED", res_d1s["content"])
                self.assertNotIn("safe=2", res_d1s["content"])
                self.assertNotIn("it's done", res_d1s["content"])
                self.assertIn("[REDACTED_AMBIGUOUS_CONTENT]", res_d1s["content"])
                res_d1d = opt.compress_log(body_d1, redaction_mode="diagnostic")
                self.assertNotIn("CANARY_UNCLOSED", res_d1d["content"])
                self.assertIn("safe=2", res_d1d["content"])
                self.assertIn("it's done", res_d1d["content"])

            body_d2 = "password='FIRST\nit's still secret\nCANARY_END'\nsafe=2\n"
            with self.subTest(case="contraction_inside_closed_multiline"):
                res_d2 = opt.compress_log(body_d2)
                self.assertNotIn("FIRST", res_d2["content"])
                self.assertNotIn("it's still secret", res_d2["content"])
                self.assertNotIn("CANARY_END", res_d2["content"])
                self.assertIn("safe=2", res_d2["content"])

            # Subtest E: ALL 5 Codex Round 4 unclosed multiline continuation counterexamples
            with self.subTest(case="r4_unclosed_multiline_lf"):
                body = "password='first\nSECOND_SECRET\nthird\n"
                masked, _ = opt.redact_secrets(body)
                self.assertNotIn("first", masked)
                self.assertNotIn("SECOND_SECRET", masked)
                self.assertNotIn("third", masked)
                self.assertEqual(len(masked.splitlines()), 3)

            with self.subTest(case="r4_unclosed_multiline_crlf"):
                body = "password='first\r\nSECOND_SECRET\r\nthird\r\n"
                masked, _ = opt.redact_secrets(body)
                self.assertNotIn("first", masked)
                self.assertNotIn("SECOND_SECRET", masked)
                self.assertNotIn("third", masked)
                self.assertNotIn("\n", masked.replace("\r\n", ""))
                self.assertEqual(len(masked.splitlines()), 3)

            with self.subTest(case="r4_unclosed_multiline_ansi"):
                body = "pass\x1b[31mword='first\nSECOND_SECRET\nthird\n"
                masked, _ = opt.redact_secrets(body)
                self.assertNotIn("first", masked)
                self.assertNotIn("SECOND_SECRET", masked)
                self.assertNotIn("third", masked)
                self.assertEqual(len(masked.splitlines()), 3)

            with self.subTest(case="r4_unclosed_multiline_trailing_backslash"):
                for sample in (
                    "password='first\\\nSECOND_SECRET\nthird\n",
                    "password='first\\\nk=SECOND_SECRET\n",
                ):
                    masked, _ = opt.redact_secrets(sample)
                    self.assertNotIn("first", masked)
                    self.assertNotIn("SECOND_SECRET", masked)
                    self.assertNotIn("third", masked)

            with self.subTest(case="r4_error_prefix_unclosed_multiline"):
                body = "ERROR: password='first\nMORE_SECRET\n"
                res = opt.compress_log(body)
                self.assertNotIn("first", res["content"])
                self.assertNotIn("MORE_SECRET", res["content"])
                self.assertIn("ERROR:", res["content"])
                self.assertGreaterEqual(res["diagnostics_summary"]["error_count"], 1)

            with self.subTest(case="r4_unclosed_multiline_stops_before_diagnostics"):
                body = "password='first\nSECOND_SECRET\nERROR: disk full\nexit code: 1\n"
                res_s = opt.compress_log(body)
                self.assertNotIn("first", res_s["content"])
                self.assertNotIn("SECOND_SECRET", res_s["content"])
                self.assertNotIn("disk full", res_s["content"])
                self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", res_s["content"])
                self.assertIn("exit code: 1", res_s["content"])
                self.assertGreaterEqual(res_s["diagnostics_summary"]["error_count"], 1)
                self.assertEqual(res_s["diagnostics_summary"]["exit_code_lines"], [4])

                res_d = opt.compress_log(body, redaction_mode="diagnostic")
                self.assertNotIn("first", res_d["content"])
                self.assertNotIn("SECOND_SECRET", res_d["content"])
                self.assertIn("ERROR: disk full", res_d["content"])
                self.assertIn("exit code: 1", res_d["content"])
                self.assertGreaterEqual(res_d["diagnostics_summary"]["error_count"], 1)
                self.assertEqual(res_d["diagnostics_summary"]["exit_code_lines"], [4])

    def test_r3_07_repo_delta_propagates_lstat_permission_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            repo = root / "proj"
            (repo / "sub").mkdir(parents=True)
            (repo / "a.py").write_text("a = 1\n", encoding="utf-8")
            target_file = repo / "b.py"
            target_file.write_text("b = 2\n", encoding="utf-8")
            (repo / "sub" / "c.py").write_text("c = 3\n", encoding="utf-8")
            ledger = root / "rd.json"

            first = opt.repo_delta(repo, ledger_path=ledger)
            self.assertEqual(first["added"], ["a.py", "b.py", "sub/c.py"])
            before = ledger.read_bytes()
            real_lstat = os.lstat

            for blocked in (target_file, repo / "sub"):
                def deny_target(path, *args, _blocked=blocked, **kwargs):
                    if Path(path) == _blocked:
                        raise PermissionError(f"Access denied: {path}")
                    return real_lstat(path, *args, **kwargs)

                with self.subTest(blocked=blocked.name):
                    with patch.object(opt.os, "lstat", side_effect=deny_target):
                        with self.assertRaises(PermissionError):
                            opt.repo_delta(repo, ledger_path=ledger)
                    self.assertEqual(ledger.read_bytes(), before)


class TestR303StrictAndDiagnosticModes(unittest.TestCase):
    def test_r3_03_closed_multiline_over_10kb_both_modes(self) -> None:
        cases = [
            ("single_10kb", "ok=1\npassword='HEAD_10K\n" + ("S" * 10500) + "\nTAIL_10K'\nsafe=2\n"),
            ("double_10kb", 'ok=1\napi_key="HEAD_10K\n' + ("D" * 10500) + '\nTAIL_10K"\nsafe=2\n'),
            ("triple_10kb", 'ok=1\ntoken="""HEAD_10K\n' + ("T" * 10500) + '\nTAIL_10K"""\nsafe=2\n'),
        ]
        for mode in ("strict", "diagnostic"):
            for label, body in cases:
                with self.subTest(mode=mode, case=label):
                    res = opt.compress_log(body, redaction_mode=mode)
                    self.assertNotIn("HEAD_10K", res["content"])
                    self.assertNotIn("TAIL_10K", res["content"])
                    self.assertNotIn(body[25:125], res["content"])
                    self.assertIn("ok=1", res["content"])
                    self.assertIn("safe=2", res["content"])

    def test_r3_03_strict_closes_all_round5_adversarial_counterexamples(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            script = TBG_SCRIPTS / "context_opt.py"
            adversarial = [
                ("r5_error_secret", "password='first\nERROR: SECOND_SECRET\n", ["first", "SECOND_SECRET"], ["ERROR: [REDACTED_AMBIGUOUS_CONTENT]"], 1),
                ("r5_key_colon_secret", "password='first\nkey: 'SECOND_SECRET'\n", ["first", "SECOND_SECRET"], ["[REDACTED_AMBIGUOUS_CONTENT]"], 0),
                ("r5_key_equals_secret", "password='first\nkey='SECOND_SECRET'\n", ["first", "SECOND_SECRET"], ["[REDACTED_AMBIGUOUS_CONTENT]"], 0),
                ("r5_crlf_error_secret", "password='first\r\nERROR: SECOND_SECRET\r\nkey: 'SECOND_SECRET'\r\nexit code: 1\r\n", ["first", "SECOND_SECRET"], ["ERROR: [REDACTED_AMBIGUOUS_CONTENT]", "exit code: 1"], 1),
                ("r5_ansi_error_secret", "pass\x1b[31mword='first\nERROR: SECOND_SECRET\nexit code: 1\n", ["first", "SECOND_SECRET"], ["ERROR: [REDACTED_AMBIGUOUS_CONTENT]", "exit code: 1"], 1),
                ("r5_mixed_diag_sensitive",
                 "password='first\n"
                 "KeyError: 'TOP_SECRET_KEY'\n"
                 "WARNING: SECRET_WARN\n"
                 "E (123) SECRET_TAG: SECRET_MSG\n"
                 "[ERR] SECRET_BRACKET\n"
                 "Lỗi: SECRET_VN\n"
                 "exit code: 1\n",
                 ["first", "TOP_SECRET_KEY", "SECRET_WARN", "SECRET_TAG", "SECRET_MSG", "SECRET_BRACKET", "SECRET_VN"],
                 [
                     "KeyError: [REDACTED_AMBIGUOUS_CONTENT]",
                     "WARNING: [REDACTED_AMBIGUOUS_CONTENT]",
                     "E (123) [REDACTED_AMBIGUOUS_CONTENT]:",
                     "[ERR] [REDACTED_AMBIGUOUS_CONTENT]",
                     "Lỗi: [REDACTED_AMBIGUOUS_CONTENT]",
                     "exit code: 1",
                 ],
                 4),
            ]
            for label, body, forbidden, required, min_errors in adversarial:
                src = root / f"{label}.log"
                raw_out = root / f"{label}_raw.log"
                ledger = root / f"{label}_rg.json"
                src.write_bytes(body.encode("utf-8"))
                with self.subTest(case=label):
                    # 1. redact_secrets (default strict)
                    masked, _ = opt.redact_secrets(body)
                    for bad in forbidden:
                        self.assertNotIn(bad, masked)
                    for req in required:
                        self.assertIn(req, masked)
                    if "crlf" in label:
                        self.assertNotIn("\n", masked.replace("\r\n", ""))
                    self.assertEqual(len(masked.splitlines()), len(body.splitlines()))

                    # 2. compress_log (default, full, raw_out, compact CLI)
                    res = opt.compress_log(body, raw_out=raw_out)
                    res_full = opt.compress_log(body, full=True)
                    raw_txt = raw_out.read_text(encoding="utf-8")
                    self.assertEqual(res["redaction_mode"], "strict")
                    self.assertGreaterEqual(res["diagnostics_summary"]["error_count"], min_errors)
                    if "exit code: 1" in required:
                        self.assertTrue(res["diagnostics_summary"]["exit_code_lines"])
                    for out_txt in (res["content"], res_full["content"], raw_txt):
                        for bad in forbidden:
                            self.assertNotIn(bad, out_txt)
                        for req in required:
                            self.assertIn(req, out_txt)

                    # 3. read_guard (redact=True) & hash-only ledger
                    rg = opt.read_guard(src, ledger_path=ledger, redact=True)
                    for bad in forbidden:
                        self.assertNotIn(bad, rg["content"])
                        self.assertNotIn(bad, ledger.read_text(encoding="utf-8"))
                    for req in required:
                        self.assertIn(req, rg["content"])

                    # 4. handoff_pack (md & compact)
                    hp_md = opt.handoff_pack({"task_id": "T-R5", "status": "FAIL", "checks": [{"cmd": "c", "exit_code": 1, "summary": body}]}, out_format="md")
                    hp_cmp = opt.handoff_pack({"task_id": "T-R5", "status": "FAIL", "checks": [{"cmd": "c", "exit_code": 1, "summary": body}]}, out_format="compact")
                    for bad in forbidden:
                        self.assertNotIn(bad, hp_md)
                        self.assertNotIn(bad, hp_cmp)

                    # 5. CLI default (strict)
                    proc = subprocess.run(
                        [sys.executable, "-B", str(script), "compress-log", "--file", str(src), "--format", "compact"],
                        capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertNotIn("redaction_mode=diagnostic", proc.stdout.splitlines()[0])
                    for bad in forbidden:
                        self.assertNotIn(bad, proc.stdout)
                    for req in required:
                        self.assertIn(req, proc.stdout)

            # inspect_symbols(..., compact=True) strict masking
            sym_src = root / "sym_unclosed.txt"
            sym_src.write_text("function demo() {\n  password='first\n  ERROR: SYM_SECRET\n}\n", encoding="utf-8")
            sym_res = opt.inspect_symbols(sym_src, symbol_name="demo", compact=True)
            self.assertNotIn("first", sym_res["content"])
            self.assertNotIn("SYM_SECRET", sym_res["content"])
            self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", sym_res["content"])

    def test_r3_03_mode_contracts_invalid_rejected_and_diagnostic_opt_in_ledger_safe(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            script = TBG_SCRIPTS / "context_opt.py"
            src = root / "diag.log"
            ledger = root / "rg.json"
            body = "password='incomplete\nERROR: disk full\nexit code: 1\nnext='ok'\n"
            src.write_text(body, encoding="utf-8")

            # Invalid mode fails closed in API & CLI
            for fn in (
                lambda: opt.redact_secrets(body, redaction_mode="unsafe"),
                lambda: opt.compress_log(body, redaction_mode="unsafe"),
                lambda: opt.read_guard(src, redact=True, redaction_mode="unsafe"),
                lambda: opt.inspect_symbols(src, redaction_mode="unsafe"),
                lambda: opt.handoff_pack({"task_id": "X"}, redaction_mode="unsafe"),
            ):
                with self.assertRaises(ValueError):
                    fn()
            p_bad = subprocess.run(
                [sys.executable, "-B", str(script), "compress-log", "--file", str(src), "--redaction-mode", "unsafe"],
                capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
            )
            self.assertNotEqual(p_bad.returncode, 0)

            # Explicit CLI --redaction-mode diagnostic preserves error detail, labels header, and keeps ledger hash-only
            p_diag = subprocess.run(
                [sys.executable, "-B", str(script), "compress-log", "--file", str(src), "--format", "compact", "--redaction-mode", "diagnostic"],
                capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
            )
            self.assertEqual(p_diag.returncode, 0, p_diag.stderr)
            self.assertIn("redaction_mode=diagnostic", p_diag.stdout.splitlines()[0])
            self.assertNotIn("incomplete", p_diag.stdout)
            self.assertIn("ERROR: disk full", p_diag.stdout)
            self.assertIn("next='ok'", p_diag.stdout)

            p_rg_diag = subprocess.run(
                [sys.executable, "-B", str(script), "read-guard", "--file", str(src), "--ledger", str(ledger), "--format", "compact", "--redaction-mode", "diagnostic"],
                capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
            )
            self.assertEqual(p_rg_diag.returncode, 0, p_rg_diag.stderr)
            self.assertNotIn("incomplete", p_rg_diag.stdout)
            self.assertIn("ERROR: disk full", p_rg_diag.stdout)
            led_txt = ledger.read_text(encoding="utf-8")
            for forbidden in ("incomplete", "disk full", "password", "snapshot_lines"):
                self.assertNotIn(forbidden, led_txt)

            # Default CLI strict never auto-switches to diagnostic
            p_def = subprocess.run(
                [sys.executable, "-B", str(script), "compress-log", "--file", str(src), "--format", "compact"],
                capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
            )
            self.assertEqual(p_def.returncode, 0, p_def.stderr)
            self.assertNotIn("disk full", p_def.stdout)
            self.assertNotIn("next='ok'", p_def.stdout)
            self.assertIn("ERROR: [REDACTED_AMBIGUOUS_CONTENT]", p_def.stdout)
            self.assertIn("exit code: 1", p_def.stdout)


class TestR304DocxPostconditions(unittest.TestCase):
    def test_r3_04_docx_accept_changes_verifies_output_postconditions(self) -> None:
        sentinel = b"existing_clean_docx_sentinel"
        tracked_bytes = _make_docx_bytes(TRACKED_INS_XML)
        clean_bytes = _make_docx_bytes(CLEAN_DOC_XML)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            src_tracked = root / "tracked.docx"
            src_clean = root / "clean_in.docx"
            output = root / "out.docx"
            src_tracked.write_bytes(tracked_bytes)
            src_clean.write_bytes(clean_bytes)

            def run_case(src: Path, action):
                output.write_bytes(sentinel)

                def fake_soffice(cmd, **kwargs):
                    if "--terminate_after_init" not in cmd:
                        action(Path(cmd[-1]))
                    return subprocess.CompletedProcess(cmd, 0, "", "")

                with patch.object(ac, "get_soffice_env", return_value={"TEST": "1"}):
                    with patch.object(ac.subprocess, "run", side_effect=fake_soffice):
                        _, msg = ac.accept_changes(str(src), str(output))
                self.assertEqual(list(root.glob(".lo_accept_tmp_*.docx")), [])
                return msg

            # No-op soffice (exits 0, leaves staged_path untouched) on tracked AND clean input
            for label, src in (("noop_tracked", src_tracked), ("noop_clean", src_clean)):
                with self.subTest(case=label):
                    msg = run_case(src, lambda _p: None)
                    self.assertTrue(msg.startswith("Error:"), msg)
                    self.assertEqual(output.read_bytes(), sentinel)

            # Unaccepted tracked changes remaining
            bad_xml_cases = [
                ("remaining_ins", _make_docx_bytes(TRACKED_INS_XML)),
                ("remaining_del", _make_docx_bytes(TRACKED_DEL_XML)),
                ("remaining_rprchange", _make_docx_bytes(TRACKED_RPR_XML)),
                ("remaining_header_ins", _make_docx_bytes(CLEAN_DOC_XML, {"word/header1.xml": HEADER_INS_XML})),
                ("non_zip", b"not a zip archive at all"),
                ("missing_document_xml", b""),
                ("malformed_xml", _make_docx_bytes("<w:document><unclosed>")),
            ]
            for label, payload in bad_xml_cases:
                with self.subTest(case=label):
                    if label == "missing_document_xml":
                        import io

                        buf = io.BytesIO()
                        with zipfile.ZipFile(buf, "w") as zf:
                            zf.writestr("word/styles.xml", "<w:styles/>")
                        payload = buf.getvalue()
                    msg = run_case(src_tracked, lambda p, b=payload: p.write_bytes(b))
                    self.assertTrue(msg.startswith("Error:"), msg)
                    self.assertEqual(output.read_bytes(), sentinel)

            # Valid clean DOCX written by soffice
            with self.subTest(case="valid_clean_docx"):
                msg = run_case(src_tracked, lambda p: p.write_bytes(clean_bytes))
                self.assertTrue(msg.startswith("Successfully accepted"), msg)
                self.assertEqual(output.read_bytes(), clean_bytes)


class TestR306InstallerVersionsAndSafetyDeps(unittest.TestCase):
    def test_r3_06_verify_strict_versions_and_recomputed_safety_deps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            proj_ver = root / "proj_ver"
            p_inst = run_ps(
                [
                    "-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                    "-Skill", "first-principles-tutor", "-Target", str(proj_ver), "-SkipGitExclude",
                ]
            )
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)
            p_ok = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS), "-Verify", "-Target", str(proj_ver)]
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout + p_ok.stderr)

            ledger_path = proj_ver / ".agents" / "installed-skills.json"
            base_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))

            tampers = [
                ("missing_impl_ver", lambda d: d["managed_skills"][0].pop("implementation_version", None)),
                ("wrong_release_ver", lambda d: d["managed_skills"][0].__setitem__("release_version", "V4.1")),
                ("missing_release_ver", lambda d: d["managed_skills"][0].pop("release_version", None)),
            ]
            for label, mut in tampers:
                with self.subTest(tamper=label):
                    bad = json.loads(json.dumps(base_ledger))
                    mut(bad)
                    ledger_path.write_text(json.dumps(bad), encoding="utf-8")
                    p_bad = run_ps(
                        ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS), "-Verify", "-Target", str(proj_ver)]
                    )
                    self.assertNotEqual(p_bad.returncode, 0, f"-Verify unexpectedly passed for {label}")

            # Explicit skill + preset install, then remove preset & guard WITHOUT -Force
            proj_mix = root / "proj_mix"
            for args in (
                ["-Skill", "first-principles-tutor"],
                ["-Preset", "software-engineering"],
            ):
                p = run_ps(
                    ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                     *args, "-Target", str(proj_mix), "-SkipGitExclude"]
                )
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

            p_rem = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                 "-Remove", "software-engineering-workflow,token-budget-guard", "-Target", str(proj_mix), "-SkipGitExclude"]
            )
            self.assertEqual(p_rem.returncode, 0, p_rem.stdout + p_rem.stderr)
            mix_ledger = json.loads((proj_mix / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertEqual(mix_ledger["required_safety_deps"], [])
            self.assertEqual([r["skill_name"] for r in mix_ledger["managed_skills"]], ["first-principles-tutor"])
            p_mix_ver = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS), "-Verify", "-Target", str(proj_mix)]
            )
            self.assertEqual(p_mix_ver.returncode, 0, p_mix_ver.stdout + p_mix_ver.stderr)

            # F-09 invariant preserved: force-removing ONLY token-budget-guard leaves required_safety_deps intact and fails -Verify
            proj_f09 = root / "proj_f09"
            p_f1 = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                 "-Preset", "software-engineering", "-Target", str(proj_f09), "-SkipGitExclude"]
            )
            self.assertEqual(p_f1.returncode, 0, p_f1.stdout + p_f1.stderr)
            p_f2 = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                 "-Remove", "token-budget-guard", "-Force", "-Target", str(proj_f09), "-SkipGitExclude"]
            )
            self.assertEqual(p_f2.returncode, 0, p_f2.stdout + p_f2.stderr)
            f09_ledger = json.loads((proj_f09 / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertIn("token-budget-guard", f09_ledger["required_safety_deps"])
            p_f3 = run_ps(
                ["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS), "-Verify", "-Target", str(proj_f09)]
            )
            self.assertNotEqual(p_f3.returncode, 0, "F-09 invariant broken: -Verify passed without required token-budget-guard")


class TestR308AndPrivacyRegex(unittest.TestCase):
    def test_r3_08_protocols_and_or_matches_recommend_mode(self) -> None:
        self.assertEqual(opt.recommend_mode(task_kind="symbols", lines=50, bytes_size=1600)["mode"], "COMPACT")
        self.assertEqual(opt.recommend_mode(task_kind="symbols", lines=10, bytes_size=2330)["mode"], "COMPACT")
        self.assertEqual(opt.recommend_mode(task_kind="symbols", lines=50, bytes_size=1497)["mode"], "DIRECT")
        self.assertEqual(opt.recommend_mode(task_kind="log", lines=10, bytes_size=2293)["mode"], "COMPRESSED")
        self.assertEqual(opt.recommend_mode(task_kind="log", lines=50, bytes_size=1808)["mode"], "DIRECT")
        self.assertEqual(
            opt.recommend_mode(task_kind="read", lines=10, bytes_size=2330, repeat_count=2, has_ledger=True)["mode"],
            "INCREMENTAL",
        )
        txt = TBG_PROTOCOLS.read_text(encoding="utf-8")
        self.assertNotIn("`>= 50` lines AND `>= 2,330 B`", txt)
        self.assertNotIn("`>= 50` lines AND `>= 2,293 B`", txt)
        self.assertIn("OR", txt)
        self.assertIn("AND", txt)

    def test_privacy_regex_generic_and_no_self_exclusion(self) -> None:
        integrity_path = TESTS_DIR / "test_release_integrity.py"
        src = integrity_path.read_text(encoding="utf-8")
        self.assertNotIn('if rel == "tests/test_release_integrity.py"', src)
        with patch.object(sys, "path", [str(TESTS_DIR), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
            mod = importlib.import_module("test_release_integrity")
            importlib.reload(mod)
        self.assertTrue(hasattr(mod, "BANNED_PATTERNS"), "Missing exported BANNED_PATTERNS")
        patterns = mod.BANNED_PATTERNS

        must_match = [
            "C:\\" + "Users\\AliceExample\\proj\\a.txt",
            "/" + "Users/alice/proj",
            "/" + "home/alice/proj",
            "C:\\" + "Users" + "\\ALICE~1\\Temp",
            "_" + "v5_workspace/foo",
        ]
        for sample in must_match:
            with self.subTest(must_match=sample):
                self.assertTrue(any(p.search(sample) for p in patterns), f"Pattern missed: {sample}")

        must_allow = [
            "C:\\Users\\...\\",
            "<USER~1>",
        ]
        for sample in must_allow:
            with self.subTest(must_allow=sample):
                self.assertFalse(any(p.search(sample) for p in patterns), f"Pattern falsely matched: {sample}")


if __name__ == "__main__":
    unittest.main()
