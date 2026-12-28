"""Regression tests for cross-platform CI workflow and strict 3-scope isolation."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
TESTS_DIR = ROOT / "tests"
for p in (TOOLS_DIR, TESTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import test_release_integrity as TRI  # noqa: E402
import update_release_metadata as URM  # noqa: E402

_SAMPLE_VERIFY_WORKFLOW = """\
name: Verify Library
on: [push]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [windows-latest, ubuntu-latest]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install pymupdf pyyaml
      - run: |
          python -B -m unittest discover -s tests -p "test_*.py" -v
          python -B tools/sync_office_common.py --check
          python -B tools/audit_skill_budget.py --check
          python -B tools/update_release_metadata.py --check
          python -B tools/verify_eval_locks.py
          python -B tools/verify_release.py --package-smoke
          python -B tools/verify_release.py --zip-only
"""


def _valid_verify_workflow() -> str:
    wf = ROOT / ".github" / "workflows" / "verify-library.yml"
    return wf.read_text(encoding="utf-8") if wf.is_file() else _SAMPLE_VERIFY_WORKFLOW


class TestCiAndThreeScopeIsolation(unittest.TestCase):
    def test_verify_library_workflow_valid_and_read_only(self) -> None:
        scope = TRI._default_scope(ROOT)
        wf = ROOT / ".github" / "workflows" / "verify-library.yml"
        if scope == "standalone_release":
            self.assertFalse((ROOT / ".github").exists(), "Standalone release MUST NOT ship .github/")
            return
        self.assertTrue(wf.is_file(), "Missing CI workflow in dev_workspace")
        issues = URM.validate_dev_ci_workflows(ROOT)
        self.assertEqual(issues, [], issues)
        txt = wf.read_text(encoding="utf-8")
        self.assertIn("UNVERIFIED_SHA_FALLBACK", txt)
        self.assertIn("windows-latest", txt)
        self.assertIn("ubuntu-latest", txt)
        self.assertIn("--package-smoke", txt)
        self.assertIn("--zip-only", txt)
        self.assertNotIn("secrets.", txt)

    def test_dev_workspace_accepts_workflow_but_rejects_arbitrary_github_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / ".git").mkdir()
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Test skill alpha for CI scope checks.\n---\nBody\n", encoding="utf-8")
            (tr / "manifests").mkdir()
            (tr / "manifests" / "skills-manifest.json").write_text(
                json.dumps({"skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}], "presets": []}),
                encoding="utf-8",
            )
            (tr / "manifests" / "third_party_audit.json").write_text(json.dumps({"skills": []}), encoding="utf-8")
            wf_dir = tr / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "verify-library.yml").write_text(_valid_verify_workflow(), encoding="utf-8")

            # Valid dev_workspace accepts workflow yet excludes it from release files and CHECKSUMS.sha256.
            self.assertEqual(TRI.audit_tree_hygiene(tr, scope="dev_workspace"), [])
            clean_rels = {p.relative_to(tr).as_posix() for p in URM._iter_clean_files(tr, root_for_git=tr, scope="dev_workspace")}
            self.assertFalse(any(r.startswith(".github") for r in clean_rels), clean_rels)
            rc, msgs = URM.run(apply=True, root=tr, scope="dev_workspace")
            self.assertEqual(rc, 0, msgs)
            cs_text = (tr / "CHECKSUMS.sha256").read_text(encoding="utf-8")
            self.assertNotIn(".github/", cs_text)
            self.assertEqual(TRI.verify_internal_checksums(tr, require_present=True, scope="dev_workspace"), [])

            # Arbitrary non-workflow file under .github/ must be rejected even in dev_workspace.
            (tr / ".github" / "stray.txt").write_text("nope\n", encoding="utf-8")
            self.assertTrue(TRI.audit_tree_hygiene(tr, scope="dev_workspace"))
            with self.assertRaises(RuntimeError):
                URM._iter_clean_files(tr, root_for_git=tr, scope="dev_workspace")
            (tr / ".github" / "stray.txt").unlink()

            # Nested subdir under .github/workflows/ must be rejected.
            (wf_dir / "nested").mkdir()
            (wf_dir / "nested" / "sub.yml").write_text("permissions:\n  contents: read\n", encoding="utf-8")
            self.assertTrue(TRI.audit_tree_hygiene(tr, scope="dev_workspace"))
            (wf_dir / "nested" / "sub.yml").unlink()
            (wf_dir / "nested").rmdir()

            # Unsafe permissions must be rejected.
            (wf_dir / "bad.yml").write_text("name: bad\non: [push]\npermissions: write-all\njobs: {}\n", encoding="utf-8")
            self.assertTrue(TRI.audit_tree_hygiene(tr, scope="dev_workspace"))

    def test_standalone_release_and_installed_project_forbid_github_ci(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / ".github" / "workflows").mkdir(parents=True)
            (tr / ".github" / "workflows" / "verify-library.yml").write_text("permissions:\n  contents: read\n", encoding="utf-8")

            # Standalone release strictly forbids ANY .github/ even when workflow file is valid.
            self.assertTrue(TRI.audit_tree_hygiene(tr, scope="standalone_release"))
            with self.assertRaises(RuntimeError):
                URM._iter_clean_files(tr, root_for_git=tr, scope="standalone_release")
            self.assertTrue(TRI.verify_internal_checksums(tr, require_present=False, scope="standalone_release"))
            (tr / "CHECKSUMS.sha256").write_text("", encoding="utf-8")
            self.assertTrue(TRI.verify_internal_checksums(tr, require_present=True, scope="standalone_release"))

            # Installed project forbids .github inside .agents/ or managed skills.
            proj = Path(td) / "proj"
            sk = proj / ".agents" / "skills" / "alpha"
            sk.mkdir(parents=True)
            (sk / "SKILL.md").write_text("---\nname: alpha\ndescription: Skill for installed audit check.\n---\nBody\n", encoding="utf-8")
            ledger = proj / ".agents" / "installed-skills.json"
            ledger.write_text(
                json.dumps({"schema_version": "5.0.0", "managed_skills": [{"skill_name": "alpha", "tree_sha256": TRI.tree_sha256(sk)}]}),
                encoding="utf-8",
            )
            self.assertEqual(TRI.audit_installed_project(proj), [])
            (proj / ".agents" / ".github" / "workflows").mkdir(parents=True)
            (proj / ".agents" / ".github" / "workflows" / "ci.yml").write_text("permissions:\n  contents: read\n", encoding="utf-8")
            self.assertTrue(any("Forbidden CI" in iss for iss in TRI.audit_installed_project(proj)))

    def test_release_zip_build_excludes_github_workflows(self) -> None:
        clean_files = URM._iter_clean_files(ROOT, root_for_git=ROOT)
        rels = {p.relative_to(ROOT).as_posix() for p in clean_files}
        self.assertFalse(any(r.lower().startswith(".github") for r in rels))
        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "rel.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                for fp in clean_files:
                    zf.write(fp, fp.relative_to(ROOT).as_posix())
            with zipfile.ZipFile(zp, "r") as zf:
                self.assertFalse(any(n.lower().startswith(".github") for n in zf.namelist()))

    def test_r2_14_job_permission_escalation_and_missing_pyyaml_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / ".git").mkdir()
            wf_dir = tr / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "esc.yml").write_text(
                "name: Esc\non: [push]\npermissions:\n  contents: read\njobs:\n  build:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write\n    steps:\n      - run: echo hi\n",
                encoding="utf-8",
            )
            issues = URM.validate_dev_ci_workflows(tr)
            self.assertTrue(any("escalates permissions" in i for i in issues), issues)
            self.assertTrue(TRI.audit_tree_hygiene(tr, scope="dev_workspace"))

            (wf_dir / "esc.yml").write_text(
                "name: Ok\non: [push]\npermissions:\n  contents: read\njobs:\n  build:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: read\n    steps:\n      - run: echo hi\n",
                encoding="utf-8",
            )
            self.assertEqual(URM.validate_dev_ci_workflows(tr), [])

            import builtins
            orig_import = builtins.__import__

            def no_yaml(name, *args, **kwargs):
                if name == "yaml":
                    raise ImportError("No module named 'yaml'")
                return orig_import(name, *args, **kwargs)

            with patch.object(builtins, "__import__", side_effect=no_yaml):
                no_yaml_issues = URM.validate_dev_ci_workflows(tr)
            self.assertTrue(any("PyYAML required" in i for i in no_yaml_issues), no_yaml_issues)

    def test_r2_15_strict_standalone_root_git_and_installed_reparse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / ".git").mkdir()
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Skill alpha.\n---\nBody\n", encoding="utf-8")
            (tr / "manifests").mkdir()
            (tr / "manifests" / "skills-manifest.json").write_text(
                json.dumps({"skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}], "presets": []}),
                encoding="utf-8",
            )
            (tr / "manifests" / "third_party_audit.json").write_text(json.dumps({"skills": []}), encoding="utf-8")
            self.assertTrue(any("Root .git refused" in i for i in TRI.audit_tree_hygiene(tr, scope="standalone_release")))
            with self.assertRaises(RuntimeError):
                URM._iter_clean_files(tr, root_for_git=tr, scope="standalone_release")
            self.assertEqual(TRI.audit_tree_hygiene(tr, scope="dev_workspace"), [])

            # audit_installed_project must NOT hash skill tree when .github is discovered inside a managed skill
            proj = Path(td) / "proj"
            sk = proj / ".agents" / "skills" / "alpha"
            (sk / ".github").mkdir(parents=True)
            (sk / "SKILL.md").write_text("---\nname: alpha\ndescription: Skill alpha.\n---\nBody\n", encoding="utf-8")
            (proj / ".agents" / "rules").mkdir(parents=True)
            (proj / ".agents" / "rules" / "language-policy.md").write_text("hi\n", encoding="utf-8")
            ledger = proj / ".agents" / "installed-skills.json"
            ledger.write_text(
                json.dumps({
                    "schema_version": "5.0.0",
                    "managed_skills": [{"skill_name": "alpha", "tree_sha256": "0" * 64}],
                    "managed_instructions": [{"path": "rules/language-policy.md", "sha256": "0" * 64}],
                }),
                encoding="utf-8",
            )
            with patch.object(TRI, "tree_sha256", side_effect=AssertionError("tree_sha256 called on unsafe skill")):
                iss = TRI.audit_installed_project(proj)
            self.assertTrue(any("Forbidden CI directory inside installed skill" in x for x in iss), iss)
            with patch.object(TRI, "_is_reparse_point", side_effect=lambda p: p == proj / ".agents" / "rules"):
                rep_iss = TRI.audit_installed_project(proj)
            self.assertEqual(rep_iss, ["Reparse point refused: rules"])

    def test_scope_detection_worktree_dev_copy_and_untrusted_github(self) -> None:
        import os

        def _seed_min_lib(tr: Path, *, with_all_markers: bool = True) -> None:
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text(
                "---\nname: alpha\ndescription: Skill alpha for scope tests.\n---\nBody\n", encoding="utf-8"
            )
            (tr / "manifests").mkdir(parents=True)
            (tr / "manifests" / "skills-manifest.json").write_text(
                json.dumps({
                    "skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}],
                    "presets": [],
                }),
                encoding="utf-8",
            )
            (tr / "manifests" / "third_party_audit.json").write_text(json.dumps({"skills": []}), encoding="utf-8")
            (tr / ".github" / "workflows").mkdir(parents=True)
            (tr / ".github" / "workflows" / "verify-library.yml").write_text(
                _valid_verify_workflow(),
                encoding="utf-8",
            )
            if with_all_markers:
                (tr / "tools").mkdir(parents=True)
                (tr / "tests").mkdir(parents=True)
                (tr / "tools" / "verify_release.py").write_text("# stub\n", encoding="utf-8")
                (tr / "tests" / "test_release_integrity.py").write_text("# stub\n", encoding="utf-8")
                (tr / ".gitattributes").write_text("* -text\n", encoding="utf-8")
                (tr / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RELEASE_INTEGRITY_SCOPE", None)
            with tempfile.TemporaryDirectory() as td:
                # 1. Git worktree (.git pointer file) -> dev_workspace cleanly & excluded from CHECKSUMS/clean files
                wt = Path(td) / "wt"
                _seed_min_lib(wt, with_all_markers=False)
                (wt / ".git").write_text("gitdir: D:/some repo/.git/worktrees/wt\n", encoding="utf-8")
                self.assertEqual(URM.resolve_default_scope(wt), "dev_workspace")
                self.assertEqual(TRI._default_scope(wt), "dev_workspace")
                self.assertEqual(TRI.audit_tree_hygiene(wt), [])
                rc, msgs = URM.run(apply=True, root=wt)
                self.assertEqual(rc, 0, msgs)
                self.assertNotIn(".git", (wt / "CHECKSUMS.sha256").read_text(encoding="utf-8"))
                self.assertEqual(TRI.verify_internal_checksums(wt, require_present=True), [])
                # Explicit standalone_release rejects root .git file
                self.assertTrue(any("Root .git file refused" in i for i in TRI.audit_tree_hygiene(wt, scope="standalone_release")))
                with self.assertRaises(RuntimeError):
                    URM._iter_clean_files(wt, root_for_git=wt, scope="standalone_release")
                # Corrupt .git pointer file fails closed
                (wt / ".git").write_text("not a valid gitdir pointer\n", encoding="utf-8")
                self.assertEqual(URM.resolve_default_scope(wt), "standalone_release")
                self.assertTrue(TRI.audit_tree_hygiene(wt))

                # 2. Dev copy missing .git with full library markers + valid workflow -> dev_workspace
                dev_copy = Path(td) / "dev_copy"
                _seed_min_lib(dev_copy, with_all_markers=True)
                self.assertEqual(URM.resolve_default_scope(dev_copy), "dev_workspace")
                self.assertEqual(TRI.audit_tree_hygiene(dev_copy), [])
                rc_dc, msgs_dc = URM.run(apply=True, root=dev_copy)
                self.assertEqual(rc_dc, 0, msgs_dc)
                self.assertEqual(TRI.verify_internal_checksums(dev_copy, require_present=True), [])

                # Tampered stray file under .github in dev copy without .git must fail closed as standalone_release
                (dev_copy / ".github" / "stray.txt").write_text("bad\n", encoding="utf-8")
                self.assertEqual(URM.resolve_default_scope(dev_copy), "standalone_release")
                self.assertTrue(TRI.audit_tree_hygiene(dev_copy))

                # 3. Arbitrary folder with .github (missing library markers) is NOT auto-trusted as dev_workspace
                arbitrary = Path(td) / "arbitrary"
                _seed_min_lib(arbitrary, with_all_markers=False)
                self.assertEqual(URM.resolve_default_scope(arbitrary), "standalone_release")
                self.assertTrue(TRI.audit_tree_hygiene(arbitrary))

    def test_r3_04_recursive_github_and_reparse_in_agents_allows_project_root_github(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj"
            sk = proj / ".agents" / "skills" / "alpha"
            sk.mkdir(parents=True)
            (sk / "SKILL.md").write_text("---\nname: alpha\ndescription: Skill alpha.\n---\nBody\n", encoding="utf-8")
            (proj / ".agents" / "rules").mkdir(parents=True)
            (proj / ".agents" / "rules" / "language-policy.md").write_text("lang\n", encoding="utf-8")
            (proj / ".agents" / "policies").mkdir(parents=True)
            (proj / ".agents" / "policies" / "skill-routing.md").write_text("route\n", encoding="utf-8")
            # Legitimate project-root .github/workflows/ci.yml must NEVER break audit_installed_project
            (proj / ".github" / "workflows").mkdir(parents=True)
            (proj / ".github" / "workflows" / "ci.yml").write_text("name: Proj CI\n", encoding="utf-8")
            ledger = proj / ".agents" / "installed-skills.json"
            ledger.write_text(
                json.dumps({
                    "schema_version": "5.0.0",
                    "managed_skills": [{"skill_name": "alpha", "tree_sha256": TRI.tree_sha256(sk)}],
                    "managed_instructions": [
                        {"path": "rules/language-policy.md", "sha256": TRI.sha256_file(proj / ".agents" / "rules" / "language-policy.md")},
                        {"path": "policies/skill-routing.md", "sha256": TRI.sha256_file(proj / ".agents" / "policies" / "skill-routing.md")},
                    ],
                }),
                encoding="utf-8",
            )
            self.assertEqual(TRI.audit_installed_project(proj), [])

            # Nested & case-varied .github dirs/files inside .agents/ must all be flagged
            (proj / ".agents" / "rules" / ".GITHUB").mkdir()
            (proj / ".agents" / "deep" / "nested" / ".GitHub" / "workflows").mkdir(parents=True)
            (proj / ".agents" / "deep" / "nested" / ".GitHub" / "workflows" / "x.yml").write_text("bad\n", encoding="utf-8")
            (proj / ".agents" / "policies" / ".github").write_text("stray file\n", encoding="utf-8")
            (proj / ".agents" / "skills" / "unmanaged" / ".GitHub").mkdir(parents=True)
            iss = TRI.audit_installed_project(proj)
            joined = "\n".join(iss)
            self.assertIn("rules/.GITHUB", joined)
            self.assertIn("deep/nested/.GitHub", joined)
            self.assertIn("policies/.github", joined)
            self.assertIn("skills/unmanaged/.GitHub", joined)

            # Reparse point inside .agents/ (non-skill dir) must be flagged safely without descending
            with patch.object(TRI, "_is_reparse_point", side_effect=lambda p: p == proj / ".agents" / "deep"):
                rep_iss = TRI.audit_installed_project(proj)
            self.assertTrue(any("Reparse point refused inside .agents/: deep" in x for x in rep_iss), rep_iss)

            # Top-level case-varied .GITHUB dir or file inside .agents/ (relevant on case-sensitive Linux) must be flagged
            top_gh_proj = Path(td) / "top_gh_proj"
            sk2 = top_gh_proj / ".agents" / "skills" / "alpha"
            sk2.mkdir(parents=True)
            (sk2 / "SKILL.md").write_text("---\nname: alpha\ndescription: Skill alpha.\n---\nBody\n", encoding="utf-8")
            (top_gh_proj / ".agents" / "installed-skills.json").write_text(
                json.dumps({"schema_version": "5.0.0", "managed_skills": [{"skill_name": "alpha", "tree_sha256": TRI.tree_sha256(sk2)}]}),
                encoding="utf-8",
            )
            (top_gh_proj / ".agents" / ".GITHUB").mkdir()
            top_iss = TRI.audit_installed_project(top_gh_proj)
            self.assertTrue(any("Forbidden CI" in x and ".GITHUB" in x for x in top_iss), top_iss)



if __name__ == "__main__":
    unittest.main()
