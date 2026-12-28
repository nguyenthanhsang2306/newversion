"""Dedicated Groups C & D (P2) regression matrix for ZIP member normalization and semantic CI validation."""
from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / "tools"
for _p in (TESTS_DIR, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import test_release_integrity as TRI  # noqa: E402
import update_release_metadata as URM  # noqa: E402
import verify_release as VR  # noqa: E402

ROOT = TESTS_DIR.parent


def _write_raw_member_zip(zpath: Path, raw_member: bytes) -> None:
    buf_path = zpath
    with zipfile.ZipFile(buf_path, "w") as zf:
        zf.writestr("X" * len(raw_member), b"payload")
    raw = buf_path.read_bytes().replace(b"X" * len(raw_member), raw_member)
    buf_path.write_bytes(raw)


class TestV511ZipPortabilityAndCiSemantics(unittest.TestCase):
    def test_group_c_zip_member_guard_matrix_and_no_escape(self) -> None:
        unsafe_raw_cases = (
            (b"C:/evil.txt", "UNSAFE_ZIP_MEMBER:C:/evil.txt"),
            (b"C:\\evil.txt", "UNSAFE_ZIP_MEMBER:C:/evil.txt"),
            (b"//server/share/evil.txt", "UNSAFE_ZIP_MEMBER://server/share/evil.txt"),
            (b"\\\\server\\share\\evil.txt", "UNSAFE_ZIP_MEMBER://server/share/evil.txt"),
            (b"/etc/passwd", "UNSAFE_ZIP_MEMBER:/etc/passwd"),
            (b"../escape.txt", "UNSAFE_ZIP_MEMBER:../escape.txt"),
            (b"a/../../escape.txt", "UNSAFE_ZIP_MEMBER:a/../../escape.txt"),
            (b"a\\..\\../escape.txt", "UNSAFE_ZIP_MEMBER:a/../../escape.txt"),
        )
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            ex = tr / "extract"
            ex.mkdir()
            for raw_name, expected in unsafe_raw_cases:
                with self.subTest(raw=raw_name):
                    zp = tr / "bad.zip"
                    _write_raw_member_zip(zp, raw_name)
                    with zipfile.ZipFile(zp, "r") as zf:
                        self.assertEqual(VR._validate_zip_members(zf, ex), expected)
                    self.assertEqual(list(ex.rglob("*")), [])
                    self.assertFalse((tr / "escape.txt").exists())

            # NUL byte guard verified directly on ZipInfo (since Python zipfile truncates on NUL during parse)
            nul_zi = zipfile.ZipInfo("placeholder")
            nul_zi.filename = "evil\x00.txt"
            class _FakeZip:
                def infolist(self_inner) -> list[zipfile.ZipInfo]:
                    return [nul_zi]
            self.assertEqual(VR._validate_zip_members(_FakeZip(), ex), "UNSAFE_ZIP_MEMBER:evil\x00.txt")  # type: ignore[arg-type]

            # Symlink ZIP entry rejected
            sym_zp = tr / "sym.zip"
            with zipfile.ZipFile(sym_zp, "w") as zf:
                zi = zipfile.ZipInfo("skills/link_file")
                zi.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(zi, "target")
            with zipfile.ZipFile(sym_zp, "r") as zf:
                self.assertEqual(VR._validate_zip_members(zf, ex), "SYMLINK_ZIP_MEMBER:skills/link_file")

            # Safe relative paths accepted
            ok_zp = tr / "ok.zip"
            with zipfile.ZipFile(ok_zp, "w") as zf:
                zf.writestr("skills/alpha/SKILL.md", "ok\n")
                zf.writestr("policies/skill-routing.md", "ok\n")
            with zipfile.ZipFile(ok_zp, "r") as zf:
                self.assertIsNone(VR._validate_zip_members(zf, ex))

    def test_group_d_semantic_ci_workflow_mutations_and_scopes(self) -> None:
        wf_real = ROOT / ".github" / "workflows" / "verify-library.yml"
        if not wf_real.is_file():
            self.skipTest("Standalone release archive omits .github/workflows/verify-library.yml")
        valid_yml = wf_real.read_text(encoding="utf-8")

        # Exercise automatic detection even when the outer CI job explicitly selects dev_workspace.
        with patch.dict(os.environ), tempfile.TemporaryDirectory() as td:
            os.environ.pop("RELEASE_INTEGRITY_SCOPE", None)
            tr = Path(td)
            for rel in URM._DEV_WORKSPACE_MARKERS:
                if rel.startswith(".github/"):
                    continue
                (tr / rel).parent.mkdir(parents=True, exist_ok=True)
                (tr / rel).write_bytes((ROOT / rel).read_bytes())
            (tr / ".github" / "workflows").mkdir(parents=True)
            wf_p = tr / ".github" / "workflows" / "verify-library.yml"

            wf_p.write_text(valid_yml, encoding="utf-8")
            self.assertEqual(URM.validate_dev_ci_workflows(tr), [])
            self.assertEqual(URM.resolve_default_scope(tr), "dev_workspace")

            # Mutated workflows MUST be rejected even when marker files exist without .git
            mutations = (
                ("eval_locks_help", valid_yml.replace("tools/verify_eval_locks.py", "tools/verify_eval_locks.py --help")),
                ("eval_locks_h", valid_yml.replace("tools/verify_eval_locks.py", "tools/verify_eval_locks.py -h")),
                ("meta_apply_instead", valid_yml.replace("tools/update_release_metadata.py --check", "tools/update_release_metadata.py --apply")),
                ("meta_extra_apply", valid_yml.replace("tools/update_release_metadata.py --check", "tools/update_release_metadata.py --check\n          python -B tools/update_release_metadata.py --apply")),
                ("office_apply", valid_yml.replace("tools/sync_office_common.py --check", "tools/sync_office_common.py --apply")),
                ("empty_unittest_pat", valid_yml.replace("test_*.py", "never_*.py")),
                ("unittest_k_filter", valid_yml.replace("test_*.py", "test_*.py -k never_match")),
                ("continue_on_error", valid_yml.replace("run: python -B -m unittest", "continue-on-error: true\n        run: python -B -m unittest")),
                ("or_true_bypass", valid_yml.replace("tools/audit_skill_budget.py --check", "tools/audit_skill_budget.py --check || true")),
                ("false_and_bypass", valid_yml.replace("python -B tools/audit_skill_budget.py --check", "false && python -B tools/audit_skill_budget.py --check")),
                ("missing_ubuntu", valid_yml.replace("ubuntu-latest", "windows-2022")),
                ("missing_windows", valid_yml.replace("windows-latest", "ubuntu-24.04")),
                ("missing_py_ver", valid_yml.replace('python-version: "3.12"', "cache: pip")),
                ("missing_pyyaml", valid_yml.replace("pyyaml", "requests")),
                ("missing_pymupdf", valid_yml.replace("pymupdf", "pillow")),
                ("write_permissions", valid_yml.replace("contents: read", "contents: write")),
                ("unpinned_action", valid_yml.replace("actions/checkout@v4", "actions/checkout")),
                ("disabled_step", valid_yml.replace("tools/verify_release.py --zip-only", "never_run_zip")),
            )
            for label, bad_yml in mutations:
                with self.subTest(mutation=label):
                    wf_p.write_text(bad_yml, encoding="utf-8")
                    issues = URM.validate_dev_ci_workflows(tr)
                    self.assertTrue(issues, f"{label} unexpectedly passed CI semantic validation")
                    self.assertEqual(URM.resolve_default_scope(tr), "standalone_release")
                    self.assertEqual(TRI._default_scope(tr), "standalone_release")

            # Git worktree .git file continues to resolve as dev_workspace
            wf_p.write_text(valid_yml, encoding="utf-8")
            (tr / ".git").write_text("gitdir: C:/fake/worktree\n", encoding="utf-8")
            self.assertEqual(URM.resolve_default_scope(tr), "dev_workspace")
            self.assertEqual(TRI._default_scope(tr), "dev_workspace")


if __name__ == "__main__":
    unittest.main()
