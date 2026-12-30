"""Phase 3 tests for 7-discipline dual-method math/engineering verifier and opt-in learner profile (<25 KB)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TUTOR_SCRIPTS = ROOT / "skills" / "first-principles-tutor" / "scripts"
MATH_SCRIPTS = ROOT / "skills" / "math-engineering-verification" / "scripts"
TOOLS_DIR = ROOT / "tools"

for _p in (TUTOR_SCRIPTS, MATH_SCRIPTS, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import learner_profile as LP  # noqa: E402
import verify_math as VM  # noqa: E402


class TestV52MathVerificationAndProfile(unittest.TestCase):
    def test_seven_discipline_independent_verifiers_and_proof_honesty(self) -> None:
        # 1. Mathematics: polynomial derivative (power rule vs FD) + radical domain/extraneous root
        r_poly = VM.verify_polynomial_derivative([3, 0, -5, 0, 7], x=2.0, claimed=76.0)
        self.assertTrue(r_poly["dual_methods_agree"])
        self.assertTrue(r_poly["claimed_matches"])

        r_rad = VM.verify_radical_equation_x3()
        self.assertEqual(r_rad["valid_roots"], [6.0])
        self.assertEqual(r_rad["extraneous_roots"], [1.0])

        # 2. Linear algebra: solve+residual, singular matrix trap, eigen 2x2
        r_lin = VM.verify_linear_system_2x2([[4, 1], [1, 3]], [9, 7])
        self.assertFalse(r_lin["singular"])
        self.assertTrue(r_lin["dual_methods_agree"])
        r_sing = VM.verify_linear_system_2x2([[2, 4], [1, 2]], [6, 3])
        self.assertTrue(r_sing["singular"])
        r_eig = VM.verify_sym_2x2_eigenvalues([[5, 2], [2, 2]])
        self.assertEqual([round(v, 6) for v in r_eig["eigenvalues"]], [6.0, 1.0])
        self.assertTrue(r_eig["dual_methods_agree"])

        # 3. Signals & systems: Nyquist aliasing, DFT + Parseval, RC cutoff
        r_nyq = VM.verify_nyquist_aliasing([1200.0, 3800.0], fs_hz=5000.0)
        self.assertFalse(r_nyq["nyquist_satisfied"])
        self.assertEqual(r_nyq["aliases_hz"], [1200.0, 1200.0])
        self.assertTrue(r_nyq["dual_methods_agree"])

        r_dft = VM.verify_dft_and_parseval([1.0, 2.0, 1.0, 0.0])
        self.assertEqual(r_dft["magnitudes"], [4.0, 2.0, 0.0, 2.0])
        self.assertAlmostEqual(r_dft["time_energy"], 6.0)
        self.assertTrue(r_dft["parseval_ok"])

        r_rc = VM.verify_rc_cutoff(1591.5494309, 100e-9)
        self.assertAlmostEqual(r_rc["fc_hz"], 1000.0, places=2)
        self.assertTrue(r_rc["dual_methods_agree"])

        # 4. Circuits: nodal KCL, Thevenin/Norton parity, invalid ideal parallel sources
        r_kcl = VM.verify_nodal_kcl_2src(10.0, 2.0, 4.0, 4.0, 4.0)
        self.assertAlmostEqual(r_kcl["vx_v"], 6.0)
        self.assertTrue(r_kcl["kcl_ok"])
        r_th = VM.verify_thevenin_divider(15.0, 4000.0, 12000.0)
        self.assertAlmostEqual(r_th["vth_v"], 11.25)
        self.assertAlmostEqual(r_th["rth_ohm"], 3000.0)
        self.assertFalse(VM.check_ideal_sources_parallel([5.0, 12.0])["valid_model"])

        # 5. Digital logic: exhaustive boolean truth table + 2's complement overflow
        r_bool = VM.verify_boolean_equivalence_3var()
        self.assertEqual(r_bool["rows_checked"], 8)
        self.assertTrue(r_bool["equivalent"])
        self.assertEqual(r_bool["verification_grade"], "EXHAUSTIVE_TRUTH_TABLE_VERIFIED")

        r_twos = VM.verify_twos_complement_add(4, 6, 5)
        self.assertEqual(r_twos["raw_bits"], "1011")
        self.assertEqual(r_twos["signed_result"], -5)
        self.assertTrue(r_twos["signed_overflow"])

        # 6. Probability & CS: Bayes vs contingency table + invalid prob sum + bsearch sanity != proof
        r_bay = VM.verify_bayes_diagnostic(0.95, 0.90, 0.02)
        self.assertAlmostEqual(r_bay["posterior"], 0.16239316, places=6)
        self.assertTrue(r_bay["dual_methods_agree"])
        self.assertFalse(VM.verify_prob_distribution([0.6, 0.5, 0.1])["valid"])

        r_bs = VM.verify_binary_search_edges()
        self.assertTrue(r_bs["sample_cases_passed"])
        self.assertFalse(r_bs["is_mathematical_proof"])
        self.assertEqual(r_bs["verification_grade"], "NUMERICAL_SANITY_CHECK_NOT_PROOF")

        # 7. Embedded math: USARTDIV + ADC
        r_uart = VM.verify_stm32_usartdiv(42e6, 115200.0)
        self.assertEqual(r_uart["mantissa"], 22)
        self.assertLess(abs(r_uart["baud_error_pct"]), 0.15)
        r_adc = VM.verify_adc_voltage(12, 3.3, 2048)
        self.assertAlmostEqual(r_adc["voltage_mv"], 1650.0, places=3)

    def test_opt_in_learner_profile_privacy_git_exclude_and_curiosity_protection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "study_proj"
            proj.mkdir()
            self.assertIsNone(LP.inspect_profile(proj))

            # Cannot log events without explicit opt-in init
            with self.assertRaises(RuntimeError):
                LP.record_learning_event(proj, topic="SVD", event_type="demonstrated_error", allow_unexcluded=True)

            # Git privacy check blocks before .git/info/exclude rule
            subprocess.run(["git", "init", "-q"], cwd=str(proj), check=True)
            with self.assertRaises(RuntimeError):
                LP.init_profile(proj, allow_unexcluded=False)
            excl = proj / ".git" / "info" / "exclude"
            excl.write_text(".agents-local/\n", encoding="utf-8")

            prof = LP.init_profile(proj)
            self.assertTrue(prof["opt_in"])
            # Force guard refuses overwriting without force=True
            with self.assertRaises(FileExistsError):
                LP.init_profile(proj, force=False)

            # Clarifying question NEVER penalizes weak_topics or mistakes!
            LP.record_learning_event(proj, topic="SVD", event_type="clarifying_question")
            cur = LP.inspect_profile(proj)
            assert cur is not None
            self.assertEqual(cur["weak_topics"], [])
            self.assertEqual(cur["recurring_demonstrated_mistakes"], [])

            # Demonstrated error logs weakness; verified mastery clears it
            LP.record_learning_event(
                proj, topic="Signed Overflow", event_type="demonstrated_error",
                mistake_tag="msb_carry_confusion", prereq_gap="twos_complement",
            )
            cur = LP.inspect_profile(proj)
            assert cur is not None
            self.assertIn("Signed Overflow", cur["weak_topics"])
            self.assertIn("msb_carry_confusion", cur["recurring_demonstrated_mistakes"])

            # Secrets/PII strictly rejected
            with self.assertRaises(ValueError):
                LP.record_learning_event(proj, topic="student@example.com", event_type="demonstrated_error")

            LP.record_learning_event(proj, topic="Signed Overflow", event_type="verified_mastery")
            cur = LP.inspect_profile(proj)
            assert cur is not None
            self.assertIn("Signed Overflow", cur["mastered_topics"])
            self.assertNotIn("Signed Overflow", cur["weak_topics"])

            # Reset & Delete user control
            LP.reset_profile(proj)
            self.assertEqual(LP.inspect_profile(proj)["mastered_topics"], [])
            self.assertTrue(LP.delete_profile(proj))
            self.assertIsNone(LP.inspect_profile(proj))


if __name__ == "__main__":
    unittest.main()
