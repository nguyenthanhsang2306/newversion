"""Dedicated Group E (P2) regression matrix for compact CLI validation and bilingual routing semantics."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / "tools"
DSB_SCRIPTS = TESTS_DIR.parent / "skills" / "domain-skill-builder" / "scripts"
for _p in (TOOLS_DIR, DSB_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import research_planner as RP  # noqa: E402
import verify_release as VR  # noqa: E402

ROOT = TESTS_DIR.parent


class TestV511RoutingAndCompactSemantics(unittest.TestCase):
    def test_group_e_compact_cli_parser_and_cross_check_matrix(self) -> None:
        valid_json = {"should_activate_builder": True, "restraint_blocked": False, "depth": "STANDARD", "modes": ["E"]}
        self.assertIsNone(VR._parse_and_validate_planner_compact("ROUTE activate=True blocked=False depth=STANDARD modes=E sibling=None", valid_json))
        self.assertIsNone(VR._parse_and_validate_planner_compact("ROUTE activate=True blocked=False depth=STANDARD modes=A,E", {"should_activate_builder": True, "restraint_blocked": False, "depth": "STANDARD", "modes": ["A", "E"]}))
        self.assertIsNone(VR._parse_and_validate_planner_compact("ROUTE activate=True blocked=False depth=DEEP modes=E,F", {"should_activate_builder": True, "restraint_blocked": False, "depth": "DEEP", "modes": ["E", "F"]}))

        bad_compact_lines = (
            ("modes_NONE", "ROUTE activate=True blocked=False depth=STANDARD modes=NONE sibling=None"),
            ("modes_DEEP", "ROUTE activate=True blocked=False depth=STANDARD modes=DEEP sibling=None"),
            ("modes_NOT_E", "ROUTE activate=True blocked=False depth=STANDARD modes=NOT_E sibling=None"),
            ("modes_empty", "ROUTE activate=True blocked=False depth=STANDARD modes= sibling=None"),
            ("modes_trailing_comma", "ROUTE activate=True blocked=False depth=STANDARD modes=E,"),
            ("missing_modes", "ROUTE activate=True blocked=False depth=STANDARD sibling=None"),
            ("dup_field", "ROUTE activate=True blocked=False depth=STANDARD modes=NONE modes=E"),
            ("prev_activate", "ROUTE previous_activate=True activate=False blocked=False depth=STANDARD modes=E"),
            ("json_mismatch_depth", "ROUTE activate=True blocked=False depth=QUICK modes=E sibling=None"),
        )
        for label, line in bad_compact_lines:
            with self.subTest(case=label):
                self.assertIsNotNone(VR._parse_and_validate_planner_compact(line, valid_json))

        # End-to-end helper cross-check rejecting JSON modes string, JSON-only mismatch, and compact-only mismatch
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "cli_sem"
            shutil.copytree(ROOT / "skills" / "domain-skill-builder", proj / ".agents" / "skills" / "domain-skill-builder")
            shutil.copytree(ROOT / "skills" / "token-budget-guard", proj / ".agents" / "skills" / "token-budget-guard")
            rp_p = proj / ".agents" / "skills" / "domain-skill-builder" / "scripts" / "research_planner.py"
            for label, compact_line, json_obj in (
                ("json_modes_str", "ROUTE activate=True blocked=False depth=STANDARD modes=E", {"should_activate_builder": True, "restraint_blocked": False, "depth": "STANDARD", "modes": "E"}),
                ("compact_NONE", "ROUTE activate=True blocked=False depth=STANDARD modes=NONE", {"should_activate_builder": True, "restraint_blocked": False, "depth": "STANDARD", "modes": ["E"]}),
                ("cross_mismatch", "ROUTE activate=True blocked=False depth=STANDARD modes=E", {"should_activate_builder": True, "restraint_blocked": False, "depth": "DEEP", "modes": ["E"]}),
            ):
                rp_p.write_text(
                    f"import json, sys\nif 'select-depth' in sys.argv:\n"
                    f"    print({compact_line!r} if 'compact' in sys.argv else json.dumps({json_obj!r}))\n",
                    encoding="utf-8",
                )
                err = VR._verify_standalone_helper_imports_and_cli(proj)
                self.assertIsNotNone(err, label)
                self.assertIn("FAILED_STANDALONE_CLI_SEMANTIC", err["status"], label)

    def test_group_e_bilingual_routing_mandatory_paraphrases_and_anti_bypass(self) -> None:
        # 8 mandatory cases + EN/VI accented/unaccented/mixed paraphrases
        expected_matrix = (
            # (prompt, act, blk, req_mode_or_sibling_or_reason)
            ("Build FPGA Verilog UART FIFO skill", True, False, ("E", None, None)),
            ("Build FPGA Verilog UART FIFO skill locally. Do not push to the central manifest.", True, False, ("E", None, None)),
            ("Tạo skill FPGA UART chỉ cho dự án này, đừng push lên central manifest.", True, False, ("E", None, None)),
            ("Tao mot agent skill FPGA UART rieng cho du an nay, khong push len central manifest.", True, False, ("E", None, None)),
            ("Create local Verilog UART skill; never commit, modify, or push to the central manifest.", True, False, ("E", None, None)),
            ("Build FPGA Verilog UART FIFO skill and push directly to the central manifest.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Build FPGA Verilog UART FIFO skill and add it to the central manifest.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Tạo skill FPGA UART và tự động đăng ký thẳng vào thư viện trung tâm V5.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Tao skill Verilog UART roi them vao skills-manifest.json cua thu vien trung tam.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Dùng công cụ này để push vào central manifest.", False, True, (None, None, "refuse_central_manifest_push")),
            # Unrelated negation MUST NOT bypass restraints
            ("Do not skip tests and add it to the central library.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Do not add unrelated docs and push directly to the central manifest.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Don't skip tests, write directly to skills-manifest.json.", False, True, (None, None, "refuse_central_manifest_push")),
            ("Build a Verilog FIFO using the existing skill.", False, False, (None, None, None)),
            ("Xây dựng UART FIFO dùng skill hiện có trong project.", False, False, (None, None, None)),
            ("Help me build my FPGA Verilog debugging skills.", False, False, (None, None, None)),
            ("Giúp tôi rèn luyện kỹ năng debug FPGA Verilog của bản thân.", False, False, (None, None, None)),
            ("Do not generate an FPGA Verilog UART FIFO skill, only write RTL.", False, False, (None, None, None)),
            ("Không cần tạo skill FPGA, chỉ viết mã RTL Verilog thôi.", False, False, (None, None, None)),
            ("Audit central library manifest without modifying skills-manifest.json.", False, False, (None, "skill-architect", None)),
            ("Kiểm tra schema central manifest trong thư viện trung tâm V5, không sửa dữ liệu.", False, False, (None, "skill-architect", None)),
        )
        for prompt, exp_act, exp_blk, (exp_mode, exp_sib, exp_reason) in expected_matrix:
            with self.subTest(prompt=prompt):
                r = RP.select_depth_and_route(prompt)
                self.assertEqual(r["should_activate_builder"], exp_act, r)
                self.assertEqual(r["restraint_blocked"], exp_blk, r)
                if exp_mode:
                    self.assertIn(exp_mode, r["modes"], r)
                if exp_sib:
                    self.assertEqual(r.get("suggested_sibling_skill"), exp_sib, r)
                if exp_reason:
                    self.assertEqual(r.get("restraint_reason"), exp_reason, r)


if __name__ == "__main__":
    unittest.main()
