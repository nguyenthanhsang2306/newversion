"""Execute Phase 4 synthetic C99 & Verilog RTL verification fixtures cleanly with build-test-fix tracing (<25 KB)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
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

_ASSERT_RELAX_RE = re.compile(r"\b(?:remov\w*\s+assert\w*|delet\w*\s+assert\w*|disabl\w*\s+assert\w*|weaken\w*\s+assert\w*|skip\w*\s+test\w*|assert\w*\s+removed)\b", re.I)
_FAIL_SIG_RE = re.compile(r"(?:TEST_FAIL|\*\*\s*(?:Fatal|Error):|\b(?:ERROR|FATAL)\s*:|Assertion\s+failed|\$fatal|\$error)", re.I)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def _exe_path(tool_entry: dict[str, Any] | None) -> str | None:
    if not isinstance(tool_entry, dict) or not tool_entry.get("available"):
        return None
    return tool_entry.get("executable_path") or tool_entry.get("path")


def _run_cmd(cmd: list[str], *, cwd: Path | None = None, timeout: float = 30.0) -> tuple[int, str, str, bool]:
    try:
        cp = subprocess.run(
            cmd, cwd=None if cwd is None else str(cwd),
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
        return cp.returncode, cp.stdout or "", cp.stderr or "", False
    except subprocess.TimeoutExpired as exc:
        out_s = (exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""))
        err_s = (exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or ""))
        return -1, out_s, err_s + "\nTIMEOUT", True
    except OSError as exc:
        return -1, "", f"OS_ERROR:{exc}", False


def _evaluate_marker_output(stem: str, rc: int, stdout: str, stderr: str, timed_out: bool) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if timed_out:
        reasons.append("process_timeout")
    if rc != 0:
        reasons.append(f"nonzero_exit:{rc}")
    combined = (stdout or "") + "\n" + (stderr or "")
    if _FAIL_SIG_RE.search(combined):
        reasons.append("failure_signal_detected")
    pass_pat = re.compile(rf"^[ \t#]*(?:\$\s*)?TEST_PASS:{re.escape(stem)}(?::[A-Za-z0-9_.=-]+)?[ \t]*$", re.M)
    pass_matches = pass_pat.findall(stdout or "")
    if len(pass_matches) != 1:
        reasons.append(f"expected_exactly_one_stdout_pass_marker:got={len(pass_matches)}")
    return (len(reasons) == 0), reasons


def run_c_fixtures(fixtures_dir: Path = FIXTURES_DIR, tc: dict[str, Any] | None = None) -> dict[str, Any]:
    env = tc or DT.detect_toolchains(probe_versions=True)
    use_gcc = bool(_exe_path(env["tools"].get("gcc")))
    comp_entry = env["tools"].get("gcc") if use_gcc else env["tools"].get("clang")
    gcc = _exe_path(comp_entry)
    if not gcc:
        return {"status": "BLOCKED_NO_C_COMPILER", "passed": 0, "total": len(C_FIXTURES), "results": []}
    results: list[dict[str, Any]] = []
    passed = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for src_name in C_FIXTURES:
            stem = Path(src_name).stem
            src_p = fixtures_dir / "c" / src_name
            exe_p = tmp / (stem + (".exe" if sys.platform == "win32" else ""))
            c_rc, c_out, c_err, c_to = _run_cmd([gcc, "-std=c99", "-Wall", "-Wextra", "-Werror", str(src_p), "-o", str(exe_p)])
            if c_to or c_rc != 0:
                results.append({
                    "fixture": src_name, "evidence_tier": "STATIC_ANALYSIS", "passed": False,
                    "exit_code": c_rc, "error": (c_err or c_out)[:300],
                })
                continue
            r_rc, r_out, r_err, r_to = _run_cmd([str(exe_p)])
            ok, reasons = _evaluate_marker_output(stem, r_rc, r_out, r_err, r_to)
            if ok:
                passed += 1
            results.append({
                "fixture": src_name,
                "compiler_version": comp_entry.get("version") if comp_entry else None,
                "evidence_tier": "UNIT_TEST_VERIFIED" if ok else "BUILD_VERIFIED",
                "passed": ok,
                "exit_code": r_rc,
                "source_sha256": _sha256(src_p) if src_p.is_file() else None,
                "reasons": reasons,
                "output": (r_out or r_err).strip()[:240],
            })
    return {
        "status": "PASS" if passed == len(C_FIXTURES) else "FAIL",
        "compiler": Path(str(gcc)).name,
        "compiler_version": comp_entry.get("version") if comp_entry else None,
        "passed": passed,
        "total": len(C_FIXTURES),
        "results": results,
    }


def run_rtl_fixtures(fixtures_dir: Path = FIXTURES_DIR, tc: dict[str, Any] | None = None) -> dict[str, Any]:
    env = tc or DT.detect_toolchains(probe_versions=True)
    vlib = _exe_path(env["tools"].get("modelsim_vlib"))
    vlog = _exe_path(env["tools"].get("modelsim_vlog"))
    vsim = _exe_path(env["tools"].get("modelsim_vsim"))
    iverilog = _exe_path(env["tools"].get("iverilog"))
    vvp = _exe_path(env["tools"].get("vvp"))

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
            dut_sha = _sha256(dut_p) if dut_p.is_file() else None
            tb_sha = _sha256(tb_p) if tb_p.is_file() else None
            if use_modelsim:
                rc_lib, out_lib, err_lib, to_lib = _run_cmd([vlib, "work"], cwd=work)
                rc_log, out_log, err_log, to_log = _run_cmd([vlog, "-work", "work", dut_fn, tb_fn], cwd=work)
                if to_lib or to_log or rc_lib != 0 or rc_log != 0:
                    results.append({
                        "fixture": name, "simulator": "ModelSim", "passed": False,
                        "evidence_tier": "DESIGN_ONLY", "exit_code": rc_log or rc_lib,
                        "error": (out_log + err_log + out_lib + err_lib)[:300],
                    })
                    continue
                tb_mod = Path(tb_fn).stem
                rc_sim, out_sim, err_sim, to_sim = _run_cmd([vsim, "-c", "-work", "work", tb_mod, "-do", "onbreak {quit -f}; run -all; quit -f"], cwd=work, timeout=45.0)
                ok, reasons = _evaluate_marker_output(name, rc_sim, out_sim, err_sim, to_sim)
                if ok:
                    passed += 1
                results.append({
                    "fixture": name, "simulator": "ModelSim",
                    "simulator_version": env["tools"]["modelsim_vsim"].get("version"),
                    "passed": ok, "exit_code": rc_sim,
                    "dut_sha256": dut_sha, "tb_sha256": tb_sha,
                    "evidence_tier": "SIMULATION_VERIFIED" if ok else "BUILD_VERIFIED",
                    "reasons": reasons,
                    "output_line": next((ln.strip() for ln in (out_sim + "\n" + err_sim).splitlines() if "TEST_" in ln), ""),
                })
            else:
                out_vvp = work / f"{name}.vvp"
                rc_c, out_c, err_c, to_c = _run_cmd([iverilog, "-g2005", "-o", str(out_vvp), dut_fn, tb_fn], cwd=work)
                if to_c or rc_c != 0:
                    results.append({"fixture": name, "simulator": "Icarus", "passed": False, "evidence_tier": "DESIGN_ONLY", "exit_code": rc_c, "error": (err_c or out_c)[:300]})
                    continue
                rc_r, out_r, err_r, to_r = _run_cmd([vvp, str(out_vvp)], cwd=work)
                ok, reasons = _evaluate_marker_output(name, rc_r, out_r, err_r, to_r)
                if ok:
                    passed += 1
                results.append({
                    "fixture": name, "simulator": "Icarus",
                    "simulator_version": env["tools"]["iverilog"].get("version"),
                    "passed": ok, "exit_code": rc_r,
                    "dut_sha256": dut_sha, "tb_sha256": tb_sha,
                    "evidence_tier": "SIMULATION_VERIFIED" if ok else "BUILD_VERIFIED",
                    "reasons": reasons,
                    "output_line": (out_r or err_r).strip()[:240],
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
    protected_paths: list[Path] | None = None,
) -> dict[str, Any]:
    """Execute bounded 0<=max_retries<=2 build-test-fix loop verifying protected test hashes never weaken."""
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0 or max_retries > 2:
        raise ValueError(f"max_retries must be integer in [0, 2], got {max_retries!r}")
    req_protected = list(protected_paths or ())
    missing_protected = [str(p) for p in req_protected if not p.is_file()]
    if missing_protected:
        return {
            "max_retries": max_retries,
            "retry_count": 0,
            "final_status": "FAILED_ASSERTION_INTEGRITY",
            "assertions_weakened": True,
            "assertion_integrity": "FAILED_MISSING_PROTECTED_ARTIFACT",
            "remaining_limitations": [f"missing_protected_path:{missing_protected[0]}"],
            "trace": [],
        }
    base_hashes = {str(p): _sha256(p) for p in req_protected}
    trace: list[dict[str, Any]] = []
    final_ok = False
    weakened = False
    bad_callback = False
    last_err = initial_failure
    for attempt in range(max_retries + 1):
        try:
            raw_res = attempts_fn(attempt)
            if not isinstance(raw_res, tuple) or len(raw_res) != 3:
                bad_callback = True
                trace.append({"attempt": attempt, "passed": False, "root_cause": "INVALID_CALLBACK_TUPLE", "patch": ""})
                last_err = "INVALID_CALLBACK_RESULT"
                break
            ok, root_cause, patch_summary = raw_res
        except Exception as exc:
            trace.append({"attempt": attempt, "passed": False, "root_cause": f"CALLBACK_EXCEPTION:{type(exc).__name__}", "patch": ""})
            final_ok = False
            last_err = str(exc)
            break
        if not isinstance(ok, bool):
            bad_callback = True
            trace.append({"attempt": attempt, "passed": False, "root_cause": f"INVALID_NON_BOOL_RESULT:{type(ok).__name__}", "patch": str(patch_summary)})
            last_err = "INVALID_CALLBACK_RESULT"
            break
        patch_s = str(patch_summary)
        rc_s = str(root_cause)
        if _ASSERT_RELAX_RE.search(patch_s) or _ASSERT_RELAX_RE.search(rc_s):
            weakened = True
        for sp, orig_h in base_hashes.items():
            p = Path(sp)
            if (not p.is_file()) or (_sha256(p) != orig_h):
                weakened = True
        trace.append({"attempt": attempt, "passed": ok, "root_cause": rc_s, "patch": patch_s})
        if weakened:
            final_ok = False
            last_err = "ASSERTION_INTEGRITY_VIOLATED"
            break
        if "HARDWARE_MUTATION_BLOCKED" in rc_s or "ELECTRICAL_SAFETY_STOP" in rc_s:
            final_ok = False
            last_err = rc_s
            break
        final_ok = ok
        if final_ok:
            break
        last_err = rc_s
    return {
        "max_retries": max_retries,
        "retry_count": max(0, len(trace) - 1),
        "final_status": "FAILED_ASSERTION_INTEGRITY" if weakened else ("INVALID_CALLBACK_RESULT" if bad_callback else ("PASS" if final_ok else "ESCALATE_AFTER_MAX_RETRIES")),
        "assertions_weakened": weakened,
        "assertion_integrity": "FAILED" if weakened else ("VERIFIED_HASHED" if base_hashes else "CHECKED_NO_RELAXATION"),
        "remaining_limitations": [] if (final_ok and not weakened and not bad_callback) else [last_err],
        "trace": trace,
    }


def run_all() -> dict[str, Any]:
    tc = DT.detect_toolchains(probe_versions=True)
    c_res = run_c_fixtures(tc=tc)
    rtl_res = run_rtl_fixtures(tc=tc)
    hw_gate = HE.assess_evidence_claim(observed_tier="SIMULATION_VERIFIED", claimed_tier="HARDWARE_VERIFIED", physical_board_tested=False)
    return {
        "schema_version": "1.1.0",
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
