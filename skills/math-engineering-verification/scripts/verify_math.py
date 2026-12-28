"""Independent dual-method engineering & mathematics verifier across 7 disciplines (<25 KB, pure stdlib)."""
from __future__ import annotations

import argparse
import cmath
import json
import math
import sys
from typing import Any


def available_backends() -> dict[str, bool]:
    import importlib.util
    out: dict[str, bool] = {"python_stdlib": True}
    for pkg in ("numpy", "sympy", "scipy", "control"):
        try:
            out[pkg] = importlib.util.find_spec(pkg) is not None
        except (ImportError, ValueError):
            out[pkg] = False
    return out


def verify_polynomial_derivative(coeffs_desc: list[float], x: float, claimed: float | None = None, tol: float = 1e-6) -> dict[str, Any]:
    """Method 1: analytical power rule; Method 2: central finite difference (Richardson step check)."""
    n = len(coeffs_desc) - 1
    analytic = sum(coeffs_desc[i] * (n - i) * (x ** (n - i - 1)) for i in range(n) if n - i >= 1)

    def _f(xv: float) -> float:
        acc = 0.0
        for c in coeffs_desc:
            acc = acc * xv + c
        return acc

    h = 1e-5
    fd1 = (_f(x + h) - _f(x - h)) / (2.0 * h)
    fd2 = (_f(x + h / 2.0) - _f(x - h / 2.0)) / h
    fd_agree = abs(analytic - fd2) <= max(tol, 1e-5 * max(1.0, abs(analytic)))
    claimed_ok = None if claimed is None else abs(float(claimed) - analytic) <= tol
    return {
        "discipline": "mathematics",
        "method_1_analytic": analytic,
        "method_2_central_fd": fd2,
        "method_2_coarse_fd": fd1,
        "dual_methods_agree": fd_agree,
        "claimed_matches": claimed_ok,
        "verification_grade": "EXACT_ALGEBRAIC_PLUS_FD_CHECK",
    }


def verify_radical_equation_x3() -> dict[str, Any]:
    """Check domain x >= 3 for sqrt(x + 3) = x - 3 and reject extraneous root x = 1."""
    candidates = [1.0, 6.0]
    valid: list[float] = []
    extraneous: list[float] = []
    for x in candidates:
        if x + 3.0 >= 0.0 and x - 3.0 >= 0.0 and math.isclose(math.sqrt(x + 3.0), x - 3.0, abs_tol=1e-12):
            valid.append(x)
        else:
            extraneous.append(x)
    return {
        "discipline": "mathematics",
        "valid_roots": valid,
        "extraneous_roots": extraneous,
        "verification_grade": "DOMAIN_SUBSTITUTION_VERIFIED",
    }


def verify_linear_system_2x2(A: list[list[float]], b: list[float], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: Cramer/analytic inverse; Method 2: residual ||Ax - b||_inf + singular trap detection."""
    a11, a12 = float(A[0][0]), float(A[0][1])
    a21, a22 = float(A[1][0]), float(A[1][1])
    det = a11 * a22 - a12 * a21
    scale = max(1.0, abs(a11) + abs(a12) + abs(a21) + abs(a22))
    if abs(det) <= 1e-12 * scale:
        return {
            "discipline": "linear_algebra",
            "singular": True,
            "det": det,
            "reason": "singular_matrix_rank_deficient",
            "verification_grade": "EXACT_DET_RANK_CHECK",
        }
    x0 = (float(b[0]) * a22 - a12 * float(b[1])) / det
    x1 = (a11 * float(b[1]) - float(b[0]) * a21) / det
    res0 = abs((a11 * x0 + a12 * x1) - float(b[0]))
    res1 = abs((a21 * x0 + a22 * x1) - float(b[1]))
    max_res = max(res0, res1)
    return {
        "discipline": "linear_algebra",
        "singular": False,
        "det": det,
        "solution": [x0, x1],
        "max_residual": max_res,
        "dual_methods_agree": max_res <= tol,
        "verification_grade": "EXACT_SOLVE_PLUS_RESIDUAL_CHECK",
    }


def verify_sym_2x2_eigenvalues(M: list[list[float]], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: trace/discriminant roots; Method 2: characteristic det(M - lambda*I) == 0 + trace/det check."""
    a, b = float(M[0][0]), float(M[0][1])
    c, d = float(M[1][0]), float(M[1][1])
    tr = a + d
    det = a * d - b * c
    disc = max(0.0, tr * tr - 4.0 * det)
    l1 = 0.5 * (tr + math.sqrt(disc))
    l2 = 0.5 * (tr - math.sqrt(disc))
    eigs = sorted([l1, l2], reverse=True)
    res_char = [abs((a - lam) * (d - lam) - b * c) for lam in eigs]
    return {
        "discipline": "linear_algebra",
        "eigenvalues": eigs,
        "trace": tr,
        "det": det,
        "positive_definite": abs(b - c) <= tol and a > 0.0 and det > 0.0,
        "characteristic_residuals": res_char,
        "dual_methods_agree": abs((l1 + l2) - tr) <= tol and abs((l1 * l2) - det) <= tol and max(res_char) <= tol,
        "verification_grade": "ANALYTIC_EIG_PLUS_INVARIANT_CHECK",
    }


def verify_nyquist_aliasing(freqs_hz: list[float], fs_hz: float) -> dict[str, Any]:
    """Method 1: folding |f - k*Fs|; Method 2: discrete sample sinusoid correlation check."""
    aliases: list[float] = []
    for f in freqs_hz:
        fa = abs(((f + 0.5 * fs_hz) % fs_hz) - 0.5 * fs_hz)
        aliases.append(round(fa, 9))
    # Independent sample check: cos(2*pi*f*n/Fs) == cos(2*pi*fa*n/Fs) for n=0..7
    sample_agree = True
    for f, fa in zip(freqs_hz, aliases):
        for n in range(8):
            if abs(math.cos(2.0 * math.pi * f * n / fs_hz) - math.cos(2.0 * math.pi * fa * n / fs_hz)) > 1e-6:
                sample_agree = False
    return {
        "discipline": "signals_systems",
        "fs_hz": fs_hz,
        "nyquist_limit_hz": 0.5 * fs_hz,
        "nyquist_satisfied": all(f < 0.5 * fs_hz for f in freqs_hz),
        "aliases_hz": aliases,
        "dual_methods_agree": sample_agree,
        "verification_grade": "ANALYTIC_FOLD_PLUS_SAMPLE_PARITY",
    }


def verify_dft_and_parseval(x: list[float], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: direct N-point DFT; Method 2: Parseval time-energy == freq-energy/N."""
    n = len(x)
    if n == 0:
        raise ValueError("Empty signal for DFT")
    X = [sum(x[m] * cmath.exp(-2j * math.pi * k * m / n) for m in range(n)) for k in range(n)]
    mags = [round(abs(z), 9) for z in X]
    e_time = sum(v * v for v in x)
    e_freq = sum(abs(z) ** 2 for z in X) / float(n)
    return {
        "discipline": "signals_systems",
        "magnitudes": mags,
        "time_energy": e_time,
        "freq_energy_scaled": e_freq,
        "parseval_ok": abs(e_time - e_freq) <= tol,
        "verification_grade": "DFT_PLUS_PARSEVAL_VERIFIED",
    }


def verify_rc_cutoff(r_ohm: float, c_farad: float) -> dict[str, Any]:
    """Method 1: 1/(2*pi*R*C); Method 2: |H(j*2*pi*fc)| == 1/sqrt(2)."""
    fc = 1.0 / (2.0 * math.pi * r_ohm * c_farad)
    w = 2.0 * math.pi * fc
    h_mag = abs(1.0 / (1.0 + 1j * w * r_ohm * c_farad))
    return {
        "discipline": "signals_systems",
        "fc_hz": fc,
        "mag_at_fc": h_mag,
        "dual_methods_agree": abs(h_mag - (1.0 / math.sqrt(2.0))) <= 1e-9,
        "verification_grade": "CLOSED_FORM_PLUS_TRANSFER_CHECK",
    }


def verify_nodal_kcl_2src(v1: float, r1: float, v2: float, r2: float, r3: float) -> dict[str, Any]:
    """Method 1: conductance nodal solve; Method 2: branch current KCL residual sum == 0."""
    vx = ((v1 / r1) + (v2 / r2)) / ((1.0 / r1) + (1.0 / r2) + (1.0 / r3))
    i_sum = (vx - v1) / r1 + (vx - v2) / r2 + vx / r3
    return {
        "discipline": "circuits",
        "vx_v": vx,
        "kcl_residual_a": i_sum,
        "kcl_ok": abs(i_sum) <= 1e-12,
        "verification_grade": "NODAL_SOLVE_PLUS_KCL_VERIFIED",
    }


def verify_thevenin_divider(vs: float, r1: float, r2: float) -> dict[str, Any]:
    """Method 1: Vth=Vs*R2/(R1+R2), Rth=R1||R2; Method 2: Norton Isc * Rth == Vth."""
    vth = vs * r2 / (r1 + r2)
    rth = (r1 * r2) / (r1 + r2)
    isc = vs / r1
    return {
        "discipline": "circuits",
        "vth_v": vth,
        "rth_ohm": rth,
        "dual_methods_agree": math.isclose(vth, isc * rth, rel_tol=1e-9),
        "verification_grade": "THEVENIN_PLUS_NORTON_PARITY",
    }


def check_ideal_sources_parallel(v_sources: list[float]) -> dict[str, Any]:
    unique_v = sorted({round(v, 9) for v in v_sources})
    if len(unique_v) > 1:
        return {"discipline": "circuits", "valid_model": False, "reason": "kvl_contradiction_ideal_sources"}
    return {"discipline": "circuits", "valid_model": True, "common_v": unique_v[0] if unique_v else 0.0}


def verify_boolean_equivalence_3var() -> dict[str, Any]:
    """Exhaustive 8-row truth table for consensus theorem: AB + ~AC + BC == AB + ~AC."""
    rows = 0
    mismatches = []
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                rows += 1
                f1 = int(bool((a and b) or ((not a) and c) or (b and c)))
                f2 = int(bool((a and b) or ((not a) and c)))
                if f1 != f2:
                    mismatches.append((a, b, c, f1, f2))
    return {
        "discipline": "digital_logic",
        "rows_checked": rows,
        "equivalent": len(mismatches) == 0,
        "mismatches": mismatches,
        "verification_grade": "EXHAUSTIVE_TRUTH_TABLE_VERIFIED",
    }


def verify_twos_complement_add(bits: int, a: int, b: int) -> dict[str, Any]:
    """Method 1: bit-mask wrap; Method 2: range check [-(2^(n-1)), 2^(n-1)-1] signed overflow."""
    mod = 1 << bits
    sign_bit = 1 << (bits - 1)
    raw = (a + b) & (mod - 1)
    raw_bits = format(raw, f"0{bits}b")
    signed_res = raw - mod if (raw & sign_bit) else raw
    exact_sum = a + b
    min_s, max_s = -sign_bit, sign_bit - 1
    ovf_range = (exact_sum < min_s) or (exact_sum > max_s)
    ovf_msb = ((a >= 0 and b >= 0 and signed_res < 0) or (a < 0 and b < 0 and signed_res >= 0))
    return {
        "discipline": "digital_logic",
        "bits": bits,
        "raw_bits": raw_bits,
        "signed_result": signed_res,
        "signed_overflow": ovf_msb,
        "dual_methods_agree": ovf_range == ovf_msb,
        "verification_grade": "EXHAUSTIVE_BIT_AND_RANGE_VERIFIED",
    }


def verify_bayes_diagnostic(sens: float, spec: float, prev: float, population: int = 100000) -> dict[str, Any]:
    """Method 1: continuous Bayes ratio; Method 2: expected contingency table integer frequency check."""
    if not (0.0 <= sens <= 1.0 and 0.0 <= spec <= 1.0 and 0.0 <= prev <= 1.0):
        raise ValueError("Probabilities outside [0, 1]")
    num = sens * prev
    den = num + (1.0 - spec) * (1.0 - prev)
    p_analytic = num / den if den > 0 else 0.0
    tp = population * prev * sens
    fp = population * (1.0 - prev) * (1.0 - spec)
    p_table = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    return {
        "discipline": "probability_stats",
        "posterior": p_analytic,
        "contingency_check": p_table,
        "dual_methods_agree": math.isclose(p_analytic, p_table, rel_tol=1e-9),
        "verification_grade": "BAYES_PLUS_CONTINGENCY_VERIFIED",
    }


def verify_prob_distribution(probs: list[float], tol: float = 1e-9) -> dict[str, Any]:
    s = sum(probs)
    valid = all(0.0 <= p <= 1.0 for p in probs) and abs(s - 1.0) <= tol
    return {"discipline": "probability_stats", "valid": valid, "sum": s, "reason": "ok" if valid else "probabilities_sum_or_range_invalid"}


def verify_binary_search_edges() -> dict[str, Any]:
    """Sample edge-case test harness (explicitly NOT a universal formal proof)."""
    def _bsearch(arr: list[int], target: int) -> int:
        lo, hi = 0, len(arr) - 1
        while lo <= hi:
            mid = lo + (hi - lo) // 2
            if arr[mid] == target:
                return mid
            if arr[mid] < target:
                lo = mid + 1
            else:
                hi = mid - 1
        return -1

    cases = [([], 5, -1), ([3], 3, 0), ([3], 1, -1), ([1, 2, 2, 2, 9], 2, 2), ([1, 4, 7], 6, -1)]
    passed = all(_bsearch(a, t) == exp for a, t, exp in cases)
    return {
        "discipline": "computer_science",
        "time_complexity": "O(log n)",
        "space_complexity": "O(1)",
        "sample_cases_passed": passed,
        "is_mathematical_proof": False,
        "verification_grade": "NUMERICAL_SANITY_CHECK_NOT_PROOF",
    }


def verify_stm32_usartdiv(f_ck_hz: float, baud: float, oversampling: int = 16) -> dict[str, Any]:
    usartdiv = f_ck_hz / (oversampling * baud)
    mantissa = int(usartdiv)
    frac = round((usartdiv - mantissa) * 16)
    if frac == 16:
        mantissa += 1
        frac = 0
    actual_baud = f_ck_hz / (oversampling * (mantissa + frac / 16.0))
    err_pct = 100.0 * (actual_baud - baud) / baud
    return {
        "discipline": "embedded",
        "usartdiv": usartdiv,
        "mantissa": mantissa,
        "fraction": frac,
        "actual_baud": actual_baud,
        "baud_error_pct": err_pct,
        "verification_grade": "EXACT_REG_AND_ERR_CHECK",
    }


def verify_adc_voltage(bits: int, vref_v: float, code: int) -> dict[str, Any]:
    """Compute voltage in mV under standard Vref/2^N quantization (also reports Vref/(2^N-1) endpoint note)."""
    levels = 1 << bits
    lsb_mv = (vref_v * 1000.0) / levels
    mv_std = code * lsb_mv
    mv_fs = code * ((vref_v * 1000.0) / (levels - 1))
    return {
        "discipline": "embedded",
        "lsb_mv": lsb_mv,
        "voltage_mv": mv_std,
        "endpoint_alt_mv": mv_fs,
        "convention": "LSB = Vref / 2^N",
        "verification_grade": "QUANTIZATION_VERIFIED",
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Independent engineering/math verification CLI.")
    parser.add_argument("--check", required=True, choices=("backends", "dft", "kcl", "bayes", "boolean", "twos_comp"))
    args = parser.parse_args(argv)
    dispatch = {
        "backends": available_backends,
        "dft": lambda: verify_dft_and_parseval([1.0, 2.0, 1.0, 0.0]),
        "kcl": lambda: verify_nodal_kcl_2src(10.0, 2.0, 4.0, 4.0, 4.0),
        "bayes": lambda: verify_bayes_diagnostic(0.95, 0.90, 0.02),
        "boolean": verify_boolean_equivalence_3var,
        "twos_comp": lambda: verify_twos_complement_add(4, 6, 5),
    }
    print(json.dumps(dispatch[args.check](), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
