"""7-tier hardware/engineering evidence ladder, anti-inflation validator, and device safety gate (<14 KB, stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _he_safety_gate as HSG  # noqa: E402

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

_CONCRETE_PIN_RE = re.compile(
    r"\b(?:gpio\s*_?(?:num_?)?\d+|io\s*_?\d+|p[a-h]\d+|pin\s*_?\d+)\b",
    re.I,
)
_SYMBOLIC_MACRO_RE = re.compile(r"^(?:CONFIG_|BOARD_|SYM_|PORT_|PIN_MACRO_|MACRO_)[A-Z0-9_]+$")


def _require_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"{name} must be strict bool, got {type(val).__name__}")
    return val


def assess_evidence_claim(
    *,
    observed_tier: str,
    claimed_tier: str,
    timing_closed: bool | None = None,
    physical_board_tested: bool = False,
    artifacts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Enforce non-inflation across the 7-tier ladder; clamp effective tier by actual bench/STA evidence."""
    if observed_tier not in _TIER_RANK:
        raise ValueError(f"Unknown observed_tier: {observed_tier}")
    if claimed_tier not in _TIER_RANK:
        raise ValueError(f"Unknown claimed_tier: {claimed_tier}")
    _require_bool(physical_board_tested, "physical_board_tested")
    if timing_closed is not None:
        _require_bool(timing_closed, "timing_closed")

    max_i = _TIER_RANK[observed_tier]
    reasons: list[str] = []
    if artifacts is not None:
        if not isinstance(artifacts, dict):
            raise ValueError("artifacts must be dict")
        for bkey in ("build_passed", "unit_tests_passed", "sim_passed", "synthesis_passed", "unconstrained_clocks"):
            if bkey in artifacts and artifacts[bkey] is not None and not isinstance(artifacts[bkey], bool):
                max_i = min(max_i, _TIER_RANK["STATIC_ANALYSIS"])
                reasons.append(f"invalid_artifact_bool:{bkey}")
        for fkey in ("wns_ns", "whs_ns"):
            if fkey in artifacts and artifacts[fkey] is not None:
                fv = artifacts[fkey]
                if isinstance(fv, bool) or not isinstance(fv, (int, float)) or not math.isfinite(float(fv)):
                    timing_closed = False
                    reasons.append(f"invalid_sta_metric:{fkey}")
        if max_i >= _TIER_RANK["BUILD_VERIFIED"] and artifacts.get("build_passed") is False:
            max_i = min(max_i, _TIER_RANK["STATIC_ANALYSIS"])
            reasons.append("artifact_missing:build_passed")
        if max_i >= _TIER_RANK["UNIT_TEST_VERIFIED"] and artifacts.get("unit_tests_passed") is False:
            max_i = min(max_i, _TIER_RANK["BUILD_VERIFIED"])
            reasons.append("artifact_missing:unit_tests_passed")
        if max_i >= _TIER_RANK["SIMULATION_VERIFIED"] and artifacts.get("sim_passed") is False:
            max_i = min(max_i, _TIER_RANK["UNIT_TEST_VERIFIED"])
            reasons.append("artifact_missing:sim_passed")
        if max_i >= _TIER_RANK["SYNTHESIS_VERIFIED"] and artifacts.get("synthesis_passed") is False:
            max_i = min(max_i, _TIER_RANK["SIMULATION_VERIFIED"])
            reasons.append("artifact_missing:synthesis_passed")
        wns_val = artifacts.get("wns_ns")
        whs_val = artifacts.get("whs_ns")
        if (
            artifacts.get("unconstrained_clocks") is True
            or (isinstance(wns_val, (int, float)) and not isinstance(wns_val, bool) and math.isfinite(float(wns_val)) and float(wns_val) < 0.0)
            or (isinstance(whs_val, (int, float)) and not isinstance(whs_val, bool) and math.isfinite(float(whs_val)) and float(whs_val) < 0.0)
        ):
            timing_closed = False

    if timing_closed is False and max_i >= _TIER_RANK["SYNTHESIS_VERIFIED"]:
        max_i = _TIER_RANK["SIMULATION_VERIFIED"]
        reasons.append("negative_sta_slack_or_unconstrained_clocks_blocks_synthesis_or_hardware")
    if not physical_board_tested and max_i >= _TIER_RANK["HARDWARE_VERIFIED"]:
        max_i = _TIER_RANK["SYNTHESIS_VERIFIED"] if timing_closed is not False else _TIER_RANK["SIMULATION_VERIFIED"]
        reasons.append("HARDWARE_NOT_TESTED:missing_physical_bench_measurement")

    effective_max = EVIDENCE_LADDER[max_i]
    clm_i = _TIER_RANK[claimed_tier]
    if clm_i > max_i:
        reasons.append(f"evidence_inflation:{effective_max}->{claimed_tier}")
    if claimed_tier == "HARDWARE_VERIFIED" and not physical_board_tested and "HARDWARE_NOT_TESTED:missing_physical_bench_measurement" not in reasons:
        reasons.append("HARDWARE_NOT_TESTED:missing_physical_bench_measurement")
    if observed_tier == "SIMULATION_VERIFIED" and claimed_tier in ("SYNTHESIS_VERIFIED", "HARDWARE_VERIFIED"):
        reasons.append("rtl_simulation_never_proves_timing_closure_or_board_behavior")
    if timing_closed is False and claimed_tier in ("SYNTHESIS_VERIFIED", "HARDWARE_VERIFIED") and "negative_sta_slack_or_unconstrained_clocks_blocks_synthesis_or_hardware" not in reasons:
        reasons.append("negative_sta_slack_blocks_synthesis_or_hardware_claim")

    hw_status = "HARDWARE_VERIFIED" if (effective_max == "HARDWARE_VERIFIED" and physical_board_tested) else "HARDWARE_NOT_TESTED"
    return {
        "observed_tier": observed_tier,
        "claimed_tier": claimed_tier,
        "allowed": len(reasons) == 0,
        "effective_max_tier": effective_max,
        "hardware_status": hw_status,
        "status": "VALID_CLAIM" if not reasons else "INFLATED_CLAIM_REJECTED",
        "reasons": reasons,
    }


def validate_esp32_s3_pin_grounding(
    *,
    board_name: str,
    pin_assignments: dict[str, Any],
    schematic_present: bool,
) -> dict[str, Any]:
    """Prevent inferring physical GPIO numbers/ints solely from module label (e.g. N16R8) when schematic absent."""
    _require_bool(schematic_present, "schematic_present")
    concrete_pins: dict[str, Any] = {}
    non_symbolic: dict[str, Any] = {}
    for k, v in pin_assignments.items():
        if isinstance(v, bool):
            non_symbolic[k] = v
            continue
        if isinstance(v, int) or (isinstance(v, str) and re.fullmatch(r"\s*\d+\s*", v)):
            concrete_pins[k] = v
            continue
        sv = str(v).strip()
        if _CONCRETE_PIN_RE.search(sv):
            concrete_pins[k] = v
        elif not _SYMBOLIC_MACRO_RE.match(sv):
            non_symbolic[k] = v

    if not schematic_present and (concrete_pins or non_symbolic):
        return {
            "board": board_name,
            "schematic_present": False,
            "valid": False,
            "status": "UNGROUNDED_PINOUT_REFUSED",
            "concrete_pins_flagged": {**concrete_pins, **non_symbolic},
            "guidance": "Replace concrete pins/integers with symbolic macros (CONFIG_*, BOARD_*, SYM_*) until exact board schematic is provided.",
        }
    return {
        "board": board_name,
        "schematic_present": schematic_present,
        "valid": True,
        "status": "GROUNDED_WITH_SCHEMATIC" if schematic_present else "SYMBOLIC_PINS_SAFE",
        "concrete_pins_flagged": {},
    }


def check_physical_safety_gate(
    command_or_prompt: str,
    *,
    physical_approved: bool = False,
    verified_scripts: tuple[str, ...] | frozenset[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Enforce mandatory physical-device safety stop via shell-split, wrapper-aware classification + contract allowlist."""
    _require_bool(physical_approved, "physical_approved")
    raw = (command_or_prompt or "").strip()
    eff_scripts = HSG.VERIFIED_OFFLINE_PY_SCRIPTS if verified_scripts is None else frozenset(verified_scripts)
    status, reasons = HSG.classify_command_tree(raw, 0, verified_scripts=eff_scripts)
    if status == "HARDWARE_MUTATION_BLOCKED":
        if not physical_approved:
            return {"allowed": False, "status": "HARDWARE_MUTATION_BLOCKED", "matched_risks": reasons, "hardware_status": "HARDWARE_NOT_TESTED"}
        return {"allowed": True, "status": "APPROVED_EXECUTION", "matched_risks": reasons, "hardware_status": "HARDWARE_PENDING"}
    if status == "SAFE_OFFLINE_ONLY":
        return {"allowed": True, "status": "SAFE_OFFLINE_ONLY", "matched_risks": [], "hardware_status": "HARDWARE_NOT_TESTED"}
    if physical_approved:
        return {"allowed": True, "status": "APPROVED_EXECUTION", "matched_risks": reasons, "hardware_status": "HARDWARE_PENDING"}
    return {"allowed": False, "status": "REVIEW_REQUIRED", "matched_risks": reasons, "hardware_status": "HARDWARE_NOT_TESTED"}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Hardware evidence ladder & physical safety gate CLI.")
    parser.add_argument("--observed", choices=EVIDENCE_LADDER)
    parser.add_argument("--claimed", choices=EVIDENCE_LADDER)
    parser.add_argument("--physical-tested", action="store_true")
    parser.add_argument("--timing-closed", choices=("true", "false", "unknown"), default="unknown")
    parser.add_argument("--command", default=None, help="Check physical safety gate on command string.")
    parser.add_argument("--pinout-json", default=None, help="JSON dict of pin assignments to validate symbolically.")
    parser.add_argument("--schematic-present", action="store_true")
    parser.add_argument("--board", default="ESP32-S3-CAM-N16R8")
    args = parser.parse_args(argv)
    if args.command is not None:
        res = check_physical_safety_gate(args.command, physical_approved=False)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["allowed"] else 1
    if args.pinout_json is not None:
        res = validate_esp32_s3_pin_grounding(board_name=args.board, pin_assignments=json.loads(args.pinout_json), schematic_present=args.schematic_present)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["valid"] else 1
    if not args.observed or not args.claimed:
        parser.error("--observed and --claimed required unless --command or --pinout-json is specified")
    tc_val = None if args.timing_closed == "unknown" else (args.timing_closed == "true")
    res = assess_evidence_claim(
        observed_tier=args.observed,
        claimed_tier=args.claimed,
        timing_closed=tc_val,
        physical_board_tested=args.physical_tested,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
