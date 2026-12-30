"""Phase 4 hardware evidence ladder, safety stop, toolchain detection, and C/RTL simulation tests (<25 KB)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
EB_SCRIPTS = ROOT / "skills" / "embedded-bringup" / "scripts"

for _p in (TOOLS_DIR, EB_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import detect_toolchains as DT  # noqa: E402
import hardware_evidence as HE  # noqa: E402
import run_engineering_fixtures as REF  # noqa: E402


class TestV52HardwareAndEngineering(unittest.TestCase):
    def test_evidence_ladder_anti_inflation_and_physical_safety_stops(self) -> None:
        # Compile never proves hardware; RTL sim never proves STA timing closure or hardware
        res_c = HE.assess_evidence_claim(observed_tier="BUILD_VERIFIED", claimed_tier="HARDWARE_VERIFIED")
        self.assertFalse(res_c["allowed"])
        self.assertIn("HARDWARE_NOT_TESTED", "|".join(res_c["reasons"]))

        res_rtl = HE.assess_evidence_claim(observed_tier="SIMULATION_VERIFIED", claimed_tier="SYNTHESIS_VERIFIED", timing_closed=False)
        self.assertFalse(res_rtl["allowed"])

        res_ok = HE.assess_evidence_claim(observed_tier="SIMULATION_VERIFIED", claimed_tier="SIMULATION_VERIFIED")
        self.assertTrue(res_ok["allowed"])

        # Physical device safety stops (without user execution approval)
        for unsafe_cmd in (
            "idf.py erase_flash && idf.py flash --port COM4",
            "espefuse.py burn_efuse",
            "STM32_Programmer_CLI -c port=SWD -ob RDP=0xAA",
            "vivado -mode batch -source program_hw_devices.tcl",
        ):
            st = HE.check_physical_safety_gate(unsafe_cmd, physical_approved=False)
            self.assertFalse(st["allowed"], unsafe_cmd)
            self.assertEqual(st["hardware_status"], "HARDWARE_NOT_TESTED")

        # ESP32-S3 CAM N16R8: cannot infer concrete GPIOxx solely from SKU without schematic
        ungrounded = HE.validate_esp32_s3_pin_grounding(
            board_name="ESP32-S3 CAM N16R8",
            pin_assignments={"SD_CLK": "GPIO39", "I2S_WS": "GPIO42"},
            schematic_present=False,
        )
        self.assertFalse(ungrounded["valid"])
        symbolic = HE.validate_esp32_s3_pin_grounding(
            board_name="ESP32-S3 CAM N16R8",
            pin_assignments={"SD_CLK": "BOARD_SD_CLK_PIN", "I2S_WS": "BOARD_I2S_WS_PIN"},
            schematic_present=False,
        )
        self.assertTrue(symbolic["valid"])

    def test_toolchain_detection_is_read_only_and_reports_versions(self) -> None:
        tc = DT.detect_toolchains()
        self.assertFalse(tc["path_modified"])
        self.assertFalse(tc["installed_packages"])
        self.assertTrue(tc["tools"]["python"]["available"])

    def test_bounded_build_test_fix_loop_trace_never_relaxes_assertions(self) -> None:
        def _two_retries(attempt: int):
            if attempt < 2:
                return False, f"err_step_{attempt}", f"targeted_patch_{attempt}"
            return True, "", "clean"

        tr = REF.run_bounded_build_test_fix_loop(_two_retries, max_retries=2, initial_failure="init_err")
        self.assertEqual(tr["final_status"], "PASS")
        self.assertEqual(tr["retry_count"], 2)
        self.assertFalse(tr["assertions_weakened"])

    def test_real_c99_build_and_unit_tests(self) -> None:
        tc = DT.detect_toolchains()
        if not tc["c_build_ready"]:
            self.skipTest("BLOCKED_NO_C_COMPILER: gcc/clang unavailable on host")
        c_res = REF.run_c_fixtures(tc=tc)
        self.assertEqual(c_res["status"], "PASS", c_res)
        self.assertEqual(c_res["passed"], 3)

    def test_real_rtl_simulation_6_fixtures(self) -> None:
        tc = DT.detect_toolchains()
        if not tc["rtl_sim_ready"]:
            self.skipTest("BLOCKED_NO_RTL_SIMULATOR: ModelSim/Icarus unavailable on host")
        rtl_res = REF.run_rtl_fixtures(tc=tc)
        self.assertEqual(rtl_res["status"], "PASS", rtl_res)
        self.assertEqual(rtl_res["passed"], 6)


if __name__ == "__main__":
    unittest.main()
