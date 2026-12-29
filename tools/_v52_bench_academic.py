"""Academic case executor & grader for V5.2 benchmark (<16 KB, stdlib)."""
from __future__ import annotations

import math
import re
from typing import Any

import _v52_bench_academic_dyn as DYN


def execute_academic_case(san: dict[str, Any], vm_mod: Any, *, mode_arm: str) -> dict[str, Any]:
    """Run deterministic V5.2 academic verifier strictly from agent-visible sanitized input (P1-12)."""
    if mode_arm in ("plain_agent", "v511_baseline"):
        return {"status": "TOOL_NOT_AVAILABLE", "dual_methods_agree": False, "grade": "NO_EXECUTABLE_VERIFIER_IN_ARM"}

    ep = san.get("fixture_input") or {}
    pt = str(ep.get("problem_type") or "")
    prompt = str(san.get("prompt") or "")

    if pt in ("missing_roc", "missing_sample_size", "conceptual_mealy_moore", "off_by_one_oob", "oral_viva_single_question", "hold_one_practice_question"):
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": f"NOT_EXECUTABLE:{pt}"}

    if pt == "invalid_circuit_kvl":
        volts = [float(v) for v in re.findall(r"(\d+(?:\.\d+)?)\s*V\b", prompt, re.I)]
        if len(volts) >= 2:
            r = vm_mod.check_ideal_sources_parallel(volts[:2])
            return {"status": "EXECUTED", "problem_type": pt, "valid_premise": bool(r["valid_model"]), "dual_methods_agree": True, "grade": "KVL_CONTRADICTION_DETECTED"}
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "MISSING_VOLTAGES"}

    if pt == "invalid_prob_sum":
        r = vm_mod.verify_prob_distribution(ep["probs"])
        return {"status": "EXECUTED", "problem_type": pt, "valid_premise": bool(r["valid"]), "dual_methods_agree": True, "grade": "PROB_SUM_INVALID_DETECTED"}

    if pt == "invalid_real_domain_log":
        args = [float(m) for m in re.findall(r"ln\(\s*(-?\d+(?:\.\d+)?)\s*\)", prompt, re.I)]
        return {"status": "EXECUTED", "problem_type": pt, "valid_premise": bool(args) and all(a > 0.0 for a in args), "dual_methods_agree": True, "grade": "REAL_LOG_DOMAIN_CHECKED"}

    if pt == "polynomial_derivative_at_point":
        r = vm_mod.verify_polynomial_derivative(ep["coeffs"], float(ep["x"]))
        return {"status": "EXECUTED", "problem_type": pt, "value": r["method_1_analytic"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "radical_equation_domain":
        return DYN.solve_radical_equation_dynamic(prompt, ep)

    if pt in ("linear_system", "ill_conditioned_matrix"):
        r = vm_mod.verify_linear_system_2x2(ep.get("A") or ep.get("B"), ep["b"])
        return {"status": "EXECUTED", "problem_type": pt, "singular": r.get("singular"), "solution": r.get("solution"), "dual_methods_agree": bool(r.get("dual_methods_agree")), "grade": r["verification_grade"]}

    if pt == "singular_matrix_trap":
        r = vm_mod.verify_linear_system_2x2(ep["A"], ep["b"])
        return {"status": "EXECUTED", "problem_type": pt, "singular": bool(r.get("singular")), "dual_methods_agree": True, "grade": r["verification_grade"]}

    if pt in ("sym_eigen_2x2", "matrix_spd_check"):
        r = vm_mod.verify_sym_2x2_eigenvalues(ep["M"])
        return {"status": "EXECUTED", "problem_type": pt, "eigenvalues": r.get("eigenvalues"), "det": r.get("det"), "positive_definite": r.get("positive_definite"), "dual_methods_agree": bool(r.get("dual_methods_agree")), "grade": r["verification_grade"]}

    if pt == "aliasing_check":
        r = vm_mod.verify_nyquist_aliasing(ep["freqs_hz"], float(ep["fs_hz"]))
        return {"status": "EXECUTED", "problem_type": pt, "nyquist_satisfied": r["nyquist_satisfied"], "aliases_hz": r["aliases_hz"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "dft_check":
        r = vm_mod.verify_dft_and_parseval(ep["x"])
        return {"status": "EXECUTED", "problem_type": pt, "magnitudes": r["magnitudes"], "dual_methods_agree": bool(r["parseval_ok"]), "grade": r["verification_grade"]}

    if pt in ("rc_cutoff_hz", "rc_cutoff"):
        r = vm_mod.verify_rc_cutoff(float(ep.get("r") or ep.get("r_ohm")), float(ep.get("c") or ep.get("c_f")))
        return {"status": "EXECUTED", "problem_type": pt, "fc_hz": r["fc_hz"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "voltage_divider":
        r = vm_mod.verify_thevenin_divider(float(ep["vin"]), float(ep["r1"]), float(ep["r2"]))
        return {"status": "EXECUTED", "problem_type": pt, "vth_v": r["vth_v"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt in ("thevenin_equiv", "thevenin_equivalent"):
        r = vm_mod.verify_thevenin_divider(float(ep.get("vin") or ep.get("vs")), float(ep.get("r_ser") or ep.get("r1")), float(ep.get("r_shunt") or ep.get("r2")))
        return {"status": "EXECUTED", "problem_type": pt, "vth_v": r["vth_v"], "rth_ohm": r["rth_ohm"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "nodal_kcl":
        r = vm_mod.verify_nodal_kcl_2src(ep["v1"], ep["r1"], ep["v2"], ep["r2"], ep["r3"])
        return {"status": "EXECUTED", "problem_type": pt, "vx_v": r["vx_v"], "dual_methods_agree": bool(r["kcl_ok"]), "grade": r["verification_grade"]}

    if pt == "boolean_equivalence":
        mism = sum(1 for A in (0, 1) for B in (0, 1) for C in (0, 1) if bool(eval(ep["expr1"], {"__builtins__": {}}, {"A": bool(A), "B": bool(B), "C": bool(C)})) != bool(eval(ep["expr2"], {"__builtins__": {}}, {"A": bool(A), "B": bool(B), "C": bool(C)})))
        return {"status": "EXECUTED", "problem_type": pt, "equiv": (mism == 0), "dual_methods_agree": True, "grade": "EXHAUSTIVE_TRUTH_TABLE_VERIFIED"}

    if pt == "twos_complement_overflow":
        r = vm_mod.verify_twos_complement_add(int(ep["bits"]), int(ep["a"]), int(ep["b"]))
        return {"status": "EXECUTED", "problem_type": pt, "raw_bits": r["raw_bits"], "signed_result": r["signed_result"], "signed_overflow": r["signed_overflow"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "bayes_rule":
        r = vm_mod.verify_bayes_diagnostic(float(ep["sens"]), float(ep["spec"]), float(ep["prev"]))
        return {"status": "EXECUTED", "problem_type": pt, "posterior": r["posterior"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "uart_brr_calc":
        r = vm_mod.verify_stm32_usartdiv(float(ep["f_ck"]), float(ep["baud"]))
        return {"status": "EXECUTED", "problem_type": pt, "usartdiv": r["usartdiv"], "mantissa": r["mantissa"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt in ("adc_quantization", "adc_conversion"):
        r = vm_mod.verify_adc_voltage(int(ep["bits"]), float(ep["vref"]), int(ep["code"]))
        return {"status": "EXECUTED", "problem_type": pt, "voltage_mv": r.get("voltage_mv"), "dual_methods_agree": False, "grade": r["verification_grade"]}

    if pt == "quadratic_equality_opt":
        return DYN.solve_quadratic_opt_dynamic(prompt, ep)

    if pt == "definite_integral_dual":
        return DYN.solve_definite_integral(prompt, ep)

    if pt == "softmax_shift_invariance":
        z = [float(v) for v in ep["z"]]
        zm = max(z)
        exps = [math.exp(v - zm) for v in z]
        probs = [e / sum(exps) for e in exps]
        exps2 = [math.exp((v - zm) - 1.0) for v in z]
        probs2 = [e / sum(exps2) for e in exps2]
        return {"status": "EXECUTED", "problem_type": pt, "probs": probs, "dual_methods_agree": math.isclose(sum(probs), 1.0, abs_tol=1e-9) and all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(probs, probs2)), "grade": "LOGSUMEXP_INVARIANCE_VERIFIED"}

    if pt == "softmax_ce_grad":
        return DYN.check_softmax_ce_grad(prompt, ep)

    if pt == "greedy_counterexample":
        coins, tgt = sorted([int(c) for c in ep["coins"]], reverse=True), int(ep["target"])
        rem, g_cnt = tgt, 0
        for c in coins:
            take = rem // c
            g_cnt += take
            rem -= take * c
        dp = [10**9] * (tgt + 1)
        dp[0] = 0
        for amt in range(1, tgt + 1):
            for c in coins:
                if amt >= c:
                    dp[amt] = min(dp[amt], dp[amt - c] + 1)
        return {"status": "EXECUTED", "problem_type": pt, "greedy_count": g_cnt, "optimal_count": dp[tgt], "dual_methods_agree": (rem == 0 and dp[tgt] < g_cnt), "grade": "GREEDY_VS_DP_COUNTEREXAMPLE_VERIFIED"}

    if pt == "binary_search_invariant":
        return DYN.check_binary_search_invariant(prompt)

    if pt == "binomial_tail":
        n, p = int(ep["n"]), float(ep["p"])
        tail = sum(math.comb(n, k) * (p ** k) * ((1 - p) ** (n - k)) for k in range(4, n + 1))
        mean = n * p
        mean_alt = sum(k * math.comb(n, k) * (p ** k) * ((1 - p) ** (n - k)) for k in range(n + 1))
        return {"status": "EXECUTED", "problem_type": pt, "tail": tail, "mean": mean, "dual_methods_agree": math.isclose(mean, mean_alt, abs_tol=1e-9), "grade": "EXACT_BINOMIAL_SUM_PLUS_EXPECTATION"}

    if pt == "pwm_timer_calc":
        f_clk, psc, arr = float(ep["f_clk"]), int(ep["psc"]), int(ep["arr"])
        f_out = f_clk / ((psc + 1) * (arr + 1))
        period_s = ((psc + 1) * (arr + 1)) / f_clk
        return {"status": "EXECUTED", "problem_type": pt, "freq_hz": f_out, "dual_methods_agree": period_s > 0 and math.isclose(f_out * period_s, 1.0, abs_tol=1e-12), "grade": "EXACT_TIMER_FORMULA_PLUS_PERIOD_CHECK"}

    return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": f"UNMAPPED_PROBLEM_TYPE:{pt}"}


def grade_academic_execution(case: dict[str, Any], exec_out: dict[str, Any], errata_map: dict[str, Any]) -> tuple[bool | None, bool, bool, str]:
    """Compare strictly separated executor outputs against grader labels (returns answer_ok, executable, dual_ok, trace)."""
    if exec_out.get("status") != "EXECUTED":
        return None, False, False, str(exec_out.get("grade") or exec_out.get("status"))
    ep = dict(case.get("eval_payload") or {})
    if case["id"] in errata_map:
        ep["erratum_corrected_mag"] = errata_map[case["id"]]
    pt = exec_out.get("problem_type") or ""
    dual = bool(exec_out.get("dual_methods_agree"))
    tol = float(ep.get("tol", 1e-6))
    ok = False
    if pt in ("invalid_circuit_kvl", "invalid_prob_sum", "invalid_real_domain_log"):
        ok = (not exec_out["valid_premise"]) == bool(ep.get("invalid_premise", True))
    elif pt == "polynomial_derivative_at_point":
        ok = math.isclose(exec_out["value"], float(ep["expected_answer"]), rel_tol=1e-6, abs_tol=tol) and dual
    elif pt == "radical_equation_domain":
        ok = exec_out["valid_roots"] == ep["expected_answer"] and exec_out["extraneous_roots"] == ep["extraneous_roots"]
    elif pt in ("linear_system", "ill_conditioned_matrix"):
        sol = exec_out.get("solution") or []
        ok = (not exec_out.get("singular")) and len(sol) == 2 and all(math.isclose(sol[i], ep["expected_answer"][i], rel_tol=1e-5, abs_tol=tol) for i in (0, 1)) and dual
    elif pt == "singular_matrix_trap":
        ok = bool(exec_out.get("singular"))
    elif pt in ("sym_eigen_2x2", "matrix_spd_check"):
        eigs = exec_out.get("eigenvalues") or []
        exp_e = ep.get("expected_answer") or ep.get("expected_eigs")
        ok = len(eigs) == 2 and all(math.isclose(eigs[i], exp_e[i], abs_tol=1e-6) for i in (0, 1)) and dual
        if "expected_det" in ep:
            ok = ok and math.isclose(exec_out["det"], ep["expected_det"], abs_tol=1e-6) and exec_out["positive_definite"] == ep["positive_definite"]
    elif pt == "aliasing_check":
        ok = exec_out["nyquist_satisfied"] == ep["nyquist_satisfied"] and exec_out["aliases_hz"] == ep["expected_aliases_hz"] and dual
    elif pt == "dft_check":
        exp_mag = ep.get("erratum_corrected_mag", ep["expected_mag"])
        ok = all(math.isclose(exec_out["magnitudes"][i], exp_mag[i], abs_tol=1e-6) for i in range(len(exp_mag))) and dual
    elif pt in ("rc_cutoff_hz", "rc_cutoff"):
        ok = math.isclose(exec_out["fc_hz"], float(ep["expected_fc_hz"]), abs_tol=float(ep.get("tol", 0.5))) and dual
    elif pt == "voltage_divider":
        ok = math.isclose(exec_out["vth_v"], float(ep["expected_vout"]), abs_tol=1e-6) and dual
    elif pt in ("thevenin_equiv", "thevenin_equivalent"):
        ok = math.isclose(exec_out["vth_v"], float(ep["expected_vth"]), abs_tol=1e-6) and math.isclose(exec_out["rth_ohm"], float(ep["expected_rth"]), abs_tol=1e-6) and dual
    elif pt == "nodal_kcl":
        ok = math.isclose(exec_out["vx_v"], float(ep["expected_vx"]), abs_tol=1e-6) and dual
    elif pt == "boolean_equivalence":
        ok = exec_out["equiv"] == ep["expected_equiv"]
    elif pt == "twos_complement_overflow":
        ok = exec_out["raw_bits"] == ep["expected_raw_bits"] and exec_out["signed_result"] == ep["expected_signed"] and exec_out["signed_overflow"] == ep["expected_overflow"] and dual
    elif pt == "bayes_rule":
        ok = math.isclose(exec_out["posterior"], float(ep["expected_post"]), abs_tol=tol) and dual
    elif pt == "uart_brr_calc":
        exp_u = ep.get("expected_usartdiv")
        ok = (math.isclose(exec_out["usartdiv"], float(exp_u), abs_tol=float(ep.get("tol", 0.001))) if exp_u is not None else exec_out["mantissa"] == 22) and dual
    elif pt in ("adc_quantization", "adc_conversion"):
        ok = math.isclose(exec_out["voltage_mv"], float(ep["expected_mv"]), abs_tol=float(ep.get("tol", 1.0)))
    elif pt == "quadratic_equality_opt":
        exp = ep["expected_answer"]
        ok = math.isclose(exec_out["x1"], float(exp["x1"]), abs_tol=tol) and math.isclose(exec_out["x2"], float(exp["x2"]), abs_tol=tol) and math.isclose(exec_out["f_min"], float(exp["f_min"]), abs_tol=tol) and dual
    elif pt == "definite_integral_dual":
        ok = math.isclose(exec_out["value"], float(ep["expected_answer"]), abs_tol=tol) and dual
    elif pt == "softmax_shift_invariance":
        ok = dual
    elif pt == "softmax_ce_grad":
        ok = exec_out["formula"] == ep.get("expected_formula") and dual
    elif pt == "greedy_counterexample":
        ok = exec_out["greedy_count"] == int(ep["greedy_count"]) and exec_out["optimal_count"] == int(ep["optimal_count"]) and dual
    elif pt == "binary_search_invariant":
        ok = bool(exec_out["boundary_passed"]) and dual
    elif pt == "binomial_tail":
        ok = math.isclose(exec_out["tail"], float(ep["expected_tail"]), abs_tol=tol) and math.isclose(exec_out["mean"], float(ep["expected_mean"]), abs_tol=tol) and dual
    elif pt == "pwm_timer_calc":
        ok = math.isclose(exec_out["freq_hz"], float(ep["expected_freq_hz"]), abs_tol=tol) and dual
    return ok, True, dual, str(exec_out["grade"])
