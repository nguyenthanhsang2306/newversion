"""Safe read-only toolchain & simulator detector without modifying PATH or installing software (<15 KB, stdlib)."""
from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any


def _run_ver(cmd: list[str], timeout: float = 5.0) -> tuple[bool, str | None]:
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
        txt = (cp.stdout or "") + "\n" + (cp.stderr or "")
        first = next((ln.strip()[:140] for ln in txt.splitlines() if ln.strip()), None)
        if cp.returncode == 0:
            return True, first or "ok"
        return False, first or f"exit={cp.returncode}"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"PROBE_ERROR:{type(exc).__name__}"


def _probe_binary(
    name: str,
    extra_globs: tuple[str, ...] = (),
    version_flag: str = "--version",
    *,
    probe_versions: bool = False,
) -> dict[str, Any]:
    found = shutil.which(name)
    if not found and os.name == "nt":
        for pat in extra_globs:
            matches = sorted(glob.glob(pat))
            if matches:
                found = matches[-1]
                break
    if not found:
        return {"available": False, "usable": False, "probe_status": "NOT_FOUND", "path": None, "executable_path": None, "version": None}

    resolved_exe = os.path.abspath(found)
    is_reg = os.path.isfile(resolved_exe) and (os.name == "nt" or os.access(resolved_exe, os.X_OK))
    sanitize = bool(os.environ.get("SANITIZE_PATHS"))
    disp_path = Path(resolved_exe).name if sanitize else resolved_exe
    internal_exe = None if sanitize else resolved_exe

    if not probe_versions:
        return {
            "available": bool(is_reg),
            "usable": None if is_reg else False,
            "probe_status": "PASSIVE_DETECTED" if is_reg else "NOT_EXECUTABLE",
            "path": disp_path,
            "executable_path": resolved_exe if is_reg else None,
            "version": None,
        }

    if not is_reg:
        return {"available": False, "usable": False, "probe_status": "PROBE_FAILED_NOT_EXECUTABLE", "path": disp_path, "executable_path": internal_exe, "version": None}
    if not version_flag:
        return {"available": True, "usable": True, "probe_status": "PROBED_EXISTS", "path": disp_path, "executable_path": resolved_exe, "version": "detected"}
    ok, ver = _run_ver([resolved_exe, version_flag])
    return {
        "available": bool(ok),
        "usable": bool(ok),
        "probe_status": "PROBED_OK" if ok else "PROBE_FAILED",
        "path": disp_path,
        "executable_path": resolved_exe if ok else None,
        "version": ver,
    }


def detect_toolchains(*, probe_versions: bool = False) -> dict[str, Any]:
    """Safely inventory installed compilers, HDL simulators, and Python verification tools.

    Default probe_versions=False runs purely passive (0 subprocess calls). Pass probe_versions=True to opt in to --version probes.
    """
    modelsim_globs = (
        r"D:\intelFPGA*\*\modelsim_ase\win32aloem\vsim.exe",
        r"C:\intelFPGA*\*\modelsim_ase\win32aloem\vsim.exe",
    )
    vlog_globs = (
        r"D:\intelFPGA*\*\modelsim_ase\win32aloem\vlog.exe",
        r"C:\intelFPGA*\*\modelsim_ase\win32aloem\vlog.exe",
    )
    vlib_globs = (
        r"D:\intelFPGA*\*\modelsim_ase\win32aloem\vlib.exe",
        r"C:\intelFPGA*\*\modelsim_ase\win32aloem\vlib.exe",
    )

    tools = {
        "python": {"available": True, "usable": True, "probe_status": "IN_PROCESS", "executable_path": sys.executable, "version": sys.version.split()[0]},
        "git": _probe_binary("git", version_flag="--version", probe_versions=probe_versions),
        "gcc": _probe_binary("gcc", version_flag="--version", probe_versions=probe_versions),
        "g++": _probe_binary("g++", version_flag="--version", probe_versions=probe_versions),
        "clang": _probe_binary("clang", version_flag="--version", probe_versions=probe_versions),
        "cmake": _probe_binary("cmake", version_flag="--version", probe_versions=probe_versions),
        "ninja": _probe_binary("ninja", version_flag="--version", probe_versions=probe_versions),
        "idf_py": _probe_binary("idf.py", version_flag="--version", probe_versions=probe_versions),
        "arduino_cli": _probe_binary("arduino-cli", version_flag="version", probe_versions=probe_versions),
        "pio": _probe_binary("pio", version_flag="--version", probe_versions=probe_versions),
        "arm_none_eabi_gcc": _probe_binary("arm-none-eabi-gcc", version_flag="--version", probe_versions=probe_versions),
        "stm32_cube_prg": _probe_binary("STM32_Programmer_CLI", version_flag="--version", probe_versions=probe_versions),
        "iverilog": _probe_binary("iverilog", version_flag="-V", probe_versions=probe_versions),
        "vvp": _probe_binary("vvp", version_flag="-V", probe_versions=probe_versions),
        "verilator": _probe_binary("verilator", version_flag="--version", probe_versions=probe_versions),
        "yosys": _probe_binary("yosys", version_flag="-V", probe_versions=probe_versions),
        "vivado": _probe_binary("vivado", version_flag="-version", probe_versions=probe_versions),
        "modelsim_vlib": _probe_binary("vlib", extra_globs=vlib_globs, version_flag="", probe_versions=probe_versions),
        "modelsim_vlog": _probe_binary("vlog", extra_globs=vlog_globs, version_flag="-version", probe_versions=probe_versions),
        "modelsim_vsim": _probe_binary("vsim", extra_globs=modelsim_globs, version_flag="-version", probe_versions=probe_versions),
        "ngspice": _probe_binary("ngspice", version_flag="--version", probe_versions=probe_versions),
        "matlab": _probe_binary("matlab", version_flag="", probe_versions=probe_versions),
    }

    import importlib.util
    py_pkgs: dict[str, bool] = {}
    for pkg in ("numpy", "scipy", "sympy", "control", "yaml", "pymupdf", "fitz", "matplotlib", "pytest"):
        try:
            py_pkgs[pkg] = importlib.util.find_spec(pkg) is not None
        except (ImportError, ValueError):
            py_pkgs[pkg] = False

    def _ready(t: dict[str, Any]) -> bool:
        return bool(t.get("available")) and (t.get("usable") is True if probe_versions else t.get("usable") is not False)

    return {
        "schema_version": "1.1.0",
        "discovery_mode": "ACTIVE_VERSION_PROBED" if probe_versions else "PASSIVE_NO_EXEC",
        "path_modified": False,
        "installed_packages": False,
        "platform": sys.platform,
        "tools": tools,
        "python_packages": py_pkgs,
        "c_build_ready": _ready(tools["gcc"]) or _ready(tools["clang"]),
        "rtl_sim_ready": (
            (_ready(tools["modelsim_vlib"]) and _ready(tools["modelsim_vlog"]) and _ready(tools["modelsim_vsim"]))
            or (_ready(tools["iverilog"]) and _ready(tools["vvp"]))
        ),
    }


def sanitize_toolchain_report(rep: dict[str, Any]) -> dict[str, Any]:
    """Return a public projection of detect_toolchains() with all machine-specific paths redacted."""
    import copy

    out = copy.deepcopy(rep)
    path_pat = re.compile(r"[A-Za-z]:[/\\][^\s\"';,]+|/(?:Users|home|opt|usr/local)/[^\s\"';,]+")
    for _, entry in (out.get("tools") or {}).items():
        if not isinstance(entry, dict):
            continue
        exe_p = entry.get("executable_path") or entry.get("path")
        if exe_p:
            base = Path(str(exe_p)).name
            entry["path"] = base
            entry["executable_path"] = None
        if isinstance(entry.get("version"), str):
            entry["version"] = path_pat.sub("<REDACTED_PATH>", entry["version"])
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Safe read-only embedded/FPGA/software toolchain probe.")
    parser.add_argument("--json", action="store_true", help="Print full JSON report.")
    parser.add_argument("--probe-versions", action="store_true", help="Opt in to executing --version probes.")
    args = parser.parse_args(argv)
    rep = detect_toolchains(probe_versions=args.probe_versions)
    if args.json:
        pub = sanitize_toolchain_report(rep) if os.environ.get("SANITIZE_PATHS") else rep
        print(json.dumps(pub, indent=2, ensure_ascii=False))
    else:
        avail = [k for k, v in rep["tools"].items() if v.get("available")]
        print(f"READY mode={rep['discovery_mode']} c_build={rep['c_build_ready']} rtl_sim={rep['rtl_sim_ready']} tools={','.join(avail)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
