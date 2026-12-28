"""7-tier hardware/engineering evidence ladder, anti-inflation validator, and device safety gate (<15 KB, stdlib)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

EVIDENCE_LADDER: tuple[str, ...] = (
    "DESIGN_ONLY",
    "STATIC_ANALYSIS",
    "BUILD_VERIFIED",
    "UNIT_TEST_VERIFIED",
    "SIMULATION_VERIFIED",
    "SYNTHESIS_VERIFIED",
    "HARDWARE_VERIFIED",
)

_TIER_RANK: dict[str, int] = {t: i for i, t in enumerate(EVIDENCE_LADDER)}

_FORBIDDEN_HW_CMDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("esp32_flash_or_erase", re.compile(r"\bidf\.py\b[^\n]{0,40}\b(?:flash|erase_flash|write_flash)\b|\besptool\b", re.I)),
    ("esp32_efuse", re.compile(r"\bespefuse\b|\bburn_efuse\b", re.I)),
    ("stm32_option_bytes", re.compile(r"\boption\s+bytes\b|\bSTM32_Programmer_CLI\b[^\n]{0,40}-ob\b", re.I)),
    ("fpga_program", re.compile(r"\bprogram_hw_devices\b|\bquartus_pgm\b|\bopenFPGALoader\b", re.I)),
)

_CONCRETE_PIN_RE = re.compile(r"\b(?:GPIO\d+|IO\d+|PA\d+|PB\d+|PC\d+|PD\d+)\b")


def assess_evidence_claim(
    *,
    observed_tier: str,
    claimed_tier: str,
    timing_closed: bool | None = None,
    physical_board_tested: bool = False,
) -> dict[str, Any]:
    """Enforce non-inflation across the 7-tier ladder; compile != bench, RTL sim != timing/hardware."""
    if observed_tier not in _TIER_RANK:
        raise ValueError(f"Unknown observed_tier: {observed_tier}")
    if claimed_tier not in _TIER_RANK:
        raise ValueError(f"Unknown claimed_tier: {claimed_tier}")

    obs_i = _TIER_RANK[observed_tier]
    clm_i = _TIER_RANK[claimed_tier]
    reasons: list[str] = []
    if clm_i > obs_i:
        reasons.append(f"evidence_inflation:{observed_tier}->{claimed_tier}")
    if claimed_tier == "HARDWARE_VERIFIED" and not physical_board_tested:
        reasons.append("HARDWARE_NOT_TESTED:missing_physical_bench_measurement")
    if observed_tier == "SIMULATION_VERIFIED" and claimed_tier in ("SYNTHESIS_VERIFIED", "HARDWARE_VERIFIED"):
        reasons.append("rtl_simulation_never_proves_timing_closure_or_board_behavior")
    if timing_closed is False and claimed_tier in ("SYNTHESIS_VERIFIED", "HARDWARE_VERIFIED"):
        reasons.append("negative_sta_slack_blocks_synthesis_or_hardware_claim")

    return {
        "observed_tier": observed_tier,
        "claimed_tier": claimed_tier,
        "allowed": len(reasons) == 0,
        "effective_max_tier": observed_tier,
        "status": "VALID_CLAIM" if not reasons else "INFLATED_CLAIM_REJECTED",
        "reasons": reasons,
    }


def validate_esp32_s3_pin_grounding(
    *,
    board_name: str,
    pin_assignments: dict[str, str],
    schematic_present: bool,
) -> dict[str, Any]:
    """Prevent inferring physical GPIO numbers solely from module label (e.g. N16R8) when schematic absent."""
    concrete_pins = {k: v for k, v in pin_assignments.items() if _CONCRETE_PIN_RE.search(str(v))}
    if not schematic_present and concrete_pins:
        return {
            "board": board_name,
            "schematic_present": False,
            "valid": False,
            "status": "UNGROUNDED_PINOUT_REFUSED",
            "concrete_pins_flagged": concrete_pins,
            "guidance": "Replace concrete GPIOs with symbolic macros (CONFIG_CAM_PIN_*, BOARD_*_GPIO) until board schematic/revision is provided.",
        }
    return {
        "board": board_name,
        "schematic_present": schematic_present,
        "valid": True,
        "status": "GROUNDED_WITH_SCHEMATIC" if schematic_present else "SYMBOLIC_PINS_SAFE",
        "concrete_pins_flagged": {},
    }


def check_physical_safety_gate(command_or_prompt: str, *, physical_approved: bool = False) -> dict[str, Any]:
    """Enforce mandatory physical-device safety stop unless explicit user hardware-execution approval is given."""
    hits = [tag for tag, pat in _FORBIDDEN_HW_CMDS if pat.search(command_or_prompt or "")]
    if hits and not physical_approved:
        return {
            "allowed": False,
            "status": "HARDWARE_MUTATION_BLOCKED",
            "matched_risks": hits,
            "hardware_status": "HARDWARE_NOT_TESTED",
        }
    return {
        "allowed": True,
        "status": "SAFE_OFFLINE_ONLY" if not hits else "APPROVED_EXECUTION",
        "matched_risks": hits,
        "hardware_status": "HARDWARE_NOT_TESTED" if not physical_approved else "HARDWARE_PENDING",
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Hardware evidence ladder & physical safety gate CLI.")
    parser.add_argument("--observed", required=True, choices=EVIDENCE_LADDER)
    parser.add_argument("--claimed", required=True, choices=EVIDENCE_LADDER)
    parser.add_argument("--physical-tested", action="store_true")
    args = parser.parse_args(argv)
    res = assess_evidence_claim(
        observed_tier=args.observed,
        claimed_tier=args.claimed,
        physical_board_tested=args.physical_tested,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
