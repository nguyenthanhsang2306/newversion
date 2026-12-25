"""Validation, disjointness, and offline routing checks for V5.1-Hardened routing & android-ops evals."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS_DIR = ROOT / "evals"
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
ROUTING_POLICY_PATH = ROOT / "policies" / "skill-routing.md"
AGENTS_PATH = ROOT / "AGENTS.md"
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"

if str(DSB_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(DSB_SCRIPTS))

import research_planner as RP  # noqa: E402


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
    """Split checks: structural lock/disjointness vs offline research_planner heuristics (live 35-skill LLM evals NOT TESTED)."""

    def test_structural_sha256_lock_schema_and_disjointness(self) -> None:
        eval_file = EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.json"
        sha_file = EVALS_DIR / "V5_ROUTING_AND_ANDROID_EVALS.json.sha256"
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
            self.assertIn(c["expected_primary"], skill_names)
            for neg in c["negative_skills"]:
                self.assertIn(neg, skill_names)

    def test_offline_research_planner_routing_behavior(self) -> None:
        # Offline behavioral check covers domain-skill-builder applicability & heuristic sibling safety only;
        # full 35-skill primary selection & refusal restraint require live LLM discovery evals (NOT TESTED).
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
        agents = AGENTS_PATH.read_text(encoding="utf-8")
        self.assertIn("<!-- personal-ai-skills-library:language-policy:start -->", agents)
        self.assertIn("<!-- personal-ai-skills-library:skill-routing:start -->", agents)
        start_marker = "<!-- personal-ai-skills-library:skill-routing:start -->"
        end_marker = "<!-- personal-ai-skills-library:skill-routing:end -->"
        s_idx = agents.index(start_marker) + len(start_marker)
        e_idx = agents.index(end_marker)
        embedded = agents[s_idx:e_idx].strip()
        self.assertEqual(embedded, policy)
        for required_slug in (
            "skill-architect",
            "domain-skill-builder",
            "academic-report-and-paper-writer",
            "latex-paper-workflow",
            "technical-writing",
            "scientific-research-methodology",
            "scientific-dl-experiment-rigor",
            "paper-dissector-reproducer",
            "android-adb-device-ops",
        ):
            self.assertIn(required_slug, policy)


if __name__ == "__main__":
    unittest.main()
