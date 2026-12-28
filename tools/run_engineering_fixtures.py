"""Execute Phase 4 synthetic C99 & Verilog RTL verification fixtures cleanly with build-test-fix tracing (<25 KB)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = str(Path(__file__).resolve().parent)
EB_SCRIPTS = str(ROOT / "skills" / "embedded-bringup" / "scripts")
for _p in (TOOLS_DIR, EB_SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import detect_toolchains as DT  # noqa: E402
import hardware_evidence as HE  # noqa: E402

FIXTURES_DIR = ROOT / "tests" / "fixtures" / "v52_engineering"
RTL_FIXTURES: tuple[tuple[str, str, str], ...] = (
    ("counter", "counter.v", "tb_counter.v"),
    ("sync_fifo", "sync_fifo.v", "tb_sync_fifo.v"),
    ("fsm_seq_detector", "fsm_seq_detector.v", "tb_fsm_seq_detector.v"),
    ("signed_alu", "signed_alu.v", "tb_signed_alu.v"),
    ("uart_tx_rx", "uart_tx_rx.v", "tb_uart_tx_rx.v"),
    ("axis_pipe", "axis_pipe.v", "tb_axis_pipe.v"),
)
C_FIXTURES: tuple[str, ...] = (
    "esp32_s3_ringbuf_backpressure.c",
    "stm32_uart_idle_dma_sim.c",
    "swe_lru_cache_test.c",
)


def _run_cmd(cmd: list[str], *, cwd: Path | None = None, timeout: float = 30.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=None if cwd is None else str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def run_c_fixtures(fixtures_dir: Path = FIXTURES_DIR, tc: dict[str, Any] | None = None) -> dict[str, Any]:
    env = tc or DT.detect_toolchains()
    gcc = env["tools"]["gcc"]["path"] or env["tools"]["clang"]["path"]
    if not gcc:
        return {"status": "BLOCKED_NO_C_COMPILER", "passed": 0, "total": len(C_FIXTURES), "results": []}
    results: list[dict[str, Any]] = []
    passed = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for src_name in C_FIXTURES:
            src_p = fixtures_dir / "c" / src_name
            exe_p = tmp / (Path(src_name).stem + (".exe" if sys.platform == "win32" else ""))
            comp = _run_cmd([gcc, "-std=c99", "-Wall", "-Wextra", "-Werror", str(src_p), "-o", str(exe_p)])
            if comp.returncode != 0:
                results.append({"fixture": src_name, "evidence_tier": "STATIC_ANALYSIS", "passed": False, "error": comp.stderr[:300]})
                continue
            run = _run_cmd([str(exe_p)])
            ok = run.returncode == 0 and f"TEST_PASS:{Path(src_name).stem}" in run.stdout
            if ok:
                passed += 1
            results.append({
                "fixture": src_name,
                "evidence_tier": "UNIT_TEST_VERIFIED" if ok else "BUILD_VERIFIED",
                "passed": ok,
                "output": run.stdout.strip(),
            })
    return {
        "status": "PASS" if passed == len(C_FIXTURES) else "FAIL",
        "compiler": Path(str(gcc)).name,
        "passed": passed,
        "total": len(C_FIXTURES),
        "results": results,
    }


def run_rtl_fixtures(fixtures_dir: Path = FIXTURES_DIR, tc: dict[str, Any] | None = None) -> dict[str, Any]:
    env = tc or DT.detect_toolchains()
    vlib = env["tools"]["modelsim_vlib"]["path"]
    vlog = env["tools"]["modelsim_vlog"]["path"]
    vsim = env["tools"]["modelsim_vsim"]["path"]
    iverilog = env["tools"]["iverilog"]["path"]
    vvp = env["tools"]["vvp"]["path"]

    use_modelsim = bool(vlib and vlog and vsim)
    use_icarus = bool(iverilog and vvp)
    if not use_modelsim and not use_icarus:
        return {"status": "BLOCKED_NO_RTL_SIMULATOR", "passed": 0, "total": len(RTL_FIXTURES), "results": []}

    results: list[dict[str, Any]] = []
    passed = 0
    for name, dut_fn, tb_fn in RTL_FIXTURES:
        dut_p = fixtures_dir / "rtl" / dut_fn
        tb_p = fixtures_dir / "rtl" / tb_fn
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            shutil.copy2(dut_p, work / dut_fn)
            shutil.copy2(tb_p, work / tb_fn)
            if use_modelsim:
                r_lib = _run_cmd([vlib, "work"], cwd=work)
                r_log = _run_cmd([vlog, "-work", "work", dut_fn, tb_fn], cwd=work)
                if r_lib.returncode != 0 or r_log.returncode != 0:
                    results.append({"fixture": name, "simulator": "ModelSim", "passed": False, "evidence_tier": "DESIGN_ONLY", "error": (r_log.stdout + r_log.stderr)[:300]})
                    continue
                tb_mod = Path(tb_fn).stem
                r_sim = _run_cmd([vsim, "-c", "-work", "work", tb_mod, "-do", "onbreak {quit -f}; run -all; quit -f"], cwd=work, timeout=45.0)
                out = r_sim.stdout + "\n" + r_sim.stderr
                ok = r_sim.returncode == 0 and f"TEST_PASS:{name}" in out and "TEST_FAIL" not in out
                if ok:
                    passed += 1
                results.append({
                    "fixture": name,
                    "simulator": "ModelSim",
                    "passed": ok,
                    "evidence_tier": "SIMULATION_VERIFIED" if ok else "BUILD_VERIFIED",
                    "output_line": next((ln.strip() for ln in out.splitlines() if "TEST_" in ln), ""),
                })
            else:
                out_vvp = work / f"{name}.vvp"
                r_c = _run_cmd([iverilog, "-g2005", "-o", str(out_vvp), dut_fn, tb_fn], cwd=work)
                if r_c.returncode != 0:
                    results.append({"fixture": name, "simulator": "Icarus", "passed": False, "evidence_tier": "DESIGN_ONLY", "error": r_c.stderr[:300]})
                    continue
                r_r = _run_cmd([vvp, str(out_vvp)], cwd=work)
                ok = r_r.returncode == 0 and f"TEST_PASS:{name}" in r_r.stdout and "TEST_FAIL" not in r_r.stdout
                if ok:
                    passed += 1
                results.append({
                    "fixture": name,
                    "simulator": "Icarus",
                    "passed": ok,
                    "evidence_tier": "SIMULATION_VERIFIED" if ok else "BUILD_VERIFIED",
                    "output_line": r_r.stdout.strip(),
                })
    return {
        "status": "PASS" if passed == len(RTL_FIXTURES) else "FAIL",
        "simulator": "ModelSim" if use_modelsim else "Icarus",
        "passed": passed,
        "total": len(RTL_FIXTURES),
        "results": results,
    }


def run_bounded_build_test_fix_loop(
    attempts_fn: Any,
    *,
    max_retries: int = 2,
    initial_failure: str = "",
) -> dict[str, Any]:
    """Execute bounded <=2 retry build-test-fix loop without mutating or relaxing assertions."""
    trace: list[dict[str, Any]] = []
    final_ok = False
    last_err = initial_failure
    for attempt in range(max_retries + 1):
        ok, root_cause, patch_summary = attempts_fn(attempt)
        trace.append({
            "attempt": attempt,
            "passed": bool(ok),
            "root_cause": str(root_cause),
            "patch": str(patch_summary),
        })
        final_ok = bool(ok)
        if final_ok:
            break
        last_err = str(root_cause)
    return {
        "max_retries": max_retries,
        "retry_count": max(0, len(trace) - 1),
        "final_status": "PASS" if final_ok else "ESCALATE_AFTER_MAX_RETRIES",
        "assertions_weakened": False,
        "remaining_limitations": [] if final_ok else [last_err],
        "trace": trace,
    }


def run_all() -> dict[str, Any]:
    tc = DT.detect_toolchains()
    c_res = run_c_fixtures(tc=tc)
    rtl_res = run_rtl_fixtures(tc=tc)
    hw_gate = HE.assess_evidence_claim(observed_tier="SIMULATION_VERIFIED", claimed_tier="HARDWARE_VERIFIED", physical_board_tested=False)
    return {
        "schema_version": "1.0.0",
        "hardware_status": "HARDWARE_NOT_TESTED",
        "c_fixtures": c_res,
        "rtl_fixtures": rtl_res,
        "anti_inflation_guard_ok": not hw_gate["allowed"],
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run Phase 4 C99 & Verilog RTL verification suite.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rep = run_all()
    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        print(f"C={rep['c_fixtures']['passed']}/{rep['c_fixtures']['total']} ({rep['c_fixtures']['status']}) | RTL={rep['rtl_fixtures']['passed']}/{rep['rtl_fixtures']['total']} ({rep['rtl_fixtures']['status']}) | HW={rep['hardware_status']}")
    ok = rep["c_fixtures"]["status"] == "PASS" and rep["rtl_fixtures"]["status"] == "PASS" and rep["anti_inflation_guard_ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
