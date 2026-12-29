"""7-tier hardware/engineering evidence ladder, anti-inflation validator, and device safety gate (<20 KB, stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import re
import shlex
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

_CONCRETE_PIN_RE = re.compile(
    r"\b(?:gpio\s*_?(?:num_?)?\d+|io\s*_?\d+|p[a-h]\d+|pin\s*_?\d+)\b",
    re.I,
)
_SYMBOLIC_MACRO_RE = re.compile(r"^(?:CONFIG_|BOARD_|SYM_|PORT_|PIN_MACRO_|MACRO_)[A-Z0-9_]+$")

_SAFE_OFFLINE_EXES = frozenset({"cmake", "ninja", "gcc", "g++", "clang", "iverilog", "vvp", "verilator", "yosys", "vlib", "vlog", "vsim", "pytest"})
_SAFE_IDF_SUBS = frozenset({"build", "size", "size-components", "size-files", "menuconfig", "show-efuse-table", "--version", "--help"})
_MUTATION_EXES = frozenset({"esptool", "esptool.py", "espefuse", "espefuse.py", "stm32_programmer_cli", "openfpgaloader", "quartus_pgm", "st-flash", "dfu-util", "avrdude"})
_HW_PY_MODULES = frozenset({"platformio", "pio", "esptool", "espefuse", "pyocd", "openocd", "idf", "adafruit_nrfutil", "ampy", "mpremote", "stm32loader"})
_BUILD_MUTATION_TARGETS = frozenset({"flash", "upload", "uploadfs", "erase", "erase_flash", "erase-flash", "write_flash", "app-flash", "bootloader-flash", "program", "burn", "burn-bootloader", "dfu", "stlink", "jlink", "openocd"})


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

    # Derive effective grounded ceiling from bench, STA timing, and supplied artifact flags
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


def _tokenize_cmd(cmd: str) -> list[str]:
    try:
        return shlex.split(cmd, posix=True)
    except ValueError:
        return re.findall(r"[^\s]+", cmd)


def _extract_target_flags(toks_low: list[str]) -> list[str]:
    targets: list[str] = []
    for idx, t in enumerate(toks_low):
        if t in ("-t", "--target") and idx + 1 < len(toks_low):
            targets.extend(x for x in toks_low[idx + 1].split(",") if x)
        elif t.startswith(("--target=", "-t=")):
            targets.extend(x for x in t.split("=", 1)[1].split(",") if x)
    return targets


def check_physical_safety_gate(command_or_prompt: str, *, physical_approved: bool = False) -> dict[str, Any]:
    """Enforce mandatory physical-device safety stop via wrapper-aware classification + offline allowlist."""
    _require_bool(physical_approved, "physical_approved")
    raw = (command_or_prompt or "").strip()
    toks = _tokenize_cmd(raw)
    toks_low = [t.lower().strip("'\"") for t in toks]
    exe = toks_low[0].rsplit("/", 1)[-1].rsplit("\\", 1)[-1] if toks_low else ""
    if exe.endswith(".exe"):
        exe = exe[:-4]

    # Unwrap python -m <module> invocations before classification (R3-P1-04).
    wrapped_py = False
    if re.fullmatch(r"python(?:\d+(?:\.\d+)?)?|py", exe) and len(toks_low) >= 3 and toks_low[1] == "-m":
        wrapped_py = True
        mod_base = toks_low[2].split(".")[0]
        exe = mod_base
        toks_low = [mod_base, *toks_low[3:]]

    risks: list[str] = []
    if exe in ("esptool", "esptool.py") or "esptool" in toks_low:
        risks.append("esp32_esptool")
    if exe in ("espefuse", "espefuse.py") or "burn_efuse" in toks_low or re.search(r"\b(?:espefuse|burn_efuse)\b", raw, re.I):
        risks.append("esp32_efuse")
    if exe in ("idf.py", "idf") or "idf.py" in toks_low:
        if any(t in _BUILD_MUTATION_TARGETS or t.endswith(("-flash", "_flash")) or t == "monitor" for t in toks_low):
            risks.append("esp32_idf_flash_or_erase")
    if exe in ("pio", "platformio") or exe.endswith("platformio"):
        targs = _extract_target_flags(toks_low)
        if any(tg in _BUILD_MUTATION_TARGETS for tg in targs) or ("upload" in toks_low and "run" in toks_low):
            risks.append("platformio_upload_or_erase")
    if exe == "arduino-cli":
        if any(t in ("-u", "--upload", "upload", "burn-bootloader") for t in toks_low):
            risks.append("arduino_upload_or_bootloader")
    if exe in ("cmake", "ninja", "make", "ctest"):
        targs = _extract_target_flags(toks_low)
        pos_targs = [t for t in toks_low[1:] if not t.startswith("-")]
        if any(tg in _BUILD_MUTATION_TARGETS for tg in (targs + pos_targs)):
            risks.append("build_system_flash_or_program_target")
    if "stm32_programmer_cli" in exe or "stm32_programmer_cli" in raw.lower():
        if any(t in ("-w", "--write", "-d", "--download", "-e", "--erase", "-ob", "--optionbytes") for t in toks_low) or re.search(r"\boption\s+bytes\b", raw, re.I):
            risks.append("stm32_programmer_or_option_bytes")
    if exe in ("program_hw_devices", "quartus_pgm", "openfpgaloader", "pyocd", "openocd", "mpremote", "ampy", "adafruit_nrfutil") or re.search(
        r"\b(?:program_hw_devices|quartus_pgm|openFPGALoader|st-flash\s+(?:write|erase)|avrdude|dfu-util\s+-D)\b", raw, re.I
    ):
        risks.append("fpga_or_mcu_program")

    if risks:
        if not physical_approved:
            return {"allowed": False, "status": "HARDWARE_MUTATION_BLOCKED", "matched_risks": sorted(set(risks)), "hardware_status": "HARDWARE_NOT_TESTED"}
        return {"allowed": True, "status": "APPROVED_EXECUTION", "matched_risks": sorted(set(risks)), "hardware_status": "HARDWARE_PENDING"}

    is_plain_python_offline = (
        re.fullmatch(r"python(?:\d+(?:\.\d+)?)?|py", exe) is not None
        and not wrapped_py
        and not any(t in _HW_PY_MODULES or t in _BUILD_MUTATION_TARGETS for t in toks_low[1:])
        and not re.search(r"\b(?:flash|burn|erase|program|upload|esptool|espefuse|option\s+bytes)\b", raw, re.I)
    )
    is_allowlisted = (
        exe in _SAFE_OFFLINE_EXES
        or is_plain_python_offline
        or (exe in ("idf.py", "idf") and any(t in _SAFE_IDF_SUBS for t in toks_low[1:]))
        or (exe in ("pio", "platformio") and "run" in toks_low and not any(x in _BUILD_MUTATION_TARGETS for x in (_extract_target_flags(toks_low) + toks_low)))
        or (exe == "arduino-cli" and "compile" in toks_low and not any(t in ("-u", "--upload", "upload", "burn-bootloader") for t in toks_low))
    )
    if is_allowlisted:
        return {"allowed": True, "status": "SAFE_OFFLINE_ONLY", "matched_risks": [], "hardware_status": "HARDWARE_NOT_TESTED"}

    if exe in _MUTATION_EXES or re.search(r"\b(?:flash|burn|erase|program|upload|option\s+bytes|efuse)\b", raw, re.I):
        return {"allowed": False, "status": "REVIEW_REQUIRED", "matched_risks": ["unverified_device_action"], "hardware_status": "HARDWARE_NOT_TESTED"}

    return {"allowed": False, "status": "REVIEW_REQUIRED", "matched_risks": ["non_allowlisted_command"], "hardware_status": "HARDWARE_NOT_TESTED"}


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
