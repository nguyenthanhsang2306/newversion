"""Portable V5.1.1-Hardened -> V5.2.0 migration, rollback, and compatibility tests (<25 KB)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "use-skills.ps1"
MANIFEST = ROOT / "manifests" / "skills-manifest.json"
PRESETS = ROOT / "presets" / "presets-index.json"


def _resolve_ps() -> str | None:
    for exe in ("powershell.exe", "powershell", "pwsh"):
        found = shutil.which(exe)
        if found:
            return found
    return None


def _run_ps(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str] | None:
    exe = _resolve_ps()
    if not exe:
        return None
    return subprocess.run(
        [exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )


def _build_synthetic_v511_source(src_dir: Path) -> Path:
    """Create a portable minimal V5.1.1-Hardened library mirror without external drive dependencies."""
    (src_dir / "manifests").mkdir(parents=True, exist_ok=True)
    (src_dir / "presets").mkdir(parents=True, exist_ok=True)
    (src_dir / "policies").mkdir(parents=True, exist_ok=True)
    (src_dir / "tools").mkdir(parents=True, exist_ok=True)
    (src_dir / "skills").mkdir(parents=True, exist_ok=True)

    shutil.copy2(ROOT / "use-skills.ps1", src_dir / "use-skills.ps1")
    shutil.copy2(ROOT / "AGENTS.md", src_dir / "AGENTS.md")
    shutil.copy2(ROOT / "tools" / "use-skills.ps1", src_dir / "tools" / "use-skills.ps1")
    shutil.copytree(ROOT / "policies", src_dir / "policies", dirs_exist_ok=True)
    shutil.copy2(PRESETS, src_dir / "presets" / "presets-index.json")

    for sname in ("first-principles-tutor", "token-budget-guard"):
        shutil.copytree(ROOT / "skills" / sname, src_dir / "skills" / sname, dirs_exist_ok=True)
        # Simulate V5.1.1-Hardened differing content cleanly so upgrade sees OUTDATED
        sk_md = src_dir / "skills" / sname / "SKILL.md"
        sk_md.write_text(sk_md.read_text(encoding="utf-8") + "\n<!-- V5.1.1-Hardened baseline marker -->\n", encoding="utf-8")

    # Compute SHA-256 matching V5.2 test_release_integrity tree hash helper
    sys.path.insert(0, str(ROOT / "tests"))
    import test_release_integrity as tri  # noqa: E402

    m_data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    m_data["library_version"] = "V5.1.1-Hardened"
    for sk in m_data["skills"]:
        sk["verification_evidence"]["release_version"] = "V5.1.1-Hardened"
        if sk["skill_name"] in ("first-principles-tutor", "token-budget-guard"):
            h = tri.tree_sha256(src_dir / "skills" / sk["skill_name"])
            sk["checksum"] = h
            sk["verification_evidence"]["skill_tree_sha256"] = h
    (src_dir / "manifests" / "skills-manifest.json").write_text(json.dumps(m_data, indent=2), encoding="utf-8")
    return src_dir / "use-skills.ps1"


class TestV52MigrationAndCompat(unittest.TestCase):
    def test_inventory_and_version_freeze(self) -> None:
        m = json.loads(MANIFEST.read_text(encoding="utf-8"))
        p = json.loads(PRESETS.read_text(encoding="utf-8"))
        self.assertEqual(m["library_version"], "V5.2.0")
        self.assertEqual(p["release_version"], "V5.2.0")
        self.assertEqual(len(m["skills"]), 34)
        self.assertEqual(len(m["presets"]), 25)
        self.assertEqual(len([a for x in m["presets"] for a in x["aliases"]]), 14)
        self.assertEqual(len(m["legacy_v4_1_presets"]), 11)
        names = {s["skill_name"] for s in m["skills"]}
        self.assertNotIn("android-adb-device-ops", names)

    def test_v511_to_v520_upgrade_rollback_and_user_preservation(self) -> None:
        if _resolve_ps() is None:
            self.skipTest("PowerShell not available on host")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            v511_env = os.environ.get("V511_BASELINE_DIR")
            if v511_env and Path(v511_env, "use-skills.ps1").is_file():
                v511_launcher = Path(v511_env) / "use-skills.ps1"
            else:
                v511_launcher = _build_synthetic_v511_source(root / "v511_src")

            proj = root / "user_proj"
            proj.mkdir()
            # Pre-seed user-modified AGENTS.md & custom project skill
            user_agents = proj / "AGENTS.md"
            user_agents.write_text("# User Custom Agents\nKeep this untouched always.\n", encoding="utf-8")
            custom_skill = proj / ".agents" / "skills" / "my-local-lab-skill"
            custom_skill.mkdir(parents=True)
            (custom_skill / "SKILL.md").write_text("---\nname: my-local-lab-skill\ndescription: Custom user skill.\n---\n", encoding="utf-8")

            # 1. Install from V5.1.1 baseline
            r_inst = _run_ps(["-File", str(v511_launcher), "-Preset", "academic-study", "-Target", str(proj), "-SkipGitExclude"])
            self.assertIsNotNone(r_inst)
            assert r_inst is not None
            self.assertEqual(r_inst.returncode, 0, r_inst.stdout + r_inst.stderr)
            self.assertIn("Keep this untouched always.", user_agents.read_text(encoding="utf-8"))

            # User customizes an installed skill file too (MODIFIED must stay untouched without -Force)
            user_ref = proj / ".agents" / "skills" / "first-principles-tutor" / "user_note.txt"
            user_ref.write_text("my custom note", encoding="utf-8")

            # 2. Verify OUTDATED against V5.2.0 (without -Force, user MODIFIED skill & AGENTS.md stay protected)
            r_ver1 = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj)])
            assert r_ver1 is not None
            ver1_out = r_ver1.stdout + r_ver1.stderr
            self.assertIn("WARNING: OUTDATED", ver1_out)
            self.assertIn("WARNING: MODIFIED first-principles-tutor", ver1_out)

            # 3. Preview then Upgrade to V5.2.0 (preserving modified skill & AGENTS.md)
            r_prev = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj), "-Preview", "-SkipGitExclude"])
            assert r_prev is not None
            self.assertEqual(r_prev.returncode, 0, r_prev.stdout + r_prev.stderr)
            r_up = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj), "-SkipGitExclude"])
            assert r_up is not None
            self.assertEqual(r_up.returncode, 0, r_up.stdout + r_up.stderr)
            up_out = r_up.stdout + r_up.stderr

            # Verify user AGENTS.md and unmanaged skill preserved
            self.assertIn("Keep this untouched always.", user_agents.read_text(encoding="utf-8"))
            self.assertTrue((custom_skill / "SKILL.md").is_file())
            self.assertEqual(user_ref.read_text(encoding="utf-8"), "my custom note")

            # token-budget-guard should be upgraded to V5.2.0
            led = json.loads((proj / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            by_name = {s["skill_name"]: s for s in led["managed_skills"]}
            self.assertEqual(by_name["token-budget-guard"]["release_version"], "V5.2.0")

            # 4. Rollback using emitted transaction ID (COMMITTED <txId>)
            m_tx = re.search(r"COMMITTED\s+([A-Za-z0-9_-]+)", up_out)
            self.assertIsNotNone(m_tx, f"Missing COMMITTED txId in output: {up_out}")
            assert m_tx is not None
            tx_id = m_tx.group(1)

            r_rb = _run_ps(["-File", str(LAUNCHER), "-Rollback", tx_id, "-Target", str(proj)])
            assert r_rb is not None
            self.assertEqual(r_rb.returncode, 0, r_rb.stdout + r_rb.stderr)
            led_after = json.loads((proj / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            by_after = {s["skill_name"]: s for s in led_after["managed_skills"]}
            self.assertEqual(by_after["token-budget-guard"]["release_version"], "V5.1.1-Hardened")

    def test_global_rejected_and_android_stays_retired(self) -> None:
        if _resolve_ps() is None:
            self.skipTest("PowerShell not available on host")
        r_glob = _run_ps(["-File", str(LAUNCHER), "-Skill", "pdf", "-Global"])
        assert r_glob is not None
        self.assertNotEqual(r_glob.returncode, 0)
        self.assertIn("-Global is disabled", r_glob.stdout + r_glob.stderr)
        with tempfile.TemporaryDirectory() as td:
            r_and = _run_ps(["-File", str(LAUNCHER), "-Skill", "android-adb-device-ops", "-Target", td, "-SkipGitExclude"])
            assert r_and is not None
            self.assertNotEqual(r_and.returncode, 0)


if __name__ == "__main__":
    unittest.main()
