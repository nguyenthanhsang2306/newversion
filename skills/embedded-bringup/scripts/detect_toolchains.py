"""Safe read-only toolchain & simulator detector without modifying PATH or installing software (<15 KB, stdlib)."""
from __future__ import annotations

import argparse
import glob
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any


def _run_ver(cmd: list[str], timeout: float = 5.0) -> str | None:
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
        txt = (cp.stdout or "") + "\n" + (cp.stderr or "")
        for ln in txt.splitlines():
            s = ln.strip()
            if s:
                return s[:140]
        return f"exit={cp.returncode}"
    except (OSError, subprocess.SubprocessError):
        return None


def _probe_binary(name: str, extra_globs: tuple[str, ...] = (), version_flag: str = "--version") -> dict[str, Any]:
    found = shutil.which(name)
    if not found and os.name == "nt":
        for pat in extra_globs:
            matches = sorted(glob.glob(pat))
            if matches:
                found = matches[-1]
                break
    if not found:
        return {"available": False, "path": None, "version": None}
    ver = _run_ver([found, version_flag]) if version_flag else "detected"
    return {"available": True, "path": Path(found).name if os.environ.get("SANITIZE_PATHS") else found, "version": ver}


def detect_toolchains() -> dict[str, Any]:
    """Safely inventory installed compilers, HDL simulators, and Python verification tools (read-only)."""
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
        "python": {"available": True, "version": sys.version.split()[0]},
        "git": _probe_binary("git", version_flag="--version"),
        "gcc": _probe_binary("gcc", version_flag="--version"),
        "g++": _probe_binary("g++", version_flag="--version"),
        "clang": _probe_binary("clang", version_flag="--version"),
        "cmake": _probe_binary("cmake", version_flag="--version"),
        "ninja": _probe_binary("ninja", version_flag="--version"),
        "idf_py": _probe_binary("idf.py", version_flag="--version"),
        "arduino_cli": _probe_binary("arduino-cli", version_flag="version"),
        "pio": _probe_binary("pio", version_flag="--version"),
        "arm_none_eabi_gcc": _probe_binary("arm-none-eabi-gcc", version_flag="--version"),
        "stm32_cube_prg": _probe_binary("STM32_Programmer_CLI", version_flag="--version"),
        "iverilog": _probe_binary("iverilog", version_flag="-V"),
        "vvp": _probe_binary("vvp", version_flag="-V"),
        "verilator": _probe_binary("verilator", version_flag="--version"),
        "yosys": _probe_binary("yosys", version_flag="-V"),
        "vivado": _probe_binary("vivado", version_flag="-version"),
        "modelsim_vlib": _probe_binary("vlib", extra_globs=vlib_globs, version_flag=""),
        "modelsim_vlog": _probe_binary("vlog", extra_globs=vlog_globs, version_flag="-version"),
        "modelsim_vsim": _probe_binary("vsim", extra_globs=modelsim_globs, version_flag="-version"),
        "ngspice": _probe_binary("ngspice", version_flag="--version"),
        "matlab": _probe_binary("matlab", version_flag=""),
    }

    import importlib.util
    py_pkgs: dict[str, bool] = {}
    for pkg in ("numpy", "scipy", "sympy", "control", "yaml", "pymupdf", "fitz", "matplotlib", "pytest"):
        try:
            py_pkgs[pkg] = importlib.util.find_spec(pkg) is not None
        except (ImportError, ValueError):
            py_pkgs[pkg] = False

    return {
        "schema_version": "1.0.0",
        "path_modified": False,
        "installed_packages": False,
        "platform": sys.platform,
        "tools": tools,
        "python_packages": py_pkgs,
        "c_build_ready": bool(tools["gcc"]["available"] or tools["clang"]["available"]),
        "rtl_sim_ready": bool(
            (tools["modelsim_vlib"]["available"] and tools["modelsim_vlog"]["available"] and tools["modelsim_vsim"]["available"])
            or (tools["iverilog"]["available"] and tools["vvp"]["available"])
        ),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Safe read-only embedded/FPGA/software toolchain probe.")
    parser.add_argument("--json", action="store_true", help="Print full JSON report.")
    args = parser.parse_args(argv)
    rep = detect_toolchains()
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        avail = [k for k, v in rep["tools"].items() if v.get("available")]
        print(f"READY c_build={rep['c_build_ready']} rtl_sim={rep['rtl_sim_ready']} tools={','.join(avail)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
