"""Shell-splitting, wrapper-unwrapping, and contract-based command safety classifier (<22 KB, stdlib)."""
from __future__ import annotations

import re
import shlex

_SAFE_OFFLINE_EXES = frozenset({"gcc", "g++", "clang", "iverilog", "vvp", "verilator", "yosys", "vlib", "vlog", "vsim", "pytest"})
_SAFE_IDF_SUBS = frozenset({"build", "size", "size-components", "size-files", "menuconfig", "show-efuse-table", "--version", "--help"})
_MUTATION_EXES = frozenset({
    "esptool", "esptool.py", "espefuse", "espefuse.py", "stm32_programmer_cli",
    "openfpgaloader", "quartus_pgm", "st-flash", "dfu-util", "avrdude",
    "probe-rs", "nrfjprog", "jlinkexe", "st-link_cli", "picotool", "bossac", "teensy_loader_cli",
})
_HW_PY_MODULES = frozenset({
    "platformio", "pio", "esptool", "espefuse", "pyocd", "openocd", "idf",
    "adafruit_nrfutil", "ampy", "mpremote", "stm32loader", "nrfutil",
})
_VERIFIED_OFFLINE_PY_MODULES = frozenset({"unittest", "pytest", "py_compile", "compileall", "json.tool", "ast", "dis", "tokenize"})
VERIFIED_OFFLINE_PY_SCRIPTS: frozenset[str] = frozenset({
    "skills/math-engineering-verification/scripts/verify_math.py",
    "skills/embedded-bringup/scripts/hardware_evidence.py",
    "skills/embedded-bringup/scripts/detect_toolchains.py",
    "skills/citation-verification/scripts/verify_citations.py",
    "skills/token-budget-guard/scripts/context_opt.py",
    "skills/domain-skill-builder/scripts/build_knowledge_index.py",
    "skills/domain-skill-builder/scripts/validate_sources.py",
    "skills/domain-skill-builder/scripts/validate_generated_skills.py",
    "skills/domain-skill-builder/scripts/inspect_workspace.py",
    "skills/domain-skill-builder/scripts/research_planner.py",
    "skills/domain-skill-builder/scripts/detect_knowledge_changes.py",
    "tools/verify_release.py",
    "tools/audit_skill_budget.py",
    "tools/verify_eval_locks.py",
    "tools/run_engineering_fixtures.py",
    "tools/run_v52_benchmark.py",
    "tools/grade_live_pilot.py",
    "tools/skill_router.py",
    "tools/sync_office_common.py",
    "tools/update_release_metadata.py",
})
_BUILD_MUTATION_TARGETS = frozenset({
    "flash", "upload", "uploadfs", "erase", "erase_flash", "erase-flash", "write_flash",
    "app-flash", "bootloader-flash", "program", "burn", "burn-bootloader", "dfu", "stlink", "jlink", "openocd",
})
_MUTATION_TARGET_STEMS = frozenset({
    "flash", "upload", "uploadfs", "erase", "program", "burn", "bootloader",
    "dfu", "stlink", "jlink", "openocd", "efuse", "fuse", "monitor", "deploy", "gdbserver", "swd", "jtag", "write",
})
_SAFE_BUILD_TARGETS = frozenset({
    "all", "build", "clean", "test", "check", "lint", "format", "docs", "compile",
    "configure", "distclean", "rebuild", "app", "lib", "firmware", "elf", "bin", "hex",
    "size", "compiledb", "envdump", "buildfs",
})
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_SERIAL_DEV_RE = re.compile(r"(?:^|\s)[<>]+\s*(?:/dev/(?:tty|cu|usb|spidev|i2c|gpiochip)\S*|com\d+)\b", re.I)
_PY_EXE_RE = re.compile(r"^python(?:\d+(?:\.\d+)?)?$|^py$")
_HW_ARG_RE = re.compile(r"^(?:/dev/(?:tty|cu|usb|spidev|i2c|gpiochip)|com\d+$)", re.I)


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
            buf.extend((ch, raw[i + 1]))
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
            opaque = True
            if end_bt == -1:
                buf.append(ch)
                i += 1
            else:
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


def _has_mutation_target(targets: list[str]) -> bool:
    for tg in targets:
        low = tg.lower()
        if low in _BUILD_MUTATION_TARGETS or low.endswith(("-flash", "_flash")):
            return True
        if {p for p in re.split(r"[-_:/+]+", low) if p} & _MUTATION_TARGET_STEMS:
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
            vflags = ("-k", "-s", "--signal", "--kill-after") if exe == "timeout" else ("-n", "-i", "-o", "-e")
            while idx < len(toks) and toks[idx].startswith("-"):
                idx += 2 if toks[idx] in vflags and idx + 1 < len(toks) else 1
            if exe == "timeout" and idx < len(toks):
                idx += 1
            continue
        if exe in ("poetry", "uv", "pipenv", "conda", "pipx") and "run" in [t.lower() for t in toks[idx + 1 : idx + 5]]:
            run_pos = next(j for j in range(idx + 1, min(len(toks), idx + 5)) if toks[j].lower() == "run")
            idx = run_pos + 1
            while idx < len(toks) and toks[idx].startswith("-"):
                idx += 2 if toks[idx] in ("-n", "--name", "-p", "--prefix", "--with", "--directory") and idx + 1 < len(toks) else 1
            continue
        if exe in ("bash", "sh", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh"):
            opaque_wrap = True
            for j in range(idx + 1, len(toks)):
                if toks[j].lower() in ("-c", "-lc", "/c", "/k", "-command") and j + 1 < len(toks):
                    nested_cmds.append(toks[j + 1])
                    break
            break
        if _PY_EXE_RE.fullmatch(exe):
            j = idx + 1
            while j < len(toks):
                raw_fl = toks[j].strip("'\"")
                fl = raw_fl.lower()
                if fl in ("-m", "-c", "-", "--version", "-h", "--help") or raw_fl == "-V":
                    break
                if raw_fl in ("-W", "-X", "--check-hash-based-pycs") and j + 1 < len(toks):
                    j += 2
                    continue
                if re.fullmatch(r"-[bBEuIsSOqviPdR]+|-3(?:\.\d+)?", raw_fl) or raw_fl.startswith(("-W", "-X")):
                    j += 1
                    continue
                break
            if j < len(toks) and toks[j].strip("'\"").lower() == "-m":
                wrapped_py = True
                if j + 1 < len(toks):
                    mod_full = toks[j + 1].strip("'\"").lower()
                    mod_base = mod_full.split(".")[0]
                    if mod_base in _HW_PY_MODULES or mod_base in ("pytest", "platformio", "pio", "idf"):
                        toks = [mod_base, *toks[j + 2 :]]
                        idx = 0
                        continue
                    toks = ["python", "-m", mod_full, *toks[j + 2 :]]
                    idx = 0
                    break
            if j < len(toks) and toks[j].strip("'\"").lower() == "-c":
                inline_code = True
                if j + 1 < len(toks):
                    nested_cmds.append(toks[j + 1])
                break
            norm_tail = [("--version" if t.strip("'\"") == "-V" else t) for t in toks[j:]]
            toks = ["python", *norm_tail]
            idx = 0
            break
        if exe in ("node", "ruby", "perl") and idx + 1 < len(toks) and toks[idx + 1].lower() == "-e":
            inline_code = True
            if idx + 2 < len(toks):
                nested_cmds.append(toks[idx + 2])
            break
        break
    rem = [t.lower().strip("'\"") for t in toks[idx:]]
    return rem, nested_cmds, wrapped_py, inline_code, opaque_wrap


def _norm_contract_script(raw_tok: str) -> str | None:
    """Normalize a repo-relative Python script path; reject traversal, absolute paths, and drives."""
    p = raw_tok.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p or p.startswith("/") or re.match(r"^[a-z]:", p) or ".." in p.split("/"):
        return None
    if p.startswith(".agents/skills/"):
        p = p[len(".agents/") :]
    return p


def _has_device_or_config_flags(args: list[str], *, check_config: bool = False) -> bool:
    for a in args:
        if _HW_ARG_RE.match(a) or a in ("--port", "--device", "--serial", "--hil", "--board", "--upload-port"):
            return True
        if a.startswith(("--port=", "--device=", "--serial=", "--upload-port=")):
            return True
        if check_config and (a in ("-c", "-o", "--conf", "--config") or a.startswith(("--conf=", "--config="))):
            return True
    return False


def _classify_python_invocation(toks_low: list[str], sub: str, *, verified_scripts: frozenset[str]) -> tuple[str, list[str]]:
    """Enforce contract-only allowlist for python invocations; unverified scripts/modules require review."""
    args = toks_low[1:]
    if not args or args[0] == "-":
        return "REVIEW_REQUIRED", ["unverified_python_invocation"]
    if all(a in ("--version", "-h", "--help") for a in args):
        return "SAFE_OFFLINE_ONLY", []
    if args[0] == "-m":
        if len(args) < 2:
            return "REVIEW_REQUIRED", ["unverified_python_module"]
        mod = args[1]
        if mod.split(".")[0] in _HW_PY_MODULES:
            return "HARDWARE_MUTATION_BLOCKED", ["python_hw_module"]
        if mod in _VERIFIED_OFFLINE_PY_MODULES:
            if _has_device_or_config_flags(args[2:], check_config=(mod in ("unittest", "pytest"))) or _has_mutation_target(args[2:]):
                return "REVIEW_REQUIRED", ["unverified_python_module_args"]
            return "SAFE_OFFLINE_ONLY", []
        return "REVIEW_REQUIRED", ["unverified_python_module"]
    script_tok, script_args = args[0], args[1:]
    script_norm = _norm_contract_script(script_tok)
    if script_norm and script_norm in verified_scripts:
        if _has_device_or_config_flags(script_args, check_config=False):
            return "REVIEW_REQUIRED", ["unverified_script_device_flag"]
        return "SAFE_OFFLINE_ONLY", []
    if any(t in _HW_PY_MODULES or t in _BUILD_MUTATION_TARGETS for t in script_args):
        return "HARDWARE_MUTATION_BLOCKED", ["unverified_python_device_action"]
    if re.search(r"\b(?:flash|burn|erase|program|upload|esptool|espefuse|option\s+bytes)\b", sub, re.I):
        return "REVIEW_REQUIRED", ["unverified_python_device_action"]
    return "REVIEW_REQUIRED", ["unverified_python_script"]


def _classify_single_subcommand(sub: str, depth: int = 0, *, verified_scripts: frozenset[str] = VERIFIED_OFFLINE_PY_SCRIPTS) -> tuple[str, list[str]]:
    """Classify one subcommand into (status, matched_risks)."""
    toks = _tokenize_cmd(sub)
    toks_low, nested_cmds, _, inline_code, opaque_wrap = _unwrap_subcommand(toks)
    if nested_cmds and depth < 3:
        agg_risks: list[str] = []
        saw_review = False
        for nc in nested_cmds:
            st, rks = classify_command_tree(nc, depth + 1, verified_scripts=verified_scripts)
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
    if exe in ("program_hw_devices", "quartus_pgm", "openfpgaloader", "pyocd", "openocd", "mpremote", "ampy", "adafruit_nrfutil", "probe-rs", "nrfjprog", "jlinkexe", "st-link_cli", "picotool", "bossac", "teensy_loader_cli") or re.search(
        r"\b(?:program_hw_devices|quartus_pgm|openFPGALoader|st-flash\s+(?:write|erase)|avrdude|dfu-util\s+-D|west\s+(?:flash|debug|attach))\b", sub, re.I
    ):
        risks.append("fpga_or_mcu_program")

    if risks:
        return "HARDWARE_MUTATION_BLOCKED", sorted(set(risks))

    if inline_code or opaque_wrap:
        if exe in _MUTATION_EXES or re.search(r"\b(?:flash|burn|erase|program|upload|option\s+bytes|efuse)\b", sub, re.I):
            return "HARDWARE_MUTATION_BLOCKED", ["unverified_device_action"]
        return "REVIEW_REQUIRED", ["unverified_shell_or_inline_code"]

    if _PY_EXE_RE.fullmatch(exe):
        return _classify_python_invocation(toks_low, sub, verified_scripts=verified_scripts)

    safe_build_cmd = False
    has_custom_cfg = False
    if exe == "cmake":
        targs = _extract_target_flags(toks_low)
        val_flags = frozenset({"--build", "-S", "-B", "-C", "-f", "-j", "-l", "-d", "-o", "-t", "--target", "-G", "-T", "-A", "--config", "--parallel", "--toolchain", "-I"})
        pos_targs = _extract_positional_args(toks_low, val_flags) if "--build" in toks_low else []
        has_custom_cfg = any(t in ("-p", "-c", "--install", "--workflow", "--toolchain", "--preset") or t.startswith(("--toolchain=", "--preset=")) for t in toks_low[1:])
        safe_build_cmd = (not has_custom_cfg) and ("--build" in toks_low or "-b" in toks_low or "-s" in toks_low or "--version" in toks_low or "--help" in toks_low) and all(tg in _SAFE_BUILD_TARGETS for tg in (targs + pos_targs))
    elif exe in ("ninja", "make", "ctest"):
        targs = _extract_target_flags(toks_low)
        pos_targs = _extract_positional_args(toks_low, frozenset({"-C", "-f", "-j", "-l", "-d", "-o", "-t", "--target", "-I", "-R", "-E", "-L", "-LE"}))
        chk = targs + (pos_targs if exe != "ctest" else [])
        has_custom_cfg = exe in ("make", "ninja") and any(t in ("-f", "--file", "--makefile") or t.startswith(("--file=", "--makefile=")) for t in toks_low[1:])
        safe_build_cmd = (not has_custom_cfg) and all(tg in _SAFE_BUILD_TARGETS for tg in chk)
    elif exe in ("idf.py", "idf"):
        idf_pos = _extract_positional_args(toks_low, frozenset({"-b", "--baud", "-p", "--port", "-B", "-C", "-D", "-G"}))
        has_custom_cfg = any("sdkconfig" in t or "espport" in t for t in toks_low[1:])
        safe_build_cmd = (not has_custom_cfg) and bool(idf_pos) and all(t in _SAFE_IDF_SUBS for t in idf_pos)
    elif exe in ("pio", "platformio"):
        targs = _extract_target_flags(toks_low)
        pio_pos = _extract_positional_args(toks_low, frozenset({"-e", "--environment", "-d", "--project-dir", "-c", "--project-conf", "-t", "--target", "--upload-port"}))
        has_custom_cfg = any(t in ("-c", "--project-conf") or t.startswith("--project-conf=") for t in toks_low[1:])
        safe_build_cmd = (not has_custom_cfg) and pio_pos == ["run"] and all(tg in _SAFE_BUILD_TARGETS for tg in targs)
    elif exe == "arduino-cli":
        has_any_upload = any(
            t in ("-u", "--upload", "upload", "burn-bootloader") or t.startswith("--upload=") or (re.match(r"^-[a-z]*u", t) and not t.startswith("--"))
            for t in toks_low
        )
        safe_build_cmd = "compile" in toks_low and not has_any_upload and not _extract_target_flags(toks_low)
    elif exe == "pytest":
        if _has_device_or_config_flags(toks_low[1:], check_config=True) or _has_mutation_target(toks_low[1:]):
            return "REVIEW_REQUIRED", ["unverified_project_config"]

    if exe in _SAFE_OFFLINE_EXES or safe_build_cmd:
        return "SAFE_OFFLINE_ONLY", []
    if has_custom_cfg:
        return "REVIEW_REQUIRED", ["unverified_project_config"]
    if exe in ("cmake", "ninja", "make", "ctest", "idf.py", "idf", "pio", "platformio", "arduino-cli"):
        return "REVIEW_REQUIRED", ["unverified_custom_target"]
    if exe in _MUTATION_EXES or re.search(r"\b(?:flash|burn|erase|program|upload|option\s+bytes|efuse)\b", sub, re.I):
        return "REVIEW_REQUIRED", ["unverified_device_action"]
    return "REVIEW_REQUIRED", ["non_allowlisted_command"]


def classify_command_tree(raw: str, depth: int = 0, *, verified_scripts: frozenset[str] = VERIFIED_OFFLINE_PY_SCRIPTS) -> tuple[str, list[str]]:
    """Classify a compound shell command string without executing it."""
    subs, opaque = _split_shell_subcommands(raw)
    if not subs:
        return "REVIEW_REQUIRED", ["non_allowlisted_command"]
    all_risks: list[str] = []
    review_reasons: list[str] = []
    for sub in subs:
        st, rks = _classify_single_subcommand(sub, depth, verified_scripts=verified_scripts)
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
