"""Offline tests for shared language policy, dual-agent rule install, and safe -Upgrade / statuses."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "use-skills.ps1"
ENGINE = ROOT / "tools" / "use-skills.ps1"
MANIFEST = ROOT / "manifests" / "skills-manifest.json"
SKILLS = ROOT / "skills"
POLICIES = ROOT / "policies"


def run_ps(cmd_args: list[str], timeout: int = 45) -> subprocess.CompletedProcess[str]:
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


def find_committed_tx_id(proj: Path) -> str:
    tx_root = proj / ".agents-tx"
    for p in sorted(tx_root.iterdir()):
        if p.is_dir() and (p / "journal.json").is_file():
            j = json.loads((p / "journal.json").read_text(encoding="utf-8"))
            if j.get("phase") == "committed":
                tx_id = j["tx_id"]
    return tx_id


class TestLanguagePolicyAndEvalSuite(unittest.TestCase):
    def test_single_source_policy_and_root_agents_md(self) -> None:
        pol = POLICIES / "language-policy.md"
        route_pol = POLICIES / "skill-routing.md"
        agents = ROOT / "AGENTS.md"
        self.assertTrue(pol.is_file())
        self.assertTrue(route_pol.is_file())
        self.assertTrue(agents.is_file())
        pol_txt = pol.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        agents_txt = agents.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertLessEqual(len(pol.read_bytes()), 1200)
        self.assertLessEqual(len(agents.read_bytes()), 1536)
        self.assertIn("<!-- personal-ai-skills-library:language-policy:start -->", agents_txt)
        self.assertIn("<!-- personal-ai-skills-library:language-policy:end -->", agents_txt)
        self.assertIn("<!-- personal-ai-skills-library:skill-routing:start -->", agents_txt)
        self.assertIn(".agents/policies/skill-routing.md", agents_txt)
        self.assertIn(pol_txt, agents_txt)
        # Ensure policy text is not duplicated inside any of the 34 SKILL.md files
        for sm in sorted(SKILLS.glob("*/SKILL.md")):
            txt = sm.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("personal-ai-skills-library:language-policy", txt, sm.parent.name)
            self.assertNotIn("Do not duplicate the full answer in both languages", txt, sm.parent.name)

    def test_language_policy_eval_suite_locked_and_disjoint(self) -> None:
        evals = ROOT / "evals"
        ev_file = evals / "RC3_LANGUAGE_POLICY_EVALS.json"
        sha_file = evals / "RC3_LANGUAGE_POLICY_EVALS.sha256"
        self.assertTrue(ev_file.is_file() and sha_file.is_file())
        actual = hashlib.sha256(ev_file.read_bytes()).hexdigest().lower()
        expected = sha_file.read_text(encoding="utf-8").strip().split()[0].lower()
        self.assertEqual(actual, expected)
        data = json.loads(ev_file.read_text(encoding="utf-8"))
        self.assertGreaterEqual(data["total"], 30)
        self.assertEqual(len(data["items"]), data["total"])
        self.assertEqual(data["overlap_with_existing_evals"], 0)
        required_cats = {
            "natural_vi", "vi_abbrev", "vi_no_diacritics", "en_prompt", "mixed_en_vi",
            "code_prompt", "technical_terms", "academic_writing", "research",
            "continual_learning", "esp32", "stm32", "fpga", "explicit_en",
            "explicit_vi", "en_paper_vi_note", "negative_activation",
        }
        present_cats = {x["category"] for x in data["items"]}
        self.assertTrue(required_cats.issubset(present_cats), required_cats - present_cats)
        # Confirm 0 overlap with Locked92 / Holdout30 / V5_48 / Supplementary24
        seen = set()
        for fn in ("eval_91_prompts_unified.json", "rc3_holdout_prompts.json", "RC3_SUPPLEMENTARY_EVALS.json"):
            d = json.loads((evals / fn).read_text(encoding="utf-8"))
            for r in d.get("items") or d.get("prompts") or []:
                seen.add((r.get("prompt") or r.get("query") or "").strip().lower())
        for line in (evals / "V5_48_prompts.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                seen.add((r.get("prompt") or r.get("query") or "").strip().lower())
        for item in data["items"]:
            self.assertNotIn(item["prompt"].strip().lower(), seen, item["id"])


class TestInstallerPolicyAndUpgrade(unittest.TestCase):
    def test_dual_agent_policy_install_verify_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_policy"
            proj.mkdir()
            p_prev = run_ps(["-File", str(LAUNCHER), "-Preset", "continual-learning", "-Target", str(proj), "-Preview", "-SkipGitExclude"])
            self.assertEqual(p_prev.returncode, 0, p_prev.stdout + p_prev.stderr)
            self.assertEqual(list(proj.iterdir()), [])

            p_inst = run_ps(["-File", str(LAUNCHER), "-Preset", "continual-learning", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)
            self.assertTrue((proj / "AGENTS.md").is_file())
            self.assertTrue((proj / ".agents" / "rules" / "language-policy.md").is_file())
            self.assertTrue((proj / ".agents" / "policies" / "skill-routing.md").is_file())
            self.assertEqual((proj / "AGENTS.md").read_bytes(), (ROOT / "AGENTS.md").read_bytes())
            self.assertEqual(
                (proj / ".agents" / "policies" / "skill-routing.md").read_text(encoding="utf-8").replace("\r\n", "\n"),
                (POLICIES / "skill-routing.md").read_text(encoding="utf-8").replace("\r\n", "\n"),
            )

            p_ver = run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj)])
            self.assertEqual(p_ver.returncode, 0, p_ver.stdout + p_ver.stderr)
            self.assertIn("UP-TO-DATE", p_ver.stdout)
            self.assertIn("AGENTS.md", p_ver.stdout)
            self.assertIn("rules/language-policy.md", p_ver.stdout)
            self.assertIn("policies/skill-routing.md", p_ver.stdout)

            tx_id = find_committed_tx_id(proj)
            p_rb = run_ps(["-File", str(LAUNCHER), "-Rollback", tx_id, "-Target", str(proj)])
            self.assertEqual(p_rb.returncode, 0, p_rb.stdout + p_rb.stderr)
            self.assertFalse((proj / "AGENTS.md").exists())
            self.assertFalse((proj / ".agents").exists())

    def test_preserves_existing_user_agents_md(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_user_agents"
            proj.mkdir()
            user_text = "# Custom Project Rules\nDo not modify this file.\n"
            (proj / "AGENTS.md").write_text(user_text, encoding="utf-8")

            p_inst = run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)
            self.assertIn("PRESERVE existing user AGENTS.md", p_inst.stdout)
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), user_text)
            self.assertTrue((proj / ".agents" / "rules" / "language-policy.md").is_file())
            self.assertTrue((proj / ".agents" / "policies" / "skill-routing.md").is_file())
            ledger = json.loads((proj / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            inst_paths = [r["path"] for r in ledger.get("managed_instructions", [])]
            self.assertNotIn("AGENTS.md", inst_paths)
            self.assertIn("rules/language-policy.md", inst_paths)
            self.assertIn("policies/skill-routing.md", inst_paths)

    def test_statuses_and_safe_upgrade_from_rc3_original(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = root / "proj_upgrade"
            # Install fresh with current manifest first (no policy to simulate older RC3 layout)
            p_inst = run_ps(["-File", str(ENGINE), "-ManifestPath", str(MANIFEST), "-SkillsRoot", str(SKILLS),
                             "-Preset", "debugging", "-Target", str(proj), "-SkipGitExclude", "-SkipLanguagePolicy"])
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)

            # Simulate older V5.0-RC3 release_version in ledger + missing policy
            ledger_path = proj / ".agents" / "installed-skills.json"
            led = json.loads(ledger_path.read_text(encoding="utf-8"))
            for row in led["managed_skills"]:
                row["release_version"] = "V5.0-RC3"
                row["tree_sha256"] = "0" * 64
            # Also match live dir? No, make an outdated mock: alter one file? Better: simulate OUTDATED
            # where disk hash matches ledger hash ("old release") while manifest has a newer hash.
            old_m = json.loads(MANIFEST.read_text(encoding="utf-8"))
            old_skills_root = root / "old_skills"
            shutil.copytree(SKILLS / "plan-first-debugger", old_skills_root / "plan-first-debugger")
            shutil.copytree(SKILLS / "token-budget-guard", old_skills_root / "token-budget-guard")
            (old_skills_root / "plan-first-debugger" / "OLD_MARKER.txt").write_text("rc3\n", encoding="utf-8")

            def tree_hash(d: Path) -> str:
                files = sorted((f.relative_to(d).as_posix(), hashlib.sha256(f.read_bytes()).hexdigest()) for f in d.rglob("*") if f.is_file())
                return hashlib.sha256("".join(f"{r}:{h}\n" for r, h in files).encode("utf-8")).hexdigest()

            old_pfd_h = tree_hash(old_skills_root / "plan-first-debugger")
            old_tbg_h = tree_hash(old_skills_root / "token-budget-guard")
            old_m["library_version"] = "V5.0-RC3"
            for s in old_m["skills"]:
                if s["skill_name"] == "plan-first-debugger":
                    s["checksum"] = old_pfd_h
                    s["verification_evidence"]["skill_tree_sha256"] = old_pfd_h
                    s["verification_evidence"]["release_version"] = "V5.0-RC3"
                elif s["skill_name"] == "token-budget-guard":
                    s["verification_evidence"]["release_version"] = "V5.0-RC3"
            old_manifest_path = root / "old_manifest.json"
            old_manifest_path.write_text(json.dumps(old_m), encoding="utf-8")

            proj2 = root / "proj_rc3_to_hardened"
            p_old = run_ps(["-File", str(ENGINE), "-ManifestPath", str(old_manifest_path), "-SkillsRoot", str(old_skills_root),
                            "-Preset", "debugging", "-Target", str(proj2), "-SkipGitExclude", "-SkipLanguagePolicy"])
            self.assertEqual(p_old.returncode, 0, p_old.stdout + p_old.stderr)

            # Verify from Hardened must flag OUTDATED
            p_ver_out = run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj2)])
            self.assertNotEqual(p_ver_out.returncode, 0)
            self.assertIn("OUTDATED", p_ver_out.stdout + p_ver_out.stderr)

            # Normal install without -Upgrade prints SKIP [OUTDATED] and preserves old file
            p_skip = run_ps(["-File", str(LAUNCHER), "-Preset", "debugging", "-Target", str(proj2), "-SkipGitExclude"])
            self.assertEqual(p_skip.returncode, 0, p_skip.stdout + p_skip.stderr)
            self.assertIn("SKIP [OUTDATED]", p_skip.stdout)
            self.assertTrue((proj2 / ".agents" / "skills" / "plan-first-debugger" / "OLD_MARKER.txt").is_file())
            tx_after_skip = find_committed_tx_id(proj2)

            # -Upgrade -Preview makes 0 mutations
            p_up_prev = run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj2), "-Preview", "-SkipGitExclude"])
            self.assertEqual(p_up_prev.returncode, 0, p_up_prev.stdout + p_up_prev.stderr)
            self.assertIn("UPGRADE", p_up_prev.stdout)
            self.assertTrue((proj2 / ".agents" / "skills" / "plan-first-debugger" / "OLD_MARKER.txt").is_file())

            # -Upgrade upgrades cleanly, installs policy, and passes -Verify
            p_up = run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj2), "-SkipGitExclude"])
            self.assertEqual(p_up.returncode, 0, p_up.stdout + p_up.stderr)
            self.assertFalse((proj2 / ".agents" / "skills" / "plan-first-debugger" / "OLD_MARKER.txt").exists())
            self.assertTrue((proj2 / "AGENTS.md").is_file())
            self.assertTrue((proj2 / ".agents" / "policies" / "skill-routing.md").is_file())
            p_ver_ok = run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj2)])
            self.assertEqual(p_ver_ok.returncode, 0, p_ver_ok.stdout + p_ver_ok.stderr)
            self.assertIn("UP-TO-DATE", p_ver_ok.stdout)
            self.assertIn("policies/skill-routing.md", p_ver_ok.stdout)

            # Rollback upgrade tx restores previous RC3 skill state cleanly; rolling back prior install tx removes policy too
            tx_id = find_committed_tx_id(proj2)
            p_rb = run_ps(["-File", str(LAUNCHER), "-Rollback", tx_id, "-Target", str(proj2)])
            self.assertEqual(p_rb.returncode, 0, p_rb.stdout + p_rb.stderr)
            self.assertTrue((proj2 / ".agents" / "skills" / "plan-first-debugger" / "OLD_MARKER.txt").is_file())
            p_rb_skip = run_ps(["-File", str(LAUNCHER), "-Rollback", tx_after_skip, "-Target", str(proj2)])
            self.assertEqual(p_rb_skip.returncode, 0, p_rb_skip.stdout + p_rb_skip.stderr)
            self.assertFalse((proj2 / ".agents" / "policies" / "skill-routing.md").exists())
            self.assertFalse((proj2 / "AGENTS.md").exists())

    def test_unmanaged_v4_1_conflict_and_modified_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_v41"
            unmanaged = proj / ".agents" / "skills" / "first-principles-tutor"
            unmanaged.mkdir(parents=True)
            (unmanaged / "SKILL.md").write_text("v4.1 user copy\n", encoding="utf-8")

            p_conf = run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Target", str(proj), "-SkipGitExclude"])
            self.assertNotEqual(p_conf.returncode, 0)
            self.assertIn("CONFLICT [UNMANAGED]", p_conf.stdout + p_conf.stderr)

            # Modified managed skill preserved without -Force
            proj_mod = Path(td) / "proj_mod"
            p_i = run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Target", str(proj_mod), "-SkipGitExclude"])
            self.assertEqual(p_i.returncode, 0, p_i.stdout + p_i.stderr)
            (proj_mod / ".agents" / "skills" / "first-principles-tutor" / "USER_NOTE.txt").write_text("keep\n", encoding="utf-8")
            p_up = run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj_mod), "-SkipGitExclude"])
            self.assertEqual(p_up.returncode, 0, p_up.stdout + p_up.stderr)
            self.assertIn("MODIFIED", p_up.stdout + p_up.stderr)
            self.assertTrue((proj_mod / ".agents" / "skills" / "first-principles-tutor" / "USER_NOTE.txt").is_file())
            p_v = run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj_mod)])
            self.assertNotEqual(p_v.returncode, 0)
            self.assertIn("MODIFIED", p_v.stdout + p_v.stderr)


if __name__ == "__main__":
    unittest.main()
