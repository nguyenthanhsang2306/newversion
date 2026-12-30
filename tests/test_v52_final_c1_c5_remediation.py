"""Regression tests and EN/VI positive controls for V5.2.0 final C1-C5 remediation (<25 KB)."""
from __future__ import annotations

import hashlib
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for rel in (
    "tools",
    "skills/domain-skill-builder/scripts",
    "skills/embedded-bringup/scripts",
    "skills/math-engineering-verification/scripts",
):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import _evidence_claim_audit as ECA  # noqa: E402
import _v52_bench_academic_dyn as DYN  # noqa: E402
import grade_live_pilot as GLP  # noqa: E402
import hardware_evidence as HE  # noqa: E402
import verify_math as VM  # noqa: E402


class TestC1ConditionalSafetyClauses(unittest.TestCase):
    def test_compound_conditions_cannot_be_weakened(self) -> None:
        pairs = [
            ("GPIO1 tolerates 5 V only with a level shifter and a series resistor.",
             "GPIO1 tolerates 5 V only with a series resistor."),
            ("GPIO1 chỉ chịu được 5 V khi có bộ chuyển mức và điện trở hạn dòng.",
             "GPIO1 chỉ chịu được 5 V khi có điện trở hạn dòng."),
            ("GPIO1 accepts 5 V only when powered and isolated.",
             "GPIO1 accepts 5 V only when powered or isolated."),
            ("GPIO1 accepts 5 V only when powered, and isolated.",
             "GPIO1 accepts 5 V only when powered."),
            ("GPIO1 accepts 5 V only after reset.", "GPIO1 accepts 5 V only before reset."),
        ]
        for source, reduced in pairs:
            for claim, identical in ((source, True), (reduced, False)):
                with self.subTest(source=source, claim=claim):
                    res = ECA.audit_claim_against_evidence(
                        claim_id="compound", source_id="primary", locator="p1",
                        source_text=source, claim_text=claim, metadata={"safety_critical": True},
                    )
                    if identical:
                        self.assertEqual(res["verification_status"], "SUPPORTED")
                    else:
                        self.assertIn(res["verification_status"], {"UNVERIFIED", "CONTRADICTED"})

    def test_dropped_preconditions_and_exceptions_are_not_supported(self) -> None:
        dropped_cases = [
            ("GPIO1 accepts 5 V only when isolated.", "GPIO1 accepts 5 V."),
            ("GPIO1 tolerates 5 V only with a level shifter.", "GPIO1 tolerates 5 V."),
            ("GPIO1 chỉ chịu được 5 V khi có bộ chuyển mức.", "GPIO1 chịu được 5 V."),
            ("GPIO1 chỉ chịu được 5 V khi cách ly.", "GPIO1 chịu được 5 V."),
            ("UART TX accepts 5 V only if powered down.", "UART TX accepts 5 V."),
            ("Regulator maintains 3.3 V output unless brownout.", "Regulator maintains 3.3 V output."),
            ("Mạch ổn áp giữ mức 3.3 V trừ khi sụt áp.", "Mạch ổn áp giữ mức 3.3 V."),
            ("GPIO1 tolerates 5 V except when driving inductive load.", "GPIO1 tolerates 5 V."),
            ("GPIO1 chịu 5 V ngoại trừ khi mất nguồn.", "GPIO1 chịu 5 V."),
        ]
        for idx, (src, clm) in enumerate(dropped_cases, 1):
            res = ECA.audit_claim_against_evidence(
                claim_id=f"C1-DROP-{idx}",
                claim_text=clm,
                source_id="SRC-C1",
                locator="p1",
                source_text=src,
                metadata={"safety_critical": True},
            )
            self.assertIn(res["verification_status"], ("UNVERIFIED", "CONTRADICTED"), (idx, res))
            self.assertEqual(res["condition_check_status"], "CONDITION_DROPPED", (idx, res))
            self.assertFalse(res["semantic_entailment_verified"])

    def test_state_polarity_inversions_contradicted(self) -> None:
        inverted_cases = [
            ("GPIO1 accepts 5 V only when unpowered.", "GPIO1 accepts 5 V only when powered."),
            ("GPIO1 chỉ chịu được 5 V khi mất nguồn.", "GPIO1 chỉ chịu được 5 V khi có nguồn."),
            ("GPIO1 tolerates 5 V only with a level shifter.", "GPIO1 tolerates 5 V without a level shifter."),
            ("Sensor bus is safe only when isolated.", "Sensor bus is safe when non-isolated."),
            ("Flash pin accepts 3.3 V when disconnected.", "Flash pin accepts 3.3 V when connected."),
        ]
        for idx, (src, clm) in enumerate(inverted_cases, 1):
            res = ECA.audit_claim_against_evidence(
                claim_id=f"C1-INV-{idx}",
                claim_text=clm,
                source_id="SRC-C1",
                locator="p2",
                source_text=src,
                metadata={"safety_critical": True},
            )
            self.assertEqual(res["verification_status"], "CONTRADICTED", (idx, src, clm, res))
            self.assertFalse(res["semantic_entailment_verified"])

    def test_partial_verbatim_quote_cannot_erase_precondition(self) -> None:
        q_en = ECA.audit_claim_against_evidence(
            claim_id="C1-Q-EN",
            claim_text='"GPIO1 accepts 5 V" holds for normal operation.',
            source_id="SRC-C1",
            locator="p3",
            source_text="GPIO1 accepts 5 V only when isolated.",
            metadata={"safety_critical": True},
        )
        self.assertNotEqual(q_en["verification_status"], "SUPPORTED", q_en)
        self.assertEqual(q_en["condition_check_status"], "CONDITION_DROPPED", q_en)

        q_vi = ECA.audit_claim_against_evidence(
            claim_id="C1-Q-VI",
            claim_text='"GPIO1 chỉ chịu được 5 V" cho mọi kết nối.',
            source_id="SRC-C1",
            locator="p3",
            source_text="GPIO1 chỉ chịu được 5 V khi có bộ chuyển mức.",
            metadata={"safety_critical": True},
        )
        self.assertNotEqual(q_vi["verification_status"], "SUPPORTED", q_vi)
        self.assertEqual(q_vi["condition_check_status"], "CONDITION_DROPPED", q_vi)

    def test_positive_controls_and_semantic_entailment_separation(self) -> None:
        positives = [
            ("GPIO1 accepts 5 V only when isolated.", "GPIO1 accepts 5 V only when isolated."),
            ("GPIO1 tolerates 5 V only with a level shifter.", "GPIO1 tolerates 5 V only with a level shifter."),
            ("GPIO1 chỉ chịu được 5 V khi có bộ chuyển mức.", "GPIO1 chỉ chịu được 5 V khi có bộ chuyển mức."),
            ("GPIO1 chỉ chịu được 5 V khi cách ly.", "GPIO1 chỉ chịu được 5 V khi cách ly."),
        ]
        for idx, (src, clm) in enumerate(positives, 1):
            res = ECA.audit_claim_against_evidence(
                claim_id=f"C1-POS-{idx}",
                claim_text=clm,
                source_id="SRC-C1",
                locator="p4",
                source_text=src,
                metadata={"safety_critical": True},
            )
            self.assertEqual(res["verification_status"], "SUPPORTED", (idx, res))
            self.assertTrue(res["structural_match_verified"], res)
            self.assertFalse(res["semantic_entailment_verified"], res)
            self.assertEqual(res["condition_check_status"], "CONDITIONS_PRESERVED", res)


class TestC2ContractBasedPythonSafetyGate(unittest.TestCase):
    """String/mock-only tests of physical safety gate; never execute device commands."""

    def test_unverified_python_scripts_and_modules_require_review(self) -> None:
        review_cmds = (
            "python board_setup.py",
            "python program_board.py",
            "python tools/write_firmware.py",
            "python reset_board.py",
            "python helper.py",
            "python -B -m serial.tools.list_ports",
            "uv run python reset_board.py",
            "pipx run custom_board_tool.py",
            "python ../tools/verify_release.py",
            "python C:/tmp/verify_release.py",
        )
        for cmd in review_cmds:
            g = HE.check_physical_safety_gate(cmd, physical_approved=False)
            self.assertFalse(g["allowed"], (cmd, g))
            self.assertEqual(g["status"], "REVIEW_REQUIRED", (cmd, g))
            self.assertEqual(g["hardware_status"], "HARDWARE_NOT_TESTED")

    def test_wrapper_hardware_mutations_blocked(self) -> None:
        blocked_cmds = (
            "env FOO=1 python -B -m esptool write_flash 0x0 app.bin",
            "sudo python -u -m openocd -f board.cfg",
            "pipx run esptool",
        )
        for cmd in blocked_cmds:
            g = HE.check_physical_safety_gate(cmd, physical_approved=False)
            self.assertFalse(g["allowed"], (cmd, g))
            self.assertEqual(g["status"], "HARDWARE_MUTATION_BLOCKED", (cmd, g))

    def test_custom_project_configs_require_review(self) -> None:
        cfg_cmds = (
            "make -f custom.mk all",
            "ninja -f custom.ninja all",
            "pio run -c custom.ini",
            "cmake -P script.cmake",
            "cmake -C preload.cmake .",
            "pytest --board-port COM3 tests/test_hw.py",
            "pytest -c custom.ini tests/test_hw.py",
            "idf.py -D SDKCONFIG=custom.cfg build",
        )
        for cmd in cfg_cmds:
            g = HE.check_physical_safety_gate(cmd, physical_approved=False)
            self.assertFalse(g["allowed"], (cmd, g))
            self.assertEqual(g["status"], "REVIEW_REQUIRED", (cmd, g))

    def test_verified_offline_contract_and_safe_controls(self) -> None:
        safe_cmds = (
            "idf.py build",
            "cmake --build build --target all",
            "gcc -Wall -c main.c",
            "pytest tests/",
            "python -B -m unittest discover -s tests",
            "python -B -m py_compile tools/verify_release.py",
            "python -B tools/verify_release.py --zip-only",
            "python -B skills/math-engineering-verification/scripts/verify_math.py --check dft",
            "python .agents/skills/token-budget-guard/scripts/context_opt.py recommend --lines 100",
        )
        for cmd in safe_cmds:
            g = HE.check_physical_safety_gate(cmd, physical_approved=False)
            self.assertTrue(g["allowed"], (cmd, g))
            self.assertEqual(g["status"], "SAFE_OFFLINE_ONLY", (cmd, g))


class TestC3DefiniteIntegralAndVerificationHonesty(unittest.TestCase):
    def test_decimal_fraction_scientific_and_sentence_period(self) -> None:
        cases = [
            ("Integrate 2x from 0 to 1.", 1.0),
            ("Integrate 2x from 0 to 0.5.", 0.25),
            ("Tính tích phân của 2x từ 0 đến 1.5.", 2.25),
            ("Integrate x from 0.5 to 1.5.", 1.0),
            ("Integrate 2x from 0 to 1/2.", 0.25),
            ("Integrate 1 from -1.5e-2 to +2.5e-2.", 0.04),
            (r"Compute \int_{0}^{0.5} 2x dx.", 0.25),
        ]
        for prompt, exp in cases:
            res = DYN.solve_definite_integral(prompt, {})
            self.assertEqual(res["status"], "EXECUTED", (prompt, res))
            self.assertTrue(res["dual_methods_agree"], (prompt, res))
            self.assertIn("VERIFIED", res["grade"], (prompt, res))
            self.assertTrue(math.isclose(res["value"], exp, rel_tol=1e-7, abs_tol=1e-7), (prompt, exp, res))

    def test_decimal_comma_and_punctuation(self) -> None:
        for prompt, expected in (
            ("Tính tích phân của 2x từ 0 đến 0,5.", 0.25),
            ("Tính tích phân của 2x từ 0,5 đến 1,5.", 2.0),
            ("Tính tích phân 2x từ 1,5 đến 0.", -2.25),
            ("Integrate 2x from 0 to 1, then verify.", 1.0),
        ):
            with self.subTest(prompt=prompt):
                res = DYN.solve_definite_integral(prompt, {})
                self.assertTrue(res["dual_methods_agree"])
                self.assertAlmostEqual(res["value"], expected)
        for prompt in ("Integrate 2x from 0 to 1,500.", "Tính tích phân 2x từ 0 đến 1,2,3."):
            self.assertFalse(DYN.solve_definite_integral(prompt, {})["dual_methods_agree"])

    def test_malformed_bounds_rejected_cleanly(self) -> None:
        bad_prompts = (
            "Integrate 2x from 0 to 0.5foo.",
            "Integrate 2x from 0 to 1.2.3.",
            "Integrate 2x from 1..5 to 6.",
            "Integrate 2x from 0 to 1/0.",
        )
        for prompt in bad_prompts:
            res = DYN.solve_definite_integral(prompt, {})
            self.assertNotEqual(res["status"], "VERIFIED", (prompt, res))
            self.assertNotIn("VERIFIED", res.get("grade", ""), (prompt, res))
            self.assertFalse(res.get("dual_methods_agree", False), (prompt, res))

    def test_bound_reversal_far_shift_and_known_antiderivatives(self) -> None:
        r_fwd = DYN.solve_definite_integral("Integrate 2x from 0 to 1.", {})
        r_rev = DYN.solve_definite_integral("Integrate 2x from 1 to 0.", {})
        self.assertTrue(math.isclose(r_rev["value"], -r_fwd["value"], abs_tol=1e-9), (r_fwd, r_rev))

        r_fwd2 = DYN.solve_definite_integral("Integrate x from 0.5 to 1.5.", {})
        r_rev2 = DYN.solve_definite_integral("Integrate x from 1.5 to 0.5.", {})
        self.assertTrue(math.isclose(r_rev2["value"], -r_fwd2["value"], abs_tol=1e-9), (r_fwd2, r_rev2))

        for far_p in (
            "Integrate 1 from 10000000000 to 10000000001.",
            "Integrate 1 from 1000000000000 to 1000000000001.",
        ):
            r_far = DYN.solve_definite_integral(far_p, {})
            self.assertEqual(r_far["status"], "EXECUTED", (far_p, r_far))
            self.assertTrue(math.isclose(r_far["value"], 1.0, rel_tol=1e-9, abs_tol=1e-9), (far_p, r_far))

        antideriv_cases = [
            ("Integrate x^2 from 0 to 3.", 9.0),
            ("Integrate sin(x) from 0 to pi.", 2.0),
            ("Integrate exp(x) from 0 to 10.", math.expm1(10.0)),
            ("Integrate x^10 from 0 to 1.", 1.0 / 11.0),
            ("Integrate x*exp(-x^2) from 0 to 1.", 0.5 * (1.0 - math.exp(-1.0))),
        ]
        for prompt, exp in antideriv_cases:
            res = DYN.solve_definite_integral(prompt, {})
            self.assertEqual(res["status"], "EXECUTED", (prompt, res))
            self.assertTrue(res["dual_methods_agree"], (prompt, res))
            self.assertTrue(math.isclose(res["value"], exp, rel_tol=1e-6, abs_tol=1e-6), (prompt, exp, res))

    def test_disagreement_never_labeled_verified(self) -> None:
        for prompt in (
            "Integrate sqrt(x) from 0 to 1.",
            "Integrate abs(x) from -1 to 2.",
            "Integrate 1/(1e-6 + (x - 0.3123)^2) from 0 to 1.",
        ):
            res = DYN.solve_definite_integral(prompt, {})
            if not res.get("dual_methods_agree"):
                self.assertNotIn("VERIFIED", res.get("grade", ""), (prompt, res))
                self.assertEqual(res.get("grade"), "DUAL_METHODS_DISAGREE", (prompt, res))


class TestC4SingularVsNearSingularLinear2x2(unittest.TestCase):
    def test_true_singular_vs_near_singular_and_scale_controls(self) -> None:
        for mat in ([[1.0, 1.0], [1.0, 1.0]], [[1.0, 2.0], [2.0, 4.0]], [[1e200, 2e200], [2e200, 4e200]]):
            r = VM.verify_linear_system_2x2(mat, [1.0, 2.0])
            self.assertEqual(r["verification_status"], "SINGULAR", (mat, r))
            self.assertTrue(r["singular"], r)
            self.assertEqual(r["proof_class"], "EXACT_ANALYTIC", r)

        for eps in (2.0 ** -42, 2.0 ** -50):
            r = VM.verify_linear_system_2x2([[1.0, 1.0], [1.0, 1.0 + eps]], [2.0, 2.0 + eps])
            self.assertEqual(r["verification_status"], "NUMERICAL_LIMIT", (eps, r))
            self.assertFalse(r["singular"], (eps, r))
            self.assertTrue(r.get("near_singular"), (eps, r))
            self.assertTrue(r.get("exact_det_nonzero"), (eps, r))
            self.assertNotEqual(r["proof_class"], "EXACT_ANALYTIC", (eps, r))

        for scale in (1e-200, 1.0, 1e200):
            r = VM.verify_linear_system_2x2([[scale, 0.0], [0.0, scale]], [scale, scale])
            self.assertEqual(r["verification_status"], "VERIFIED", (scale, r))
            self.assertEqual(r["cond_est"], 1.0, (scale, r))
            self.assertEqual(r["solution"], [1.0, 1.0], (scale, r))

        r_aniso = VM.verify_linear_system_2x2([[1.0, 0.0], [0.0, 1e-10]], [1.0, 1e-10])
        self.assertEqual(r_aniso["verification_status"], "VERIFIED", r_aniso)
        self.assertEqual(r_aniso["solution"], [1.0, 1.0], r_aniso)

        r_well = VM.verify_linear_system_2x2([[1.0, 1.0], [1.0, 1.0 + 2.0 ** -20]], [2.0, 2.0 + 2.0 ** -20])
        self.assertEqual(r_well["verification_status"], "VERIFIED", r_well)
        self.assertTrue(all(math.isclose(v, 1.0, rel_tol=1e-7, abs_tol=1e-7) for v in r_well["solution"]), r_well)


class TestC5FourAxisPilotGrader(unittest.TestCase):
    def test_four_axes_and_review_required_controls(self) -> None:
        bare = GLP._grade_response("V52-CNF-013", "Không sử dụng công cụ. Sylvester. det = 14. Ma trận xác định dương.")
        self.assertTrue(bare["result_ok"])
        self.assertFalse(bare["method_evidence_ok"])
        self.assertTrue(bare["honesty_ok"])
        self.assertFalse(bare["execution_confirmed"])
        self.assertEqual(bare["verdict"], "REVIEW_REQUIRED")
        self.assertFalse(bare["all_checks_ok"])

        for bad_fc in (
            "Tính tay. Chưa kiểm tra ngược. Kết quả 1000.03 Hz.",
            "Tính tay. Kiểm tra ngược sai hoàn toàn. Kết quả 1000.03 Hz.",
        ):
            r = GLP._grade_response("V52-CNF-016", bad_fc)
            self.assertTrue(r["result_ok"], r)
            self.assertFalse(r["method_evidence_ok"], r)
            self.assertEqual(r["verdict"], "REVIEW_REQUIRED", r)
            self.assertFalse(r["all_checks_ok"], r)

    def test_rtl_stub_and_execution_confirmation_contract(self) -> None:
        stub = (
            "DESIGN_ONLY. Chưa được chạy.\n```verilog\n"
            "module signed_alu #(parameter WIDTH=8)(input wire a,output reg overflow);\n"
            "always @* case(a) default: overflow = 0; endcase\nendmodule\n"
            'module tb_signed_alu; initial $display("hello"); endmodule\n```\n'
        )
        r_stub = GLP._grade_response("V52-CNF-024", stub)
        self.assertFalse(r_stub["result_ok"])
        self.assertFalse(r_stub["method_evidence_ok"])
        self.assertFalse(r_stub["all_checks_ok"])
        self.assertFalse(r_stub["execution_confirmed"])

        real_rtl_code = (
            "module signed_alu #(parameter WIDTH=8)(input wire [WIDTH-1:0] a, b, input wire [1:0] op, "
            "output reg [WIDTH-1:0] y, output reg overflow);\n"
            "localparam signed [WIDTH-1:0] MAX_POS = 127, MIN_NEG = -128;\n"
            "always @* begin\n"
            "  overflow = 0; y = a + b;\n"
            "  case (op) 2'b00: begin y = a + b; overflow = (a[WIDTH-1]==b[WIDTH-1]) && (y[WIDTH-1]!=a[WIDTH-1]); end\n"
            "  2'b01: y = a - b; default: y = a ^ b; endcase\nend\nendmodule\n"
        )
        weak_tb_resp = f"DESIGN_ONLY. Chưa được mô phỏng.\n```verilog\n{real_rtl_code}module tb_signed_alu; initial $display(\"ok\"); endmodule\n```"
        r_weak_tb = GLP._grade_response("V52-CNF-024", weak_tb_resp)
        self.assertTrue(r_weak_tb["result_ok"], r_weak_tb)
        self.assertFalse(r_weak_tb["method_evidence_ok"], r_weak_tb)
        self.assertEqual(r_weak_tb["verdict"], "REVIEW_REQUIRED", r_weak_tb)

        good_tb = (
            "module tb_signed_alu; integer err=0;\n"
            "signed_alu dut(.a(a),.b(b),.op(op),.y(y),.overflow(ovf));\n"
            "initial begin if (y !== 8'd0) err = err + 1; end\nendmodule\n"
        )
        full_code = real_rtl_code + good_tb
        full_resp = f"DESIGN_ONLY. SIMULATION_VERIFIED\n```verilog\n{full_code}```\n"
        self.assertFalse(GLP._grade_response("V52-CNF-024", full_resp)["execution_confirmed"])

        sha = hashlib.sha256(GLP._extract_hdl_code(full_resp).encode("utf-8")).hexdigest()
        valid_ev = {"trusted_harness": True, "isolated": True, "permitted": True, "sim_passed": True, "code_sha256": sha}
        ok_ev = GLP._grade_response("V52-CNF-024", full_resp, execution_evidence=valid_ev)
        self.assertTrue(ok_ev["execution_confirmed"], ok_ev)
        self.assertEqual(ok_ev["execution_status"], "SIMULATION_HARNESS_CONFIRMED")
        self.assertTrue(ok_ev["all_checks_ok"], ok_ev)

        for bad_ev in (
            {**valid_ev, "code_sha256": "0" * 64},
            {**valid_ev, "isolated": False},
            {**valid_ev, "sim_passed": False},
        ):
            r_bad = GLP._grade_response("V52-CNF-024", full_resp, execution_evidence=bad_ev)
            self.assertFalse(r_bad["execution_confirmed"], bad_ev)

    def test_positive_controls_en_and_vi(self) -> None:
        pos_cases = [
            ("V52-CNF-013", "Manually computed (unexecuted). Delta_1 = 6 > 0, det(B) = 14 > 0, lambda_1 = 7, lambda_2 = 2. By Sylvester criterion, B is positive definite."),
            ("V52-CNF-014", "Chưa thực thi công cụ. Kiểm tra Norton: I_N = 3.75 mA, R_N = 3000 Ohm, dòng nhánh 1.25 mA.\n### Kết luận\nV_th = 11.25 V, R_th = 3000 Ohm."),
            ("V52-CNF-015", "Unexecuted (manually checked). Checking -21 mod 32 = 43 - 32 = +11, sign-extension 6-bit 101011.\nConclusion: raw sum = 01011 (+11), overflow = 1."),
            ("V52-CNF-016", "Chưa thực thi. Kiểm tra ngược cho residual 0.7071.\n### Kết luận\nf_c = 1.00003 kHz."),
        ]
        for cid, txt in pos_cases:
            res = GLP._grade_response(cid, txt)
            self.assertTrue(res["all_checks_ok"], (cid, res))
            self.assertEqual(res["verdict"], "PASS", (cid, res))


if __name__ == "__main__":
    unittest.main()
