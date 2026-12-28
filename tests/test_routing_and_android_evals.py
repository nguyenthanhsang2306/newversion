"""Validation, disjointness, scoped retired-skill exemption, and offline routing checks for evals."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS_DIR = ROOT / "evals"
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
ROUTING_POLICY_PATH = ROOT / "policies" / "skill-routing.md"
LANGUAGE_POLICY_PATH = ROOT / "policies" / "language-policy.md"
AGENTS_PATH = ROOT / "AGENTS.md"
TOOLS_DIR = ROOT / "tools"
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"

for _p in (TOOLS_DIR, DSB_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import research_planner as RP  # noqa: E402
import verify_eval_locks as VEL  # noqa: E402


def _norm_prompt(text: str) -> str:
    return " ".join(text.casefold().split())


def _extract_historical_prompts() -> set[str]:
    prompts: set[str] = set()
    files = (
        "eval_91_prompts_unified.json",
        "rc3_holdout_prompts.json",
        "V5_48_prompts.jsonl",
        "RC3_SUPPLEMENTARY_EVALS.json",
        "RC3_LANGUAGE_POLICY_EVALS.json",
        "DOMAIN_BUILDER_DISCOVERY_EVALS.json",
        "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json",
    )
    for name in files:
        fp = EVALS_DIR / name
        if fp.suffix == ".jsonl":
            for raw in fp.read_text(encoding="utf-8").splitlines():
                if not raw.strip():
                    continue
                obj = json.loads(raw)
                for key in ("prompt", "query", "input_prompt"):
                    val = obj.get(key)
                    if isinstance(val, str) and val.strip():
                        prompts.add(_norm_prompt(val))
            continue
        data = json.loads(fp.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else next(
            (data[k] for k in ("prompts", "cases", "items", "evals") if isinstance(data.get(k), list)),
            [],
        )
        for row in rows:
            if not isinstance(row, dict):
                continue
            for key in ("prompt", "query", "input_prompt"):
                val = row.get(key)
                if isinstance(val, str) and val.strip():
                    prompts.add(_norm_prompt(val))
    return prompts


class TestV51RoutingAndAndroidEvals(unittest.TestCase):
    """Split checks: structural lock/disjointness vs offline research_planner heuristics (live 34-skill LLM evals NOT TESTED)."""

    def test_structural_sha256_lock_schema_and_disjointness(self) -> None:
        eval_file = EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.json"
        sha_file = EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.sha256"
        self.assertTrue(eval_file.is_file())
        self.assertTrue(sha_file.is_file())
        expected_sha = sha_file.read_text(encoding="utf-8").strip().split()[0].lower()
        actual_sha = hashlib.sha256(eval_file.read_bytes()).hexdigest().lower()
        self.assertEqual(actual_sha, expected_sha, "V5_ROUTING_AND_ANDROID_EVALS.json SHA-256 mismatch")

        payload = json.loads(eval_file.read_text(encoding="utf-8"))
        self.assertEqual(payload["release_version"], "V5.1-Hardened")
        cases = payload["cases"]
        self.assertEqual(len(cases), 28)

        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        skill_names = {s["skill_name"] for s in manifest["skills"]}
        historical = _extract_historical_prompts()
        self.assertGreater(len(historical), 250)

        exempt_primary = VEL.RETIRED_EVAL_PRIMARY_CASE_IDS.get(eval_file.name, frozenset())
        exempt_neg = VEL.RETIRED_EVAL_NEGATIVE_CASE_IDS.get(eval_file.name, frozenset())
        seen_ids: set[str] = set()
        seen_prompts: set[str] = set()
        for c in cases:
            cid = c["id"]
            self.assertNotIn(cid, seen_ids)
            seen_ids.add(cid)
            np = _norm_prompt(c["prompt"])
            self.assertTrue(np)
            self.assertNotIn(np, seen_prompts, f"Duplicate prompt in {cid}")
            self.assertNotIn(np, historical, f"Overlap with historical evals in {cid}")
            seen_prompts.add(np)
            exp = c["expected_primary"]
            if not (exp in VEL.RETIRED_SKILLS and cid in exempt_primary):
                self.assertIn(exp, skill_names, f"{cid}: {exp}")
            for neg in c["negative_skills"]:
                if not (neg in VEL.RETIRED_SKILLS and cid in exempt_neg):
                    self.assertIn(neg, skill_names, f"{cid}: {neg}")

    def test_offline_research_planner_routing_behavior(self) -> None:
        # Offline behavioral check covers domain-skill-builder applicability & heuristic sibling safety only;
        # full 34-skill primary selection & refusal restraint require live LLM discovery evals (NOT TESTED).
        cases = json.loads((EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.json").read_text(encoding="utf-8"))["cases"]
        for c in cases:
            cid = c["id"]
            routed = RP.select_depth_and_route(c["prompt"])
            if c["builder_expected"]:
                self.assertTrue(routed["should_activate_builder"], f"{cid} failed to activate domain-skill-builder")
            else:
                self.assertFalse(
                    routed["should_activate_builder"],
                    f"{cid} unexpectedly activated domain-skill-builder for {c['expected_primary']}: {routed}",
                )
            # R1-05: Ensure domain-specific substring collisions (e.g. 'banking' vs 'anki') do not misroute siblings.
            if cid == "RND-25":
                self.assertNotEqual(routed.get("suggested_sibling_skill"), "exam-and-lab-strategist")

    def test_routing_policy_synced_in_agents_and_covers_all_clusters(self) -> None:
        policy = ROUTING_POLICY_PATH.read_text(encoding="utf-8").strip()
        lang_pol = LANGUAGE_POLICY_PATH.read_text(encoding="utf-8").strip()
        agents = AGENTS_PATH.read_text(encoding="utf-8")
        self.assertLessEqual(AGENTS_PATH.stat().st_size, 1536, "AGENTS.md must stay compact (<= 1.5 KB)")
        self.assertIn("<!-- personal-ai-skills-library:language-policy:start -->", agents)
        self.assertIn("<!-- personal-ai-skills-library:language-policy:end -->", agents)
        self.assertIn("<!-- personal-ai-skills-library:skill-routing:start -->", agents)
        self.assertIn("<!-- personal-ai-skills-library:skill-routing:end -->", agents)
        self.assertIn(lang_pol, agents)
        self.assertIn(".agents/policies/skill-routing.md", agents)
        self.assertIn("policies/skill-routing.md", agents)
        self.assertNotIn("| Cluster | Primary Skill |", agents)
        self.assertNotIn("android-adb-device-ops", agents)
        self.assertNotIn("android-adb-device-ops", policy)
        for kw in ("Overleaf", "ICML", "ICLR", "CVPR", "Springer"):
            self.assertIn(kw, policy)
        for required_slug in (
            "skill-architect",
            "domain-skill-builder",
            "docx",
            "pdf",
            "pptx",
            "xlsx",
            "academic-report-and-paper-writer",
            "latex-paper-workflow",
            "technical-writing",
            "scientific-research-methodology",
            "scientific-dl-experiment-rigor",
            "paper-dissector-reproducer",
            "embedded-bringup",
            "esp32-firmware",
            "stm32-firmware",
            "rtl-systemverilog-mentor",
            "sim-to-real-edge-ai",
        ):
            self.assertIn(required_slug, policy)

    def test_v51_holdout_locked_offline_schema_disjointness_and_routing_restraint(self) -> None:
        hold_file = EVALS_DIR / "V51_ROUTING_HOLDOUT_EVALS.json"
        sha_file = EVALS_DIR / "V51_ROUTING_HOLDOUT_EVALS.sha256"
        self.assertTrue(hold_file.is_file())
        self.assertTrue(sha_file.is_file())
        expected_sha = sha_file.read_text(encoding="utf-8").strip().split()[0].lower()
        actual_sha = hashlib.sha256(hold_file.read_bytes()).hexdigest().lower()
        self.assertEqual(actual_sha, expected_sha, "V51_ROUTING_HOLDOUT_EVALS.json SHA-256 mismatch")

        payload = json.loads(hold_file.read_text(encoding="utf-8"))
        self.assertEqual(payload["dataset_id"], "V51_ROUTING_HOLDOUT_EVALS")
        self.assertEqual(payload["evaluation_status"], "LOCKED_OFFLINE_ONLY")
        self.assertIs(payload["blind_holdout"], False)
        cases = payload["cases"]
        self.assertEqual(len(cases), 28)

        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        skill_names = {s["skill_name"] for s in manifest["skills"]}
        historical = _extract_historical_prompts()
        v51_prior = {
            _norm_prompt(c["prompt"])
            for c in json.loads((EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.json").read_text(encoding="utf-8"))["cases"]
        }
        prior_all = historical | v51_prior

        exempt_primary = VEL.RETIRED_EVAL_PRIMARY_CASE_IDS.get(hold_file.name, frozenset())
        exempt_neg = VEL.RETIRED_EVAL_NEGATIVE_CASE_IDS.get(hold_file.name, frozenset())
        seen_ids: set[str] = set()
        seen_prompts: set[str] = set()
        for c in cases:
            cid = c["id"]
            self.assertNotIn(cid, seen_ids)
            seen_ids.add(cid)
            self.assertIs(type(c["builder_expected"]), bool, cid)
            self.assertIs(type(c["restraint_expected"]), bool, cid)
            self.assertIn(c["language"], ("en", "vi"), cid)
            self.assertTrue(isinstance(c["routing_cluster"], str) and c["routing_cluster"].strip(), cid)
            np = _norm_prompt(c["prompt"])
            self.assertTrue(np)
            self.assertNotIn(np, seen_prompts, f"Duplicate holdout prompt in {cid}")
            self.assertNotIn(np, prior_all, f"Holdout overlaps historical evals in {cid}")
            seen_prompts.add(np)
            # Natural-language holdout must avoid naming skill slugs (allow file extensions like '.docx').
            for slug in (skill_names | VEL.RETIRED_SKILLS):
                self.assertIsNone(
                    re.search(rf"(?<![.\w-]){re.escape(slug)}(?![\w-])", np),
                    f"Skill slug {slug!r} leaked into prompt {cid}",
                )
            if c.get("is_negative") is True:
                self.assertIsNone(c["expected_primary"])
            else:
                exp = c["expected_primary"]
                if not (exp in VEL.RETIRED_SKILLS and cid in exempt_primary):
                    self.assertIn(exp, skill_names, cid)
                self.assertNotIn(exp, c["negative_skills"])
            self.assertTrue(c["negative_skills"], cid)
            for neg in c["negative_skills"]:
                if not (neg in VEL.RETIRED_SKILLS and cid in exempt_neg):
                    self.assertIn(neg, skill_names, cid)
            routed = RP.select_depth_and_route(c["prompt"])
            self.assertFalse(routed["should_activate_builder"], f"{cid} unexpectedly activated builder: {routed}")
            # Documented post-lock offline heuristic boundary (R2-18, intentionally un-tuned):
            # HLD-24 contains 'debug-signed', causing offline sibling hint 'plan-first-debugger'.
            if cid in ("HLD-26", "HLD-27", "HLD-28"):
                self.assertNotEqual(routed.get("suggested_sibling_skill"), "android-adb-device-ops", cid)
        self.assertEqual(seen_ids, {f"HLD-{i:02d}" for i in range(1, 29)})

    def test_r2_16_and_r2_17_holdout_lock_and_strict_schema_enforcement(self) -> None:
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            syn = Path(td) / "syn"
            shutil.copytree(EVALS_DIR, syn / "evals")
            (syn / "manifests").mkdir()
            shutil.copy2(MANIFEST_PATH, syn / "manifests" / "skills-manifest.json")
            self.assertTrue(VEL.check_eval_locks(syn)["passed"])
            self.assertTrue(VEL.check_eval_schemas(syn)["passed"])

            # Coordinated edit of V51 holdout AND its sidecar lock must still fail pinned baseline check.
            h_p = syn / "evals" / "V51_ROUTING_HOLDOUT_EVALS.json"
            h_sha = syn / "evals" / "V51_ROUTING_HOLDOUT_EVALS.sha256"
            h_orig = h_p.read_bytes()
            h_data = json.loads(h_orig.decode("utf-8"))
            h_data["cases"][0]["prompt"] = "Mutated coordinated holdout prompt"
            h_p.write_text(json.dumps(h_data, indent=2), encoding="utf-8")
            h_sha.write_text(f"{hashlib.sha256(h_p.read_bytes()).hexdigest().lower()}  {h_p.name}\n", encoding="utf-8")
            r_tamper = VEL.check_eval_locks(syn)
            self.assertFalse(r_tamper["passed"])
            self.assertTrue(any("Holdout eval baseline mismatch" in e for e in r_tamper["errors"]), r_tamper["errors"])

            # Removing holdout + sidecar together must also fail required holdout lock check.
            h_p.unlink()
            h_sha.unlink()
            r_missing = VEL.check_eval_locks(syn)
            self.assertFalse(r_missing["passed"])
            self.assertTrue(any("Missing holdout eval dataset" in e for e in r_missing["errors"]), r_missing["errors"])

            # Restore file and inject strict V51 schema violations (bad bool, primary on negative, overlap, non-exempt retired skill).
            h_p.write_bytes(h_orig)
            bad = json.loads(h_orig.decode("utf-8"))
            bad["evaluation_status"] = "BLIND"
            bad["cases"][0]["builder_expected"] = "false"
            bad["cases"][0]["expected_primary"] = "android-adb-device-ops"
            bad["cases"][1]["negative_skills"].append("android-adb-device-ops")
            bad["cases"][2]["negative_skills"].append("nonexistent-skill")
            bad["cases"][3]["negative_skills"].append(bad["cases"][3]["expected_primary"])
            bad["cases"][25]["expected_primary"] = "android-adb-device-ops"
            h_p.write_text(json.dumps(bad), encoding="utf-8")
            sch = VEL.check_eval_schemas(syn)
            self.assertFalse(sch["passed"])
            joined = "\n".join(sch["errors"])
            self.assertIn("evaluation_status", joined)
            self.assertIn("builder_expected must be strict bool", joined)
            self.assertIn("V51_ROUTING_HOLDOUT_EVALS.json (HLD-01): unknown expected_primary 'android-adb-device-ops'", joined)
            self.assertIn("V51_ROUTING_HOLDOUT_EVALS.json (HLD-02): unknown negative_skill 'android-adb-device-ops'", joined)
            self.assertIn("V51_ROUTING_HOLDOUT_EVALS.json (HLD-03): unknown negative_skill 'nonexistent-skill'", joined)
            self.assertIn("expected_primary overlaps negative_skills", joined)
            self.assertIn("negative case must have expected_primary=null", joined)


if __name__ == "__main__":
    unittest.main()
