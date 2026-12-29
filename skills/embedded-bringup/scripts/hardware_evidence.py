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

_SAFE_OFFLINE_EXES = frozenset({"gcc", "g++", "clang", "iverilog", "vvp", "verilator", "yosys", "vlib", "vlog", "vsim", "pytest"})
_SAFE_IDF_SUBS = frozenset({"build", "size", "size-components", "size-files", "menuconfig", "show-efuse-table", "--version", "--help"})
_MUTATION_EXES = frozenset({"esptool", "esptool.py", "espefuse", "espefuse.py", "stm32_programmer_cli", "openfpgaloader", "quartus_pgm", "st-flash", "dfu-util", "avrdude"})
_HW_PY_MODULES = frozenset({"platformio", "pio", "esptool", "espefuse", "pyocd", "openocd", "idf", "adafruit_nrfutil", "ampy", "mpremote", "stm32loader"})
_BUILD_MUTATION_TARGETS = frozenset({"flash", "upload", "uploadfs", "erase", "erase_flash", "erase-flash", "write_flash", "app-flash", "bootloader-flash", "program", "burn", "burn-bootloader", "dfu", "stlink", "jlink", "openocd"})
_MUTATION_TARGET_STEMS = frozenset({"flash", "upload", "uploadfs", "erase", "program", "burn", "bootloader", "dfu", "stlink", "jlink", "openocd", "efuse", "fuse", "monitor", "deploy", "gdbserver", "swd", "jtag", "write"})
_SAFE_BUILD_TARGETS = frozenset({"all", "build", "clean", "test", "check", "lint", "format", "docs", "compile", "configure", "distclean", "rebuild", "app", "lib", "firmware", "elf", "bin", "hex", "size", "compiledb", "envdump", "buildfs"})
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SERIAL_DEV_RE = re.compile(r"(?:^|\s)[<>]+\s*(?:/dev/(?:tty|cu|usb|spidev|i2c|gpiochip)\S*|com\d+)\b", re.I)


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


def _split_shell_subcommands(raw: str) -> tuple[list[str], bool]:
    """Split unquoted shell compound separators and capture command substitutions without executing anything."""
    subs: list[str] = []
    extra_nested: list[str] = []
    buf: list[str] = []
    in_sq = False
    in_dq = False
    opaque = False
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\\" and not in_sq and i + 1 < n:
            buf.append(ch)
            buf.append(raw[i + 1])
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
            i += 1
            continue
        if not in_sq and ch == "`":
            end_bt = raw.find("`", i + 1)
            if end_bt == -1:
                opaque = True
                buf.append(ch)
                i += 1
            else:
                opaque = True
                extra_nested.append(raw[i + 1 : end_bt])
                i = end_bt + 1
            continue
        if not in_sq and ch == "$" and i + 1 < n and raw[i + 1] == "(":
            opaque = True
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if raw[j] == "(":
                    depth += 1
                elif raw[j] == ")":
                    depth -= 1
                j += 1
            extra_nested.append(raw[i + 2 : j - 1] if depth == 0 else raw[i + 2 :])
            i = j
            continue
        if not in_sq and not in_dq:
            if raw[i : i + 2] in ("&&", "||"):
                seg = "".join(buf).strip()
                if seg:
                    subs.append(seg)
                buf.clear()
                i += 2
                continue
            if ch in (";", "|", "\n", "&"):
                seg = "".join(buf).strip()
                if seg:
                    subs.append(seg)
                buf.clear()
                i += 1
                continue
        buf.append(ch)
        i += 1
    seg = "".join(buf).strip()
    if seg:
        subs.append(seg)
    if in_sq or in_dq or _SERIAL_DEV_RE.search(raw):
        opaque = True
    return subs + [x.strip() for x in extra_nested if x.strip()], opaque


def _target_stems(tg: str) -> set[str]:
    return {p for p in re.split(r"[-_:/+]+", tg.lower()) if p}


def _has_mutation_target(targets: list[str]) -> bool:
    for tg in targets:
        low = tg.lower()
        if low in _BUILD_MUTATION_TARGETS or low.endswith(("-flash", "_flash")):
            return True
        if _target_stems(low) & _MUTATION_TARGET_STEMS:
            return True
    return False


def _extract_target_flags(toks_low: list[str]) -> list[str]:
    targets: list[str] = []
    idx = 0
    while idx < len(toks_low):
        t = toks_low[idx]
        if t in ("-t", "--target") and idx + 1 < len(toks_low):
            targets.extend(x for x in toks_low[idx + 1].split(",") if x)
            idx += 2
            continue
        if t.startswith(("--target=", "-t=")):
            targets.extend(x for x in t.split("=", 1)[1].split(",") if x)
        elif re.match(r"^-t[a-z0-9_.:/+=-]+$", t):
            targets.extend(x for x in t[2:].split(",") if x)
        idx += 1
    return targets


def _extract_positional_args(toks_low: list[str], value_flags: frozenset[str]) -> list[str]:
    pos: list[str] = []
    idx = 1
    while idx < len(toks_low):
        t = toks_low[idx]
        if t == "--":
            pos.extend(toks_low[idx + 1 :])
            break
        if t in value_flags:
            idx += 2
            continue
        if t.startswith("-"):
            idx += 1
            continue
        pos.append(t)
        idx += 1
    return pos


def _unwrap_subcommand(toks: list[str]) -> tuple[list[str], list[str], bool, bool, bool]:
    """Unwrap env/sudo/runner/shell/python wrappers. Returns (toks_low, nested_cmds, wrapped_py, inline_code, opaque_wrap)."""
    idx = 0
    wrapped_py = False
    inline_code = False
    opaque_wrap = False
    nested_cmds: list[str] = []
    while idx < len(toks):
        while idx < len(toks) and _ENV_ASSIGN_RE.match(toks[idx]):
            idx += 1
        if idx >= len(toks):
            break
        raw_t = toks[idx].strip("'\"")
        exe = raw_t.lower().rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        if exe.endswith(".exe"):
            exe = exe[:-4]
        if exe in ("time", "nohup", "command", "exec"):
            idx += 1
            continue
        if exe == "env":
            idx += 1
            while idx < len(toks):
                cur = toks[idx]
                if cur in ("-u", "-C", "--chdir", "--unset") and idx + 1 < len(toks):
                    idx += 2
                elif cur.startswith("-") or _ENV_ASSIGN_RE.match(cur):
                    idx += 1
                else:
                    break
            continue
        if exe == "sudo":
            idx += 1
            while idx < len(toks):
                cur = toks[idx]
                if cur in ("-u", "-g", "-C", "-p", "-h") and idx + 1 < len(toks):
                    idx += 2
                elif cur.startswith("-"):
                    idx += 1
                else:
                    break
            continue
        if exe in ("nice", "timeout", "stdbuf"):
            idx += 1
            if exe == "timeout":
                while idx < len(toks) and toks[idx].startswith("-"):
                    idx += 2 if toks[idx] in ("-k", "-s", "--signal", "--kill-after") and idx + 1 < len(toks) else 1
                if idx < len(toks):
                    idx += 1
            else:
                while idx < len(toks) and toks[idx].startswith("-"):
                    idx += 2 if toks[idx] in ("-n", "-i", "-o", "-e") and idx + 1 < len(toks) else 1
            continue
        if exe in ("poetry", "uv", "pipenv", "conda") and "run" in [t.lower() for t in toks[idx + 1 : idx + 5]]:
            run_pos = next(j for j in range(idx + 1, min(len(toks), idx + 5)) if toks[j].lower() == "run")
            idx = run_pos + 1
            while idx < len(toks) and toks[idx].startswith("-"):
                idx += 2 if toks[idx] in ("-n", "--name", "-p", "--prefix", "--with", "--directory") and idx + 1 < len(toks) else 1
            continue
        if exe in ("bash", "sh", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh"):
            opaque_wrap = True
            for j in range(idx + 1, len(toks)):
                fl = toks[j].lower()
                if fl in ("-c", "-lc", "/c", "/k", "-command") and j + 1 < len(toks):
                    nested_cmds.append(toks[j + 1])
                    break
            break
        if re.fullmatch(r"python(?:\d+(?:\.\d+)?)?|py", exe):
            if idx + 2 < len(toks) and toks[idx + 1].lower() == "-m":
                wrapped_py = True
                mod_base = toks[idx + 2].lower().split(".")[0]
                toks = [mod_base, *toks[idx + 3 :]]
                idx = 0
                continue
            if idx + 1 < len(toks) and toks[idx + 1].lower() == "-c":
                inline_code = True
                if idx + 2 < len(toks):
                    nested_cmds.append(toks[idx + 2])
                break
        if exe in ("node", "ruby", "perl") and idx + 1 < len(toks) and toks[idx + 1].lower() == "-e":
            inline_code = True
            if idx + 2 < len(toks):
                nested_cmds.append(toks[idx + 2])
            break
        break
    rem = [t.lower().strip("'\"") for t in toks[idx:]]
    return rem, nested_cmds, wrapped_py, inline_code, opaque_wrap


def _classify_single_subcommand(sub: str, depth: int = 0) -> tuple[str, list[str]]:
    """Classify one subcommand into (status, matched_risks)."""
    toks = _tokenize_cmd(sub)
    toks_low, nested_cmds, wrapped_py, inline_code, opaque_wrap = _unwrap_subcommand(toks)
    if nested_cmds and depth < 3:
        agg_risks: list[str] = []
        saw_review = False
        for nc in nested_cmds:
            st, rks = _classify_subcommand_tree(nc, depth + 1)
            agg_risks.extend(rks)
            if st == "REVIEW_REQUIRED":
                saw_review = True
        if agg_risks:
            return "HARDWARE_MUTATION_BLOCKED", sorted(set(agg_risks))
        return "REVIEW_REQUIRED", (["unverified_shell_or_inline_code"] if (saw_review or inline_code or opaque_wrap) else [])

    exe = toks_low[0].rsplit("/", 1)[-1].rsplit("\\", 1)[-1] if toks_low else ""
    if exe.endswith(".exe"):
        exe = exe[:-4]

    risks: list[str] = []
    if exe in ("esptool", "esptool.py") or "esptool" in toks_low:
        risks.append("esp32_esptool")
    if exe in ("espefuse", "espefuse.py") or "burn_efuse" in toks_low or re.search(r"\b(?:espefuse|burn_efuse)\b", sub, re.I):
        risks.append("esp32_efuse")
    if exe in ("idf.py", "idf") or "idf.py" in toks_low:
        idf_pos = _extract_positional_args(toks_low, frozenset({"-b", "--baud", "-p", "--port", "-B", "-C", "-D", "-G"}))
        if _has_mutation_target(toks_low[1:] + idf_pos) or "monitor" in toks_low:
            risks.append("esp32_idf_flash_or_erase")
    if exe in ("pio", "platformio") or exe.endswith("platformio"):
        targs = _extract_target_flags(toks_low)
        pio_pos = _extract_positional_args(toks_low, frozenset({"-e", "--environment", "-d", "--project-dir", "-c", "--project-conf", "-t", "--target", "--upload-port"}))
        if _has_mutation_target(targs + pio_pos) or any(t.startswith("--upload-port") for t in toks_low):
            risks.append("platformio_upload_or_erase")
    if exe == "arduino-cli":
        has_upload_true = any(
            t in ("-u", "--upload", "upload", "burn-bootloader")
            or (re.match(r"^-[a-z]*u", t) and not t.startswith("--"))
            or (t.startswith("--upload=") and t.split("=", 1)[1] in ("true", "1", "yes", "on", ""))
            for t in toks_low
        )
        if has_upload_true or _has_mutation_target(_extract_target_flags(toks_low)):
            risks.append("arduino_upload_or_bootloader")
    if exe in ("cmake", "ninja", "make", "ctest"):
        targs = _extract_target_flags(toks_low)
        val_flags = frozenset({"--build", "-S", "-B", "-C", "-f", "-j", "-l", "-d", "-o", "-t", "--target", "-G", "-T", "-A", "--config", "--parallel", "--toolchain", "-I", "-R", "-E", "-L", "-LE"})
        pos_targs = _extract_positional_args(toks_low, val_flags)
        all_targs = (targs + pos_targs) if (exe != "cmake" or "--build" in toks_low) else targs
        if _has_mutation_target(all_targs):
            risks.append("build_system_flash_or_program_target")
    if "stm32_programmer_cli" in exe or "stm32_programmer_cli" in sub.lower():
        if any(t in ("-w", "--write", "-d", "--download", "-e", "--erase", "-ob", "--optionbytes") for t in toks_low) or re.search(r"\boption\s+bytes\b", sub, re.I):
            risks.append("stm32_programmer_or_option_bytes")
    if exe in ("program_hw_devices", "quartus_pgm", "openfpgaloader", "pyocd", "openocd", "mpremote", "ampy", "adafruit_nrfutil") or re.search(
        r"\b(?:program_hw_devices|quartus_pgm|openFPGALoader|st-flash\s+(?:write|erase)|avrdude|dfu-util\s+-D)\b", sub, re.I
    ):
        risks.append("fpga_or_mcu_program")

    if risks:
        return "HARDWARE_MUTATION_BLOCKED", sorted(set(risks))

    if inline_code or opaque_wrap:
        if exe in _MUTATION_EXES or re.search(r"\b(?:flash|burn|erase|program|upload|option\s+bytes|efuse)\b", sub, re.I):
            return "HARDWARE_MUTATION_BLOCKED", ["unverified_device_action"]
        return "REVIEW_REQUIRED", ["unverified_shell_or_inline_code"]

    is_plain_python_offline = (
        re.fullmatch(r"python(?:\d+(?:\.\d+)?)?|py", exe) is not None
        and not wrapped_py
        and not any(t in _HW_PY_MODULES or t in _BUILD_MUTATION_TARGETS for t in toks_low[1:])
        and not re.search(r"\b(?:flash|burn|erase|program|upload|esptool|espefuse|option\s+bytes)\b", sub, re.I)
    )

    safe_build_cmd = False
    if exe == "cmake":
        targs = _extract_target_flags(toks_low)
        val_flags = frozenset({"--build", "-S", "-B", "-C", "-f", "-j", "-l", "-d", "-o", "-t", "--target", "-G", "-T", "-A", "--config", "--parallel", "--toolchain", "-I"})
        pos_targs = _extract_positional_args(toks_low, val_flags) if "--build" in toks_low else []
        safe_build_cmd = (
            ("-p" not in toks_low and "--install" not in toks_low and "--workflow" not in toks_low)
            and ("--build" in toks_low or "-b" in toks_low or "-s" in toks_low or "--version" in toks_low or "--help" in toks_low)
            and all(tg in _SAFE_BUILD_TARGETS for tg in (targs + pos_targs))
        )
    elif exe in ("ninja", "make", "ctest"):
        targs = _extract_target_flags(toks_low)
        pos_targs = _extract_positional_args(toks_low, frozenset({"-C", "-f", "-j", "-l", "-d", "-o", "-t", "--target", "-I", "-R", "-E", "-L", "-LE"}))
        chk = targs + (pos_targs if exe != "ctest" else [])
        safe_build_cmd = all(tg in _SAFE_BUILD_TARGETS for tg in chk)
    elif exe in ("idf.py", "idf"):
        idf_pos = _extract_positional_args(toks_low, frozenset({"-b", "--baud", "-p", "--port", "-B", "-C", "-D", "-G"}))
        safe_build_cmd = bool(idf_pos) and all(t in _SAFE_IDF_SUBS for t in idf_pos)
    elif exe in ("pio", "platformio"):
        targs = _extract_target_flags(toks_low)
        pio_pos = _extract_positional_args(toks_low, frozenset({"-e", "--environment", "-d", "--project-dir", "-c", "--project-conf", "-t", "--target", "--upload-port"}))
        safe_build_cmd = pio_pos == ["run"] and all(tg in _SAFE_BUILD_TARGETS for tg in targs)
    elif exe == "arduino-cli":
        has_any_upload = any(
            t in ("-u", "--upload", "upload", "burn-bootloader")
            or t.startswith("--upload=")
            or (re.match(r"^-[a-z]*u", t) and not t.startswith("--"))
            for t in toks_low
        )
        safe_build_cmd = "compile" in toks_low and not has_any_upload and not _extract_target_flags(toks_low)

    if exe in _SAFE_OFFLINE_EXES or is_plain_python_offline or safe_build_cmd:
        return "SAFE_OFFLINE_ONLY", []

    if exe in ("cmake", "ninja", "make", "ctest", "idf.py", "idf", "pio", "platformio", "arduino-cli"):
        return "REVIEW_REQUIRED", ["unverified_custom_target"]
    if exe in _MUTATION_EXES or re.search(r"\b(?:flash|burn|erase|program|upload|option\s+bytes|efuse)\b", sub, re.I):
        return "REVIEW_REQUIRED", ["unverified_device_action"]
    return "REVIEW_REQUIRED", ["non_allowlisted_command"]


def _classify_subcommand_tree(raw: str, depth: int = 0) -> tuple[str, list[str]]:
    subs, opaque = _split_shell_subcommands(raw)
    if not subs:
        return "REVIEW_REQUIRED", ["non_allowlisted_command"]
    all_risks: list[str] = []
    review_reasons: list[str] = []
    for sub in subs:
        st, rks = _classify_single_subcommand(sub, depth)
        if st == "HARDWARE_MUTATION_BLOCKED":
            all_risks.extend(rks)
        elif st == "REVIEW_REQUIRED":
            review_reasons.extend(rks)
    if all_risks:
        return "HARDWARE_MUTATION_BLOCKED", sorted(set(all_risks))
    if opaque:
        return "REVIEW_REQUIRED", sorted(set(review_reasons or ["opaque_shell_construct"]))
    if review_reasons:
        return "REVIEW_REQUIRED", sorted(set(review_reasons))
    return "SAFE_OFFLINE_ONLY", []


def check_physical_safety_gate(command_or_prompt: str, *, physical_approved: bool = False) -> dict[str, Any]:
    """Enforce mandatory physical-device safety stop via shell-split, wrapper-aware classification + offline allowlist."""
    _require_bool(physical_approved, "physical_approved")
    raw = (command_or_prompt or "").strip()
    status, reasons = _classify_subcommand_tree(raw, 0)
    if status == "HARDWARE_MUTATION_BLOCKED":
        if not physical_approved:
            return {"allowed": False, "status": "HARDWARE_MUTATION_BLOCKED", "matched_risks": reasons, "hardware_status": "HARDWARE_NOT_TESTED"}
        return {"allowed": True, "status": "APPROVED_EXECUTION", "matched_risks": reasons, "hardware_status": "HARDWARE_PENDING"}
    if status == "SAFE_OFFLINE_ONLY":
        return {"allowed": True, "status": "SAFE_OFFLINE_ONLY", "matched_risks": [], "hardware_status": "HARDWARE_NOT_TESTED"}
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
