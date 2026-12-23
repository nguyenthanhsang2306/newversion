"""Hardening regression tests for ChatGPT independent review findings (CG-01..CG-04) & Phase 2-4 matrix.

Covers:
- CG-01: JSON strict/diagnostic redaction parity across read-guard, symbols, compress-log, handoff-pack
         plus explicit --raw-source opt-in and contradiction rejection.
- CG-02: Privacy-safe --path-mode (relative default, basename, absolute) across all subcommands.
- Full Phase 2 matrix: LF/CRLF, Unicode/Vietnamese, multiline & unclosed quotes, secrets > 4,096 chars,
         synthetic research (LaTeX/DOI/BibTeX), compiler/pytest/ModelSim logs, zero network calls.
- CG-03: CommonMark-compliant Markdown link parser + Windows dot-path normalization guard.
- CG-04: Workspace isolation scopes (standalone_release strict vs dev_workspace vs installed_project).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TBG_SCRIPTS = ROOT / "skills" / "token-budget-guard" / "scripts"
CONTEXT_OPT = TBG_SCRIPTS / "context_opt.py"
TESTS_DIR = ROOT / "tests"

with patch.object(sys, "path", [str(TBG_SCRIPTS), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
    import context_opt as opt  # noqa: E402

with patch.object(sys, "path", [str(TESTS_DIR), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
    import test_release_integrity as tri  # noqa: E402


def run_opt(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(CONTEXT_OPT), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=25,
        check=False,
    )


class TestCG01StrictJsonRedaction(unittest.TestCase):
    def test_read_guard_and_symbols_strict_json_redact_secret_marker(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            demo = root / "demo.py"
            demo.write_text(
                'def demo():\n    password = "EXAMPLE_MARKER"\n    return 123\n',
                encoding="utf-8",
            )
            for subcmd, extra in (
                ("read-guard", []),
                ("symbols", ["--symbol", "demo"]),
            ):
                for fmt in ("json", "compact"):
                    with self.subTest(cmd=subcmd, fmt=fmt):
                        proc = run_opt(
                            subcmd, "--file", "demo.py", *extra,
                            "--redaction-mode", "strict", "--format", fmt,
                            cwd=root,
                        )
                        self.assertEqual(proc.returncode, 0, proc.stderr)
                        self.assertNotIn("EXAMPLE_MARKER", proc.stdout)
                        self.assertIn("[REDACTED_SECRET]", proc.stdout)
                        if fmt == "json":
                            data = json.loads(proc.stdout)
                            self.assertEqual(data.get("redaction_mode"), "strict")
                            self.assertIn("return 123", data["content"])
                        # Default (omitting --redaction-mode) must also redact in both JSON and compact
                        p_def = run_opt(subcmd, "--file", "demo.py", *extra, "--format", fmt, cwd=root)
                        self.assertEqual(p_def.returncode, 0, p_def.stderr)
                        self.assertNotIn("EXAMPLE_MARKER", p_def.stdout)
                        self.assertIn("[REDACTED_SECRET]", p_def.stdout)

    def test_symbols_outline_and_not_found_redact_and_report_mode(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            md = root / "notes.md"
            md.write_text("# Setup api_key=sk-proj-secret1234567890abcd\nbody\n", encoding="utf-8")
            p_out = run_opt("symbols", "--file", "notes.md", "--format", "json", cwd=root)
            self.assertEqual(p_out.returncode, 0, p_out.stderr)
            self.assertNotIn("sk-proj-secret1234567890abcd", p_out.stdout)
            obj = json.loads(p_out.stdout)
            self.assertEqual(obj["redaction_mode"], "strict")
            self.assertIn("[REDACTED_API_KEY]", obj["content"])

            p_nf = run_opt("symbols", "--file", "notes.md", "--symbol", "nope", "--format", "json", cwd=root)
            self.assertEqual(p_nf.returncode, 0, p_nf.stderr)
            self.assertNotIn("sk-proj-secret1234567890abcd", p_nf.stdout)
            nf = json.loads(p_nf.stdout)
            self.assertEqual(nf["status"], "SYMBOL_NOT_FOUND")
            self.assertEqual(nf["redaction_mode"], "strict")

    def test_raw_source_opt_in_and_contradiction_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            demo = root / "demo.py"
            demo.write_text(
                'def demo():\n    password = "EXAMPLE_MARKER"\n    return 123\n',
                encoding="utf-8",
            )
            for subcmd, extra in (
                ("read-guard", []),
                ("symbols", ["--symbol", "demo"]),
            ):
                p_raw = run_opt(subcmd, "--file", "demo.py", *extra, "--raw-source", "--format", "json", cwd=root)
                self.assertEqual(p_raw.returncode, 0, p_raw.stderr)
                raw_data = json.loads(p_raw.stdout)
                self.assertIn("EXAMPLE_MARKER", raw_data["content"])
                self.assertEqual(raw_data.get("redaction_mode"), "raw_source")

                p_raw_cmp = run_opt(subcmd, "--file", "demo.py", *extra, "--raw-source", "--format", "compact", cwd=root)
                self.assertEqual(p_raw_cmp.returncode, 0, p_raw_cmp.stderr)
                self.assertIn("EXAMPLE_MARKER", p_raw_cmp.stdout)
                self.assertIn("raw_source=unredacted", p_raw_cmp.stdout.splitlines()[0])

                for mode in ("strict", "diagnostic"):
                    p_bad = run_opt(
                        subcmd, "--file", "demo.py", *extra,
                        "--raw-source", "--redaction-mode", mode,
                        cwd=root,
                    )
                    self.assertNotEqual(p_bad.returncode, 0, f"Expected contradiction error for {subcmd} {mode}")

            # compress-log and handoff-pack must NOT accept --raw-source
            log_f = root / "a.log"
            log_f.write_text("ok=1\n", encoding="utf-8")
            hp_f = root / "hp.json"
            hp_f.write_text('{"task_id":"T"}', encoding="utf-8")
            self.assertNotEqual(run_opt("compress-log", "--file", "a.log", "--raw-source", cwd=root).returncode, 0)
            self.assertNotEqual(run_opt("handoff-pack", "--input", "hp.json", "--raw-source", cwd=root).returncode, 0)

    def test_full_phase2_matrix_lf_crlf_unicode_over4096_research_and_logs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            # 1. LF/CRLF + Vietnamese Unicode + unclosed quote + >4096 char secret + LaTeX/DOI/BibTeX
            for eol_name, eol in (("lf", "\n"), ("crlf", "\r\n")):
                fn = f"báo_cáo_{eol_name}.log"
                payload = eol.join([
                    "Bắt đầu kiểm thử tiếng Việt: mật khẩu sẽ bị che",
                    r"$$\mathcal{L}_{total} = \mathcal{L}_{CE} + \lambda \sum_i F_i (\theta_i - \theta_i^*)^2$$",
                    "DOI: 10.1073/pnas.1611835114",
                    "@article{k2017, title={Example}, year={2017}}",
                    "password='MULTI_START_" + ("Z" * 5200) + "_MULTI_END'",
                    "Cảnh báo: ngưỡng α = 0.05",
                    "exit code: 1",
                ]) + eol
                (root / fn).write_bytes(payload.encode("utf-8"))
                for fmt in ("json", "compact"):
                    for mode in ("strict", "diagnostic"):
                        with self.subTest(eol=eol_name, fmt=fmt, mode=mode):
                            p_cl = run_opt("compress-log", "--file", fn, "--redaction-mode", mode, "--format", fmt, cwd=root)
                            self.assertEqual(p_cl.returncode, 0, p_cl.stderr)
                            self.assertNotIn("MULTI_START_", p_cl.stdout)
                            self.assertNotIn("MULTI_END", p_cl.stdout)
                            self.assertNotIn("Z" * 100, p_cl.stdout)
                            self.assertIn("10.1073/pnas.1611835114", p_cl.stdout)
                            self.assertIn("mathcal{L}", p_cl.stdout)
                            self.assertIn("exit code: 1", p_cl.stdout)
                            self.assertIn("Cảnh báo:", p_cl.stdout)

                            p_rg = run_opt("read-guard", "--file", fn, "--redaction-mode", mode, "--format", fmt, cwd=root)
                            self.assertEqual(p_rg.returncode, 0, p_rg.stderr)
                            self.assertNotIn("MULTI_START_", p_rg.stdout)
                            self.assertNotIn("MULTI_END", p_rg.stdout)
                            self.assertIn("10.1073/pnas.1611835114", p_rg.stdout)

            # 2. Unclosed quote parity across read-guard, symbols, compress-log, handoff-pack in strict vs diagnostic
            unclosed = "def f():\n    password='FIRST_UNCLOSED\n    ERROR: SECOND_UNCLOSED_VAL\n    exit code: 1\n"
            uf = root / "unclosed.py"
            uf.write_text(unclosed, encoding="utf-8")
            hp_unclosed = root / "hp_unclosed.json"
            hp_unclosed.write_text(
                json.dumps({
                    "task_id": "T-U",
                    "status": "FAIL",
                    "artifacts": [{"path": "C:\\" + "Users\\AliceExample\\proj\\secret.py", "sha256": "0123456789abcdef"}],
                    "checks": [{"cmd": "pytest", "exit_code": 1, "summary": unclosed}],
                }),
                encoding="utf-8",
            )
            for fmt in ("json", "compact"):
                for subcmd, extra in (
                    ("read-guard", ["--file", "unclosed.py"]),
                    ("compress-log", ["--file", "unclosed.py"]),
                    ("handoff-pack", ["--input", "hp_unclosed.json"]),
                ):
                    with self.subTest(unclosed_cmd=subcmd, fmt=fmt):
                        p_s = run_opt(subcmd, *extra, "--redaction-mode", "strict", "--format", fmt, cwd=root)
                        self.assertEqual(p_s.returncode, 0, p_s.stderr)
                        self.assertNotIn("FIRST_UNCLOSED", p_s.stdout)
                        self.assertNotIn("SECOND_UNCLOSED_VAL", p_s.stdout)
                        self.assertIn("[REDACTED_AMBIGUOUS_CONTENT]", p_s.stdout)
                        self.assertIn("exit code: 1", p_s.stdout)
                        if subcmd == "handoff-pack":
                            self.assertNotIn("AliceExample", p_s.stdout)

                        p_d = run_opt(subcmd, *extra, "--redaction-mode", "diagnostic", "--format", fmt, cwd=root)
                        self.assertEqual(p_d.returncode, 0, p_d.stderr)
                        self.assertNotIn("FIRST_UNCLOSED", p_d.stdout)
                        self.assertIn("SECOND_UNCLOSED_VAL", p_d.stdout)

            # 3. Compiler (gcc), pytest, and ModelSim synthetic logs preserve errors/exit codes
            logs = {
                "gcc": ("[ 10%] Building main.o\n" * 40) + "src/main.c:9: error: undefined reference to 'foo'\ncollect2: ld returned 1 exit status\n",
                "pytest": ("tests/t.py::test_ok PASSED\n" * 40) + "FAILED tests/t.py::test_fail - AssertionError: bad\nexit code: 1\n",
                "modelsim": ("# Loading work.tb\n" * 40) + "# ** Error: FIFO overflow at t=120ns\n# Errors: 1, Warnings: 0\nexit code: 2\n",
            }
            for prof, body in logs.items():
                lf = root / f"{prof}.log"
                lf.write_text(body, encoding="utf-8")
                proc = run_opt("compress-log", "--file", lf.name, "--profile", prof, "--exit-code", "1", "--format", "compact", cwd=root)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("process_exit_code=1", proc.stdout.splitlines()[0])
                if prof == "gcc":
                    self.assertIn("undefined reference", proc.stdout)
                elif prof == "pytest":
                    self.assertIn("AssertionError: bad", proc.stdout)
                else:
                    self.assertIn("FIFO overflow", proc.stdout)


class TestCG02PathPrivacyModes(unittest.TestCase):
    def test_default_path_mode_hides_absolute_user_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            demo = root / "demo.py"
            demo.write_text("def alpha():\n    return 1\n", encoding="utf-8")
            p_rg_json = run_opt("read-guard", "--file", "demo.py", "--format", "json", cwd=root)
            self.assertEqual(p_rg_json.returncode, 0, p_rg_json.stderr)
            self.assertEqual(json.loads(p_rg_json.stdout)["file"], "demo.py")
            self.assertNotIn("Users", p_rg_json.stdout)

            p_rg_cmp = run_opt("read-guard", "--file", str(demo), "--format", "compact", cwd=root)
            self.assertEqual(p_rg_cmp.returncode, 0, p_rg_cmp.stderr)
            self.assertNotIn("Users", p_rg_cmp.stdout)

            p_sym_json = run_opt("symbols", "--file", str(demo), "--symbol", "alpha", "--format", "json", cwd=root)
            self.assertEqual(p_sym_json.returncode, 0, p_sym_json.stderr)
            self.assertEqual(json.loads(p_sym_json.stdout)["file"], "demo.py")

            other_dir = root / "other_sub"
            other_dir.mkdir()
            p_ext = run_opt("read-guard", "--file", str(demo), "--format", "json", cwd=other_dir)
            self.assertEqual(p_ext.returncode, 0, p_ext.stderr)
            self.assertEqual(json.loads(p_ext.stdout)["file"], "<external>/demo.py")

            p_base = run_opt("read-guard", "--file", str(demo), "--path-mode", "basename", "--format", "json", cwd=other_dir)
            self.assertEqual(json.loads(p_base.stdout)["file"], "demo.py")
            p_abs = run_opt("read-guard", "--file", str(demo), "--path-mode", "absolute", "--format", "json", cwd=other_dir)
            self.assertEqual(json.loads(p_abs.stdout)["file"], str(demo))

            # repo-delta also hides user path by default
            p_rd = run_opt("repo-delta", "--root", str(root), "--format", "json", cwd=other_dir)
            self.assertEqual(p_rd.returncode, 0, p_rd.stderr)
            self.assertEqual(json.loads(p_rd.stdout)["root"], f"<external>/{root.name}")

            # Synthetic cross-platform user paths in handoff-pack
            for sample in (
                "C:\\" + "Users\\AliceExample\\proj\\main.py",
                "C:\\" + "Users" + "\\ALICE~1\\Temp\\out.log",
                "/" + "Users/alice/proj/main.py",
                "/" + "home/alice/proj/main.py",
            ):
                with self.subTest(sample=sample):
                    hp = opt.handoff_pack(
                        {"task_id": "P", "status": "OK", "artifacts": [{"path": sample, "sha256": "a" * 16}]},
                        out_format="json",
                        path_mode="relative",
                        base_dir=root,
                    )
                    self.assertNotIn("Alice", hp)
                    self.assertNotIn("alice", hp)
                    self.assertNotIn("ALICE~1", hp)
                    self.assertIn("<external>/", hp)


class TestCG03MarkdownLinkParser(unittest.TestCase):
    def test_release_markdown_parser_ignores_inline_code_and_catches_real_breaks(self) -> None:
        self.assertTrue(hasattr(tri, "find_broken_markdown_links"), "Missing find_broken_markdown_links helper")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "ok.md").write_text("# OK\n", encoding="utf-8")
            (root / "with space.md").write_text("# Space\n", encoding="utf-8")
            (root / "tài liệu.md").write_text("# VN\n", encoding="utf-8")
            (root / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n")

            good_doc = root / "good.md"
            good_doc.write_text(
                "\n".join([
                    "Inline PowerShell `[void](...)` and ``[void](missing.md)`` must be ignored.",
                    "```powershell",
                    "[void](not_a_link.md)",
                    "```",
                    "~~~markdown",
                    "[also](ignored.md)",
                    "~~~",
                    "Valid [rel](ok.md) and [frag](ok.md#top) and [spaces](<with space.md>) and [enc](with%20space.md).",
                    "Valid [raw space](with space.md) and [VN](tài liệu.md) and ![pic](img.png).",
                    "Mixed `[void](...)` with valid [link](ok.md).",
                ]),
                encoding="utf-8",
            )
            self.assertEqual(tri.find_broken_markdown_links(root, [good_doc]), [])

            bad_doc = root / "bad.md"
            bad_doc.write_text(
                "\n".join([
                    "Broken [missing](does_not_exist.md).",
                    "Mixed `[void](...)` with broken [oops](nope.md).",
                    "Broken dot-path [dots](...).",
                    "Broken image ![pic](missing.png).",
                    "Broken space [sp](no such file.md).",
                    "Broken VN [vn](thiếu.md).",
                ]),
                encoding="utf-8",
            )
            broken = tri.find_broken_markdown_links(root, [bad_doc])
            self.assertEqual(len(broken), 6, f"Expected 6 broken links, got {broken}")


class TestCG04WorkspaceIsolationScopes(unittest.TestCase):
    def test_release_vs_dev_workspace_vs_installed_project_scopes(self) -> None:
        self.assertTrue(hasattr(tri, "audit_tree_hygiene"), "Missing audit_tree_hygiene helper")
        self.assertTrue(hasattr(tri, "audit_installed_project"), "Missing audit_installed_project helper")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "skills" / "demo").mkdir(parents=True)
            (root / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n", encoding="utf-8")
            nested_git = root / ("_" + "v5_workspace") / "external-repositories" / "repodemo" / ".git"
            nested_git.mkdir(parents=True)
            (root / "sandbox").mkdir()
            (root / "backups").mkdir()

            rel_issues = tri.audit_tree_hygiene(root, scope="standalone_release")
            self.assertTrue(rel_issues, "standalone_release must reject staging workspace / nested .git / sandbox / backups")

            dev_issues = tri.audit_tree_hygiene(root, scope="dev_workspace")
            self.assertEqual(dev_issues, [], f"dev_workspace unexpectedly flagged clean library tree: {dev_issues}")

            cache = root / "skills" / "demo" / "__pycache__"
            cache.mkdir()
            dev_cache_issues = tri.audit_tree_hygiene(root, scope="dev_workspace")
            self.assertTrue(dev_cache_issues, "dev_workspace must still reject __pycache__ inside skills/")

            proj = root / "user_project"
            (proj / ".venv").mkdir(parents=True)
            (proj / "__pycache__").mkdir(parents=True)
            (proj / ".agents" / "skills" / "user-custom").mkdir(parents=True)
            (proj / ".agents" / "skills" / "user-custom" / "SKILL.md").write_text("custom", encoding="utf-8")
            (proj / ".agents" / "skills" / "demo").mkdir(parents=True)
            (proj / ".agents" / "skills" / "demo" / "SKILL.md").write_text("ok", encoding="utf-8")
            (proj / ".agents" / "installed-skills.json").write_text(
                json.dumps({
                    "schema_version": "5.0.0",
                    "project_path": str(proj),
                    "agent_target": "shared-agents",
                    "installed_at": "2026-12-23T00:00:00Z",
                    "managed_skills": [
                        {
                            "skill_name": "demo",
                            "version": "1.0.0",
                            "implementation_version": "1.0.0",
                            "release_version": "V5.0-RC3",
                            "tier": "explicit",
                            "tree_sha256": tri.tree_sha256(proj / ".agents" / "skills" / "demo"),
                        }
                    ],
                }),
                encoding="utf-8",
            )
            self.assertEqual(tri.audit_installed_project(proj), [])


class TestCodexRound1Remediations(unittest.TestCase):
    def test_r1_01_multiline_secret_headings_suppressed_in_all_symbol_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            md = root / "sec.md"
            md.write_text('password="""private\n# PRIVATE_MARKER\n"""\n', encoding="utf-8")
            for args in (
                ["symbols", "--file", "sec.md", "--format", "json"],
                ["symbols", "--file", "sec.md", "--format", "compact"],
                ["symbols", "--file", "sec.md", "--symbol", "nope", "--format", "json"],
                ["symbols", "--file", "sec.md", "--symbol", "nope", "--format", "compact"],
                ["symbols", "--file", "sec.md", "--symbol", "# PRIVATE_MARKER", "--format", "json"],
                ["symbols", "--file", "sec.md", "--symbol", "# PRIVATE_MARKER", "--format", "compact"],
            ):
                with self.subTest(args=args):
                    p = run_opt(*args, cwd=root)
                    self.assertEqual(p.returncode, 0, p.stderr)
                    self.assertNotIn("PRIVATE_MARKER", p.stdout)

    def test_r1_02_preliminary_token_and_placeholder_cannot_bypass_strict(self) -> None:
        samples = [
            ("ghp_prefix_unclosed", 'token="ghp_abcdefghijkl TAIL\nERROR: PRIVATE_NEXT\n', ["TAIL", "PRIVATE_NEXT"]),
            ("fake_placeholder", 'password="[REDACTED_SECRET]PRIVATE_TAIL"\n', ["PRIVATE_TAIL"]),
        ]
        for label, body, forbidden in samples:
            with self.subTest(case=label):
                masked, _ = opt.redact_secrets(body, redaction_mode="strict")
                for bad in forbidden:
                    self.assertNotIn(bad, masked)

    def test_r1_03_python_prefixes_and_multiline_json_assignment_redacted(self) -> None:
        samples = [
            'password = r"PRIVATE_RAW"\n',
            'password = f"PRIVATE_FMT"\n',
            'password = b"PRIVATE_BYTES"\n',
            '"password":\n"PRIVATE_NEXTLINE"\n',
        ]
        for body in samples:
            with self.subTest(sample=body):
                masked, _ = opt.redact_secrets(body, redaction_mode="strict")
                self.assertNotIn("PRIVATE_", masked)
                self.assertIn("[REDACTED_SECRET]", masked)

    def test_r1_04_option_abbreviation_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            demo = root / "demo.py"
            demo.write_text('def demo():\n    password = "SECRET"\n    return 1\n', encoding="utf-8")
            for bad_args in (
                ["symbols", "--file", "demo.py", "--symbol", "demo", "--raw"],
                ["symbols", "--file", "demo.py", "--symbol", "demo", "--ra"],
                ["read-guard", "--file", "demo.py", "--raw-s"],
            ):
                with self.subTest(bad_args=bad_args):
                    p = run_opt(*bad_args, cwd=root)
                    self.assertNotEqual(p.returncode, 0)
                    self.assertNotIn("SECRET", p.stdout)

    def test_r1_05_metadata_filenames_stub_warnings_footer_and_repo_delta_sanitized(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            src = root / "password=FILE_MARKER.py"
            src.write_text("x = 1\n", encoding="utf-8")
            leg = root / "token=LEDGER_MARKER.json"
            leg.write_text(json.dumps({"files": {str(src): {"snapshot_lines": ["SNAP_SECRET"]}}}), encoding="utf-8")
            side = root / "token=SIDE_MARKER.log"
            # Legacy warning stays redacted even when --raw-source is enabled
            p_rg = run_opt("read-guard", "--file", src.name, "--ledger", leg.name, "--raw-source", "--format", "json", cwd=root)
            self.assertEqual(p_rg.returncode, 0, p_rg.stderr)
            self.assertNotIn("FILE_MARKER", p_rg.stdout)
            self.assertNotIn("LEDGER_MARKER", p_rg.stdout + p_rg.stderr)
            self.assertNotIn("SNAP_SECRET", p_rg.stdout + p_rg.stderr)

            # Sidecar raw_out metadata & footer redacted
            p_cl = run_opt("compress-log", "--file", src.name, "--raw-out", side.name, "--format", "json", cwd=root)
            self.assertEqual(p_cl.returncode, 0, p_cl.stderr)
            self.assertNotIn("SIDE_MARKER", p_cl.stdout)

            # repo-delta added filename redacted + schema_version=2
            rd_leg = root / "rd.json"
            rd = opt.repo_delta(root, ledger_path=rd_leg)
            self.assertTrue(all("FILE_MARKER" not in a for a in rd["added"]))
            self.assertEqual(json.loads(rd_leg.read_text(encoding="utf-8"))["schema_version"], 2)

            # Unchanged stub filename redacted
            st_leg = root / "st.json"
            opt.read_guard(src, ledger_path=st_leg)
            stub_res = opt.read_guard(src, ledger_path=st_leg)
            self.assertEqual(stub_res["status"], "UNCHANGED_STUB")
            self.assertNotIn("FILE_MARKER", stub_res["content"])

    def test_r1_06_installed_project_auditor_blocks_escape_names(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td).resolve()
            (proj / ".agents" / "skills").mkdir(parents=True)
            for bad_name in ("../outside", "C:/Elsewhere", ".", "con", "a/b"):
                (proj / ".agents" / "installed-skills.json").write_text(
                    json.dumps({
                        "schema_version": "5.0.0",
                        "project_path": str(proj),
                        "agent_target": "shared-agents",
                        "installed_at": "2026-12-23T00:00:00Z",
                        "managed_skills": [{"skill_name": bad_name, "tree_sha256": "a" * 64}],
                    }),
                    encoding="utf-8",
                )
                with self.subTest(bad_name=bad_name):
                    issues = tri.audit_installed_project(proj)
                    self.assertTrue(any("rejected" in msg for msg in issues), issues)

    def test_r1_07_to_r1_34_api_contracts_paths_handoff_markdown_and_hygiene(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            demo = root / "d.py"
            demo.write_text("a = 1\nb = 2\nc = 3\nd = 4", encoding="utf-8")

            # R1-07: strict bool & policy contradiction rejected in API
            for bad_bool in (None, 0, ""):
                with self.assertRaises(ValueError):
                    opt.read_guard(demo, redact=bad_bool)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                opt.read_guard(demo, redact=False, redaction_mode="strict")
            with self.assertRaises(ValueError):
                opt.inspect_symbols(demo, redact=False, redaction_mode="diagnostic")

            # R1-08 & R1-09: relative traversal & foreign/UNC paths handled lexically
            self.assertEqual(opt._format_display_path("../" + "Users/FakeUser/log.txt", path_mode="relative", base_dir=root), "<external>/log.txt")
            self.assertEqual(opt._format_display_path("dir/f.txt", path_mode="basename", base_dir=root), "f.txt")
            self.assertEqual(opt._format_display_path(r"\\server\share\dir\f.txt", path_mode="relative", base_dir=root), "<external>/f.txt")
            self.assertEqual(opt._format_display_path("[REDACTED_FAKE]/x/y.py", path_mode="relative", base_dir=root), "[REDACTED_FAKE]/x/y.py")

            # R1-12: invalid repo keys rejected
            for bad_rel in ("/" + "home/Fake/p.py", r"\Users\Fake\p.py", "C:rel.py", "../esc.py"):
                self.assertFalse(opt._valid_rel_repo_path(bad_rel), bad_rel)

            # R1-14: mixed CR/LF + EOF without newline retains row alignment
            mix = root / "mix.txt"
            mix.write_bytes(b"l1\r\npassword='a\r\nb'\nl4")
            rg_mix = opt.read_guard(mix, start=1, end=3, redact=True)
            self.assertNotIn("l4", rg_mix["content"])

            # R1-16 & R1-34: malformed handoff rejected cleanly + diagnostic label emitted
            for bad_payload in ([], {"artifacts": [None]}, {"checks": [1]}):
                with self.assertRaises(ValueError):
                    opt.handoff_pack(bad_payload)  # type: ignore[arg-type]
            hp_diag = opt.handoff_pack({"task_id": "D", "status": "OK"}, out_format="json", redaction_mode="diagnostic")
            self.assertEqual(json.loads(hp_diag)["redaction_mode"], "diagnostic")

            # R1-17..R1-20: nested images, indented code, blockquoted fence, trailing space in angle brackets, root escape
            (root / "ok.md").write_text("# OK\n", encoding="utf-8")
            doc_adv = root / "adv.md"
            doc_adv.write_text(
                "\n".join([
                    "    [indented](nope.md)",
                    "> ```ps1",
                    "> [quoted](nope.md)",
                    "> ```",
                    "[outer ![inner](missing.png)](ok.md)",
                    "[trail](<ok.md >)",
                    "[esc](../outside.txt)",
                ]),
                encoding="utf-8",
            )
            broken = tri.find_broken_markdown_links(root, [doc_adv])
            self.assertEqual(len(broken), 3, broken)

            # R1-21: nested .git file & mixed-case forbidden dirs caught
            bad_tree = root / "bad_rel"
            (bad_tree / "BACKUPS").mkdir(parents=True)
            (bad_tree / "sub").mkdir(parents=True)
            (bad_tree / "sub" / ".git").write_text("gitdir: x\n", encoding="utf-8")
            hyg = tri.audit_tree_hygiene(bad_tree, scope="standalone_release")
            self.assertTrue(any("BACKUPS" in h for h in hyg), hyg)
            self.assertTrue(any(".git file" in h for h in hyg), hyg)

            # R1-23: missing CHECKSUMS.sha256 fails when require_present=True
            self.assertTrue(tri.verify_internal_checksums(bad_tree, require_present=True))

            # R1-24: Unicode username in regex
            self.assertTrue(any(p.search("C:\\" + "Users\\Nguyễn\\proj\\a.txt") for p in tri.BANNED_PATTERNS))

    def test_post_round2_p1_and_line_alignment_residuals(self) -> None:
        # R1-01 residual: Python AST symbol inside unclosed comment secret suppressed
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            py_f = root / "unclosed_ast.py"
            py_f.write_text('# password="unclosed\ndef PRIVATE_MARKER():\n    pass\n', encoding="utf-8")
            for args in (
                ["symbols", "--file", py_f.name, "--format", "json"],
                ["symbols", "--file", py_f.name, "--format", "compact"],
                ["symbols", "--file", py_f.name, "--symbol", "PRIVATE_MARKER", "--format", "json"],
            ):
                p = run_opt(*args, cwd=root)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertNotIn("PRIVATE_MARKER", p.stdout)

            # R1-02 & R1-05 residuals: unquoted ghp_ suffix and placeholder suffix redacted in content & metadata
            for body in (
                "token=ghp_abcdefghijkl.PRIVATE_TAIL\n",
                "password=[REDACTED_SECRET]PRIVATE_TAIL\n",
            ):
                masked, _ = opt.redact_secrets(body, redaction_mode="strict")
                self.assertNotIn("PRIVATE_TAIL", masked)
            side = root / "token=ghp_abcdefghijkl.SIDE_MARKER.log"
            src = root / "ok.log"
            src.write_text("ok=1\n", encoding="utf-8")
            p_cl = run_opt("compress-log", "--file", src.name, "--raw-out", side.name, "--format", "json", cwd=root)
            self.assertEqual(p_cl.returncode, 0, p_cl.stderr)
            self.assertNotIn("SIDE_MARKER", p_cl.stdout)

            # R1-03 residuals: adjacent Python literals, Python 3.12 nested f-string quote, blank-line JSON value
            for body in (
                'password = r"prefix" "PRIVATE_ADJ"\n',
                'password = f"{user or "PRIVATE_FSTR"}"\n',
                '{"password":\n\n"PRIVATE_BLANK"}\n',
            ):
                masked, _ = opt.redact_secrets(body, redaction_mode="strict")
                self.assertNotIn("PRIVATE_", masked)

            # R1-14 residual: multiline opening quote on next line preserves exact row indices
            ml = root / "ml_align.txt"
            ml.write_text('password=\n"""X\nY"""\nVISIBLE\nLAST\n', encoding="utf-8")
            rg4 = opt.read_guard(ml, start=4, end=4, redact=True)
            rg5 = opt.read_guard(ml, start=5, end=5, redact=True)
            self.assertEqual(rg4["content"], "4: VISIBLE")
            self.assertEqual(rg5["content"], "5: LAST")


if __name__ == "__main__":
    unittest.main()
