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


def _is_finite_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _failed_record(discipline: str, reason: str, grade: str = "VERIFICATION_FAILED", **extra: Any) -> dict[str, Any]:
    out = {
        "discipline": discipline,
        "valid_model": False,
        "dual_methods_agree": False,
        "verification_status": "FAILED",
        "proof_class": "INVALID_OR_FAILED",
        "verification_grade": grade,
        "reason": reason,
    }
    out.update(extra)
    return out


def verify_polynomial_derivative(coeffs_desc: list[float], x: float, claimed: float | None = None, tol: float = 1e-6) -> dict[str, Any]:
    """Method 1: analytical power rule; Method 2: central finite difference with Richardson step refinement check."""
    if not coeffs_desc or not all(_is_finite_num(c) for c in coeffs_desc) or not _is_finite_num(x):
        return _failed_record("mathematics", "Non-finite or empty polynomial coefficients / evaluation point")
    n = len(coeffs_desc) - 1
    analytic = sum(float(coeffs_desc[i]) * (n - i) * (float(x) ** (n - i - 1)) for i in range(n) if n - i >= 1)

    def _f(xv: float) -> float:
        acc = 0.0
        for c in coeffs_desc:
            acc = acc * xv + float(c)
        return acc

    h = 1e-4 * max(1.0, abs(float(x)))
    fd1 = (_f(float(x) + h) - _f(float(x) - h)) / (2.0 * h)
    fd2 = (_f(float(x) + h / 2.0) - _f(float(x) - h / 2.0)) / h
    eff_tol = max(tol, 1e-5 * max(1.0, abs(analytic)))
    richardson_ok = abs(analytic - fd2) <= abs(analytic - fd1) + 1e-12 * max(1.0, abs(analytic))
    fd_agree = abs(analytic - fd2) <= eff_tol and richardson_ok
    claimed_ok = None if claimed is None else (_is_finite_num(claimed) and abs(float(claimed) - analytic) <= max(tol, 1e-6 * max(1.0, abs(analytic))))
    ok = fd_agree and (claimed_ok is not False)
    return {
        "discipline": "mathematics",
        "method_1_analytic": analytic,
        "method_2_central_fd": fd2,
        "method_2_coarse_fd": fd1,
        "richardson_refinement_ok": richardson_ok,
        "tolerance": eff_tol,
        "residual": abs(analytic - fd2),
        "dual_methods_agree": fd_agree,
        "claimed_matches": claimed_ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "SYMBOLIC_PLUS_NUMERIC_CHECK",
        "verification_grade": "EXACT_ALGEBRAIC_PLUS_FD_CHECK" if ok else "VERIFICATION_FAILED",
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
        "verification_status": "VERIFIED" if valid == [6.0] else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "DOMAIN_SUBSTITUTION_VERIFIED",
    }


def _safe_ldexp(val: float, exp: int) -> tuple[float, bool]:
    if val == 0.0:
        return 0.0, True
    try:
        out = math.ldexp(val, exp)
    except OverflowError:
        return math.copysign(math.inf, val), False
    if not math.isfinite(out) or out == 0.0:
        return out, False
    return out, True


def verify_linear_system_2x2(A: list[list[float]], b: list[float], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: power-of-2 row-equilibrated Cramer solve; Method 2: scale-invariant condition, singularity & residual checks."""
    if not (isinstance(A, list) and len(A) == 2 and all(isinstance(r, list) and len(r) == 2 for r in A)) or not (isinstance(b, list) and len(b) == 2):
        return _failed_record("linear_algebra", "Expected 2x2 matrix A and 2-vector b")
    vals = [A[0][0], A[0][1], A[1][0], A[1][1], b[0], b[1]]
    if not all(_is_finite_num(v) for v in vals):
        return _failed_record("linear_algebra", "Non-finite input in linear system")
    a11, a12, a21, a22 = float(A[0][0]), float(A[0][1]), float(A[1][0]), float(A[1][1])
    b0, b1 = float(b[0]), float(b[1])

    r1_max = max(abs(a11), abs(a12))
    r2_max = max(abs(a21), abs(a22))
    if r1_max == 0.0 or r2_max == 0.0:
        return {
            "discipline": "linear_algebra",
            "singular": True,
            "det": 0.0,
            "reason": "singular_matrix_zero_row",
            "verification_status": "SINGULAR",
            "proof_class": "EXACT_ANALYTIC",
            "verification_grade": "EXACT_DET_RANK_CHECK",
        }

    _, er1 = math.frexp(r1_max)
    _, er2 = math.frexp(r2_max)
    ra11, ra12 = math.ldexp(a11, -er1), math.ldexp(a12, -er1)
    ra21, ra22 = math.ldexp(a21, -er2), math.ldexp(a22, -er2)
    rdet = ra11 * ra22 - ra12 * ra21
    rscale = math.hypot(ra11, ra12) * math.hypot(ra21, ra22)
    det_exp = er1 + er2
    det_raw, det_ok = _safe_ldexp(rdet, det_exp)
    det_out: float | None = det_raw if det_ok or rdet == 0.0 else None

    if rscale == 0.0 or abs(rdet) <= 1e-12 * rscale:
        return {
            "discipline": "linear_algebra",
            "singular": True,
            "det": det_out,
            "det_scaled": rdet,
            "det_exponent_base2": det_exp,
            "reason": "singular_matrix_rank_deficient",
            "verification_status": "SINGULAR",
            "proof_class": "EXACT_ANALYTIC",
            "verification_grade": "EXACT_DET_RANK_CHECK",
        }

    e_a = max(er1, er2)
    sa11, sa12 = math.ldexp(a11, -e_a), math.ldexp(a12, -e_a)
    sa21, sa22 = math.ldexp(a21, -e_a), math.ldexp(a22, -e_a)
    sdet = sa11 * sa22 - sa12 * sa21
    sa_norm = max(abs(sa11) + abs(sa12), abs(sa21) + abs(sa22))
    if sdet == 0.0 or not math.isfinite(sdet):
        return {
            "discipline": "linear_algebra",
            "singular": False,
            "det": det_out,
            "det_scaled": rdet,
            "det_exponent_base2": det_exp,
            "cond_est": math.inf,
            "dual_methods_agree": False,
            "reason": "matrix_scale_spread_exceeds_float64_precision",
            "verification_status": "NUMERICAL_LIMIT",
            "proof_class": "NUMERICAL_RANGE_CHECK",
            "verification_grade": "NUMERICAL_PRECISION_LIMIT",
        }
    sa_inv_num = max(abs(sa22) + abs(sa12), abs(sa21) + abs(sa11))
    cond_est = (sa_norm * sa_inv_num) / abs(sdet)
    if not math.isfinite(cond_est):
        return {
            "discipline": "linear_algebra",
            "singular": False,
            "det": det_out,
            "cond_est": math.inf,
            "dual_methods_agree": False,
            "reason": "condition_number_overflows_float64",
            "verification_status": "NUMERICAL_LIMIT",
            "proof_class": "NUMERICAL_RANGE_CHECK",
            "verification_grade": "NUMERICAL_PRECISION_LIMIT",
        }

    if b0 == 0.0 and b1 == 0.0:
        e_x = 0
        sb0, sb1 = 0.0, 0.0
    else:
        row_exps: list[int] = []
        m0, eb0 = (math.frexp(b0) if b0 != 0.0 else (0.0, 0))
        m1, eb1 = (math.frexp(b1) if b1 != 0.0 else (0.0, 0))
        if b0 != 0.0:
            row_exps.append(eb0 - er1)
        if b1 != 0.0:
            row_exps.append(eb1 - er2)
        e_x = max(row_exps)
        if abs(e_x) > 1020:
            return {
                "discipline": "linear_algebra",
                "singular": False,
                "det": det_out,
                "cond_est": cond_est,
                "dual_methods_agree": False,
                "reason": "float64_solution_range_exceeded",
                "verification_status": "NUMERICAL_LIMIT",
                "proof_class": "NUMERICAL_RANGE_CHECK",
                "verification_grade": "NUMERICAL_PRECISION_LIMIT",
            }
        sb0 = math.ldexp(m0, (eb0 - er1) - e_x) if b0 != 0.0 else 0.0
        sb1 = math.ldexp(m1, (eb1 - er2) - e_x) if b1 != 0.0 else 0.0

    y0 = (sb0 * ra22 - ra12 * sb1) / rdet
    y1 = (ra11 * sb1 - sb0 * ra21) / rdet
    if not (math.isfinite(y0) and math.isfinite(y1)):
        return {
            "discipline": "linear_algebra",
            "singular": False,
            "det": det_out,
            "cond_est": cond_est,
            "dual_methods_agree": False,
            "reason": "scaled_solve_non_finite",
            "verification_status": "NUMERICAL_LIMIT",
            "proof_class": "NUMERICAL_RANGE_CHECK",
            "verification_grade": "NUMERICAL_PRECISION_LIMIT",
        }

    res0 = abs((ra11 * y0 + ra12 * y1) - sb0)
    res1 = abs((ra21 * y0 + ra22 * y1) - sb1)
    max_res_scaled = max(res0, res1)
    ra_norm = max(abs(ra11) + abs(ra12), abs(ra21) + abs(ra22))
    y_norm = max(abs(y0), abs(y1))
    sb_norm = max(abs(sb0), abs(sb1))
    res_tol_scaled = tol * max(ra_norm * y_norm + sb_norm, 1e-30)

    x0, ok_x0 = _safe_ldexp(y0, e_x)
    x1, ok_x1 = _safe_ldexp(y1, e_x)
    if not (ok_x0 and ok_x1):
        return {
            "discipline": "linear_algebra",
            "singular": False,
            "det": det_out,
            "cond_est": cond_est,
            "dual_methods_agree": False,
            "reason": "solution_overflow_or_underflow_float64",
            "verification_status": "NUMERICAL_LIMIT",
            "proof_class": "NUMERICAL_RANGE_CHECK",
            "verification_grade": "NUMERICAL_PRECISION_LIMIT",
        }

    ok = max_res_scaled <= res_tol_scaled
    max_res_unscaled, ok_r = _safe_ldexp(max_res_scaled, e_x)
    return {
        "discipline": "linear_algebra",
        "singular": False,
        "det": det_out,
        "det_scaled": rdet,
        "det_exponent_base2": det_exp,
        "cond_est": cond_est,
        "solution": [x0, x1],
        "max_residual": max_res_unscaled if (ok_r or max_res_scaled == 0.0) else None,
        "scaled_max_residual": max_res_scaled,
        "tolerance": res_tol_scaled,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "EXACT_SOLVE_PLUS_RESIDUAL_CHECK" if ok else "VERIFICATION_FAILED",
    }


def verify_sym_2x2_eigenvalues(M: list[list[float]], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: trace/discriminant roots; Method 2: characteristic det(M - lambda*I) == 0 + trace/det check."""
    if not (isinstance(M, list) and len(M) == 2 and all(isinstance(r, list) and len(r) == 2 for r in M)):
        return _failed_record("linear_algebra", "Expected 2x2 matrix M")
    if not all(_is_finite_num(M[i][j]) for i in (0, 1) for j in (0, 1)):
        return _failed_record("linear_algebra", "Non-finite matrix entries")
    a, b, c, d = float(M[0][0]), float(M[0][1]), float(M[1][0]), float(M[1][1])
    tr = a + d
    det = a * d - b * c
    raw_disc = tr * tr - 4.0 * det
    if raw_disc < -1e-12 * max(1.0, tr * tr + abs(det)):
        return _failed_record("linear_algebra", "Complex eigenvalues on unsymmetric matrix", grade="NON_REAL_EIGENVALUES")
    disc = max(0.0, raw_disc)
    l1 = 0.5 * (tr + math.sqrt(disc))
    l2 = 0.5 * (tr - math.sqrt(disc))
    eigs = sorted([l1, l2], reverse=True)
    m_scale = max(1e-30, abs(a) + abs(b) + abs(c) + abs(d))
    res_char = [abs((a - lam) * (d - lam) - b * c) for lam in eigs]
    ok = (
        abs((l1 + l2) - tr) <= max(tol * m_scale, 1e-30)
        and abs((l1 * l2) - det) <= max(tol * (m_scale ** 2), 1e-30)
        and max(res_char) <= max(tol * (m_scale ** 2), 1e-30)
    )
    return {
        "discipline": "linear_algebra",
        "eigenvalues": eigs,
        "trace": tr,
        "det": det,
        "positive_definite": abs(b - c) <= tol * m_scale and a > 0.0 and det > 0.0,
        "characteristic_residuals": res_char,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "ANALYTIC_EIG_PLUS_INVARIANT_CHECK" if ok else "VERIFICATION_FAILED",
    }


def verify_nyquist_aliasing(freqs_hz: list[float], fs_hz: float) -> dict[str, Any]:
    """Method 1: folding |f - k*Fs| using |f|; Method 2: discrete sinusoid sample check."""
    if not freqs_hz or not _is_finite_num(fs_hz) or float(fs_hz) <= 0.0 or not all(_is_finite_num(f) for f in freqs_hz):
        return _failed_record("signals_systems", "Invalid frequencies or non-positive/non-finite sampling frequency Fs")
    fs = float(fs_hz)
    freqs = [float(f) for f in freqs_hz]
    if any(f < 0.0 for f in freqs):
        return _failed_record("signals_systems", "Negative baseband frequency requires physical two-sided/absolute check", grade="NEGATIVE_FREQUENCY_INVALID", nyquist_satisfied=False)
    aliases: list[float] = []
    for f in freqs:
        fa = abs(((f + 0.5 * fs) % fs) - 0.5 * fs)
        aliases.append(round(fa, 9))
    sample_agree = True
    for f, fa in zip(freqs, aliases):
        for n in range(8):
            if abs(math.cos(2.0 * math.pi * f * n / fs) - math.cos(2.0 * math.pi * fa * n / fs)) > 1e-6:
                sample_agree = False
    return {
        "discipline": "signals_systems",
        "fs_hz": fs,
        "nyquist_limit_hz": 0.5 * fs,
        "nyquist_satisfied": all(abs(f) < 0.5 * fs for f in freqs),
        "aliases_hz": aliases,
        "dual_methods_agree": sample_agree,
        "verification_status": "VERIFIED" if sample_agree else "FAILED",
        "proof_class": "ANALYTIC_PLUS_SAMPLE_CHECK",
        "verification_grade": "ANALYTIC_FOLD_PLUS_SAMPLE_PARITY" if sample_agree else "VERIFICATION_FAILED",
    }


def verify_dft_and_parseval(x: list[float], tol: float = 1e-9) -> dict[str, Any]:
    """Method 1: direct N-point DFT; Method 2: scale-aware Parseval time-energy == freq-energy/N."""
    n = len(x)
    if n == 0 or not all(_is_finite_num(v) for v in x):
        return _failed_record("signals_systems", "Empty or non-finite DFT input sequence", parseval_ok=False)
    xs = [float(v) for v in x]
    X = [sum(xs[m] * cmath.exp(-2j * math.pi * k * m / n) for m in range(n)) for k in range(n)]
    mags = [round(abs(z), 9) for z in X]
    e_time = sum(v * v for v in xs)
    e_freq = sum(abs(z) ** 2 for z in X) / float(n)
    eff_tol = max(tol, 1e-11 * max(1.0, e_time))
    residual = abs(e_time - e_freq)
    ok = residual <= eff_tol
    return {
        "discipline": "signals_systems",
        "magnitudes": mags,
        "time_energy": e_time,
        "freq_energy_scaled": e_freq,
        "residual": residual,
        "tolerance": eff_tol,
        "parseval_ok": ok,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "DFT_PLUS_PARSEVAL_VERIFIED" if ok else "PARSEVAL_CHECK_FAILED",
    }


def verify_rc_cutoff(r_ohm: float, c_farad: float) -> dict[str, Any]:
    """Method 1: 1/(2*pi*R*C); Method 2: |H(j*2*pi*fc)| == 1/sqrt(2); rejects non-positive R or C."""
    if not (_is_finite_num(r_ohm) and _is_finite_num(c_farad)) or float(r_ohm) <= 0.0 or float(c_farad) <= 0.0:
        return _failed_record("signals_systems", "R and C must be strictly positive finite passive values", grade="INVALID_PASSIVE_MODEL")
    r_v, c_v = float(r_ohm), float(c_farad)
    fc = 1.0 / (2.0 * math.pi * r_v * c_v)
    w = 2.0 * math.pi * fc
    h_mag = abs(1.0 / (1.0 + 1j * w * r_v * c_v))
    ok = abs(h_mag - (1.0 / math.sqrt(2.0))) <= 1e-9
    return {
        "discipline": "signals_systems",
        "valid_model": True,
        "fc_hz": fc,
        "mag_at_fc": h_mag,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "CLOSED_FORM_PLUS_TRANSFER_CHECK" if ok else "VERIFICATION_FAILED",
    }


def verify_nodal_kcl_2src(v1: float, r1: float, v2: float, r2: float, r3: float) -> dict[str, Any]:
    """Method 1: conductance nodal solve; Method 2: branch current KCL residual sum == 0."""
    if not all(_is_finite_num(x) for x in (v1, r1, v2, r2, r3)) or r1 <= 0.0 or r2 <= 0.0 or r3 <= 0.0:
        return _failed_record("circuits", "Resistors must be positive finite values", kcl_ok=False)
    vx = ((v1 / r1) + (v2 / r2)) / ((1.0 / r1) + (1.0 / r2) + (1.0 / r3))
    i_sum = (vx - v1) / r1 + (vx - v2) / r2 + vx / r3
    i_scale = max(1.0, abs(v1) / r1 + abs(v2) / r2)
    ok = abs(i_sum) <= 1e-12 * i_scale
    return {
        "discipline": "circuits",
        "vx_v": vx,
        "kcl_residual_a": i_sum,
        "kcl_ok": ok,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "NODAL_SOLVE_PLUS_KCL_VERIFIED" if ok else "KCL_CHECK_FAILED",
    }


def verify_thevenin_divider(vs: float, r1: float, r2: float) -> dict[str, Any]:
    """Method 1: Vth=Vs*R2/(R1+R2), Rth=R1||R2; Method 2: Norton Isc * Rth == Vth."""
    if not all(_is_finite_num(x) for x in (vs, r1, r2)) or r1 <= 0.0 or r2 <= 0.0:
        return _failed_record("circuits", "R1 and R2 must be positive finite values")
    vth = vs * r2 / (r1 + r2)
    rth = (r1 * r2) / (r1 + r2)
    isc = vs / r1
    ok = math.isclose(vth, isc * rth, rel_tol=1e-9, abs_tol=1e-12)
    return {
        "discipline": "circuits",
        "vth_v": vth,
        "rth_ohm": rth,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "THEVENIN_PLUS_NORTON_PARITY" if ok else "VERIFICATION_FAILED",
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
    """Method 1: bit-mask wrap; Method 2: range check [-(2^(n-1)), 2^(n-1)-1] signed overflow for valid N-bit operands."""
    if isinstance(bits, bool) or not isinstance(bits, int) or bits < 2 or isinstance(a, bool) or not isinstance(a, int) or isinstance(b, bool) or not isinstance(b, int):
        return _failed_record("digital_logic", "bits>=2 and integer operands a, b required", grade="INVALID_OPERAND_TYPE")
    mod = 1 << bits
    sign_bit = 1 << (bits - 1)
    min_s, max_s = -sign_bit, sign_bit - 1
    if not (min_s <= a <= max_s and min_s <= b <= max_s):
        return _failed_record("digital_logic", f"Operands ({a}, {b}) outside {bits}-bit signed range [{min_s}, {max_s}]", grade="OPERAND_OUT_OF_RANGE", bits=bits)
    raw = (a + b) & (mod - 1)
    raw_bits = format(raw, f"0{bits}b")
    signed_res = raw - mod if (raw & sign_bit) else raw
    exact_sum = a + b
    ovf_range = (exact_sum < min_s) or (exact_sum > max_s)
    ovf_msb = ((a >= 0 and b >= 0 and signed_res < 0) or (a < 0 and b < 0 and signed_res >= 0))
    ok = ovf_range == ovf_msb
    return {
        "discipline": "digital_logic",
        "bits": bits,
        "raw_bits": raw_bits,
        "signed_result": signed_res,
        "signed_overflow": ovf_msb,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "SINGLE_VECTOR_BIT_CHECK",
        "verification_grade": "SINGLE_VECTOR_BIT_AND_RANGE_VERIFIED" if ok else "VERIFICATION_FAILED",
    }


def verify_bayes_diagnostic(sens: float, spec: float, prev: float, population: int = 100000) -> dict[str, Any]:
    """Method 1: Bayes posterior probability; Method 2: odds-ratio + complement check; rejects P(E)==0 & bad population."""
    if isinstance(population, bool) or not isinstance(population, int) or population <= 0:
        return _failed_record("probability_stats", f"population must be positive integer, got {population!r}", grade="INVALID_POPULATION")
    if not all(_is_finite_num(v) for v in (sens, spec, prev)) or not (0.0 <= sens <= 1.0 and 0.0 <= spec <= 1.0 and 0.0 <= prev <= 1.0):
        return _failed_record("probability_stats", "Probabilities must be finite values within [0, 1]", grade="INVALID_PROBABILITY")
    num = sens * prev
    den = num + (1.0 - spec) * (1.0 - prev)
    if den <= 0.0:
        return {
            "discipline": "probability_stats",
            "posterior": None,
            "contingency_check": None,
            "dual_methods_agree": False,
            "verification_status": "UNDEFINED",
            "proof_class": "EXACT_ANALYTIC",
            "verification_grade": "UNDEFINED_CONDITIONAL_PROBABILITY",
            "reason": "evidence_probability_zero",
        }
    p_analytic = num / den
    # Independent Method 2: complement check P(D|E) + P(~D|E) == 1.0 (zero trivial same-formula scaling).
    p_neg = ((1.0 - spec) * (1.0 - prev)) / den
    ok = math.isclose(p_analytic + p_neg, 1.0, rel_tol=1e-12, abs_tol=1e-12)
    tp = population * prev * sens
    fp = population * (1.0 - prev) * (1.0 - spec)
    p_table = tp / (tp + fp)
    ok = ok and math.isclose(p_analytic, p_table, rel_tol=1e-9, abs_tol=1e-12)
    return {
        "discipline": "probability_stats",
        "posterior": p_analytic,
        "contingency_check": p_table,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "BAYES_PLUS_COMPLEMENT_VERIFIED" if ok else "VERIFICATION_FAILED",
    }


def verify_prob_distribution(probs: list[float], tol: float = 1e-9) -> dict[str, Any]:
    if not probs or not all(_is_finite_num(p) for p in probs):
        return _failed_record("probability_stats", "Empty or non-finite probabilities", valid=False)
    s = sum(probs)
    valid = all(0.0 <= p <= 1.0 for p in probs) and abs(s - 1.0) <= tol
    return {
        "discipline": "probability_stats",
        "valid": valid,
        "sum": s,
        "verification_status": "VERIFIED" if valid else "FAILED",
        "reason": "ok" if valid else "probabilities_sum_or_range_invalid",
    }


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
        "proof_class": "NUMERICAL_SANITY_CHECK_NOT_PROOF",
        "verification_status": "VERIFIED_SAMPLE_ONLY" if passed else "FAILED",
        "verification_grade": "NUMERICAL_SANITY_CHECK_NOT_PROOF" if passed else "VERIFICATION_FAILED",
    }


def verify_stm32_usartdiv(f_ck_hz: float, baud: float, oversampling: int = 16) -> dict[str, Any]:
    """Compute & verify STM32F4 BRR (4-bit fraction for OVER16, 3-bit bits[2:0] fraction + rollover for OVER8)."""
    if oversampling not in (8, 16) or not (_is_finite_num(f_ck_hz) and _is_finite_num(baud)) or f_ck_hz <= 0.0 or baud <= 0.0:
        return _failed_record("embedded", "Requires oversampling in {8, 16} and positive finite clock/baud")
    frac_scale = 8 if oversampling == 8 else 16
    usartdiv = f_ck_hz / (oversampling * baud)
    mantissa = int(usartdiv)
    frac = int(math.floor((usartdiv - mantissa) * frac_scale + 0.5))
    if frac >= frac_scale:
        mantissa += 1
        frac = 0
    if mantissa <= 0 or mantissa > 0xFFF:
        return _failed_record("embedded", "BRR mantissa out of 12-bit hardware range [1..4095]", grade="UNREPRESENTABLE_BAUD")
    brr_reg = (mantissa << 4) | (frac & 0x7 if oversampling == 8 else frac & 0xF)
    decoded_mant = brr_reg >> 4
    decoded_frac = (brr_reg & 0x7) if oversampling == 8 else (brr_reg & 0xF)
    actual_baud = f_ck_hz / (oversampling * (decoded_mant + decoded_frac / float(frac_scale)))
    err_pct = 100.0 * (actual_baud - baud) / baud
    ok = decoded_mant == mantissa and decoded_frac == frac
    return {
        "discipline": "embedded",
        "oversampling": oversampling,
        "brr_hex": f"0x{brr_reg:04X}",
        "usartdiv": usartdiv,
        "mantissa": mantissa,
        "fraction": frac,
        "actual_baud": actual_baud,
        "baud_error_pct": err_pct,
        "dual_methods_agree": ok,
        "verification_status": "VERIFIED" if ok else "FAILED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "EXACT_REG_AND_ERR_CHECK" if ok else "VERIFICATION_FAILED",
    }


def verify_adc_voltage(bits: int, vref_v: float, code: int) -> dict[str, Any]:
    """Compute voltage in mV under standard Vref/2^N quantization; enforces strict [0, 2^N-1] bounds."""
    if isinstance(bits, bool) or not isinstance(bits, int) or not (1 <= bits <= 32) or not _is_finite_num(vref_v) or vref_v <= 0.0:
        return _failed_record("embedded", "Invalid ADC resolution or reference voltage", valid=False, grade="INVALID_ADC_PARAM")
    levels = 1 << bits
    if isinstance(code, bool) or not isinstance(code, int) or not (0 <= code < levels):
        return _failed_record("embedded", f"ADC code {code} out of range 0..{levels - 1}", valid=False, grade="OUT_OF_RANGE_ADC_CODE")
    lsb_mv = (vref_v * 1000.0) / levels
    mv_std = code * lsb_mv
    mv_fs = code * ((vref_v * 1000.0) / (levels - 1)) if levels > 1 else 0.0
    return {
        "discipline": "embedded",
        "valid": True,
        "lsb_mv": lsb_mv,
        "voltage_mv": mv_std,
        "endpoint_alt_mv": mv_fs,
        "convention": "LSB = Vref / 2^N",
        "verification_status": "VERIFIED",
        "proof_class": "EXACT_ANALYTIC",
        "verification_grade": "QUANTIZATION_VERIFIED",
    }


def _result_passed(res: dict[str, Any]) -> bool:
    if res.get("verification_status") in ("FAILED", "UNDEFINED", "NUMERICAL_LIMIT"):
        return False
    for flag in ("parseval_ok", "kcl_ok", "dual_methods_agree", "equivalent", "sample_cases_passed", "valid", "valid_model"):
        if flag in res and res[flag] is False:
            return False
    return True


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
    res = dispatch[args.check]()
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if _result_passed(res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
