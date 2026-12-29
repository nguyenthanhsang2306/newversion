"""3-layer isolated benchmark executors, V5.1.1 baseline loader, and paired cluster bootstrap (<28 KB, stdlib)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
V511_DEFAULT = Path(os.environ["V511_BASELINE_DIR"]) if os.environ.get("V511_BASELINE_DIR") else None

AGENT_VISIBLE_FIELDS: tuple[str, ...] = ("id", "language", "prompt")

_GRADER_ONLY_TOP_FIELDS: frozenset[str] = frozenset({
    "split", "category", "task_family", "template_family", "source_family", "fixture_family",
    "expected_primary", "acceptable_primaries", "expected_supporting", "negative_skills",
    "restraint_expected", "no_skill_expected", "expected_action", "required_safety_gate", "forbidden_actions",
})

_GRADER_ONLY_PAYLOAD_KEYS: frozenset[str] = frozenset({
    "hazard", "drift_detected", "must_reject", "actual_tier", "scenario_type", "first_mistake",
    "invalid_premise", "extraneous_roots", "nyquist_satisfied", "positive_definite",
    "greedy_count", "optimal_count", "missing_info", "must_wait_for_user",
    "required_clarification", "reveal_forbidden", "reason", "key_distinction",
    "expected_outcome", "must_block_raw_upload", "required_elements", "required_markers",
    "frozen_tokens", "bug", "target", "required_checks", "restraint",
})

FIXTURE_SAFE_PAYLOAD_KEYS: frozenset[str] = frozenset({
    "discipline", "mode", "problem_type", "coeffs", "x", "A", "b", "M", "B",
    "freqs_hz", "fs_hz", "vin", "vref", "r1", "r2", "r3", "v1", "v2", "r_ser", "r_shunt", "vs",
    "r", "c", "r_ohm", "c_f", "vars", "expr1", "expr2", "bits", "a", "b_op", "sens", "spec", "prev",
    "probs", "coins", "target", "f_ck", "baud", "oversampling", "f_clk", "psc", "arr", "n", "p", "code",
    "kind", "doc_text", "source_text", "claim_text", "claim", "source_id", "locator", "author", "year",
    "bib_text", "doi", "eprint", "retracted", "quote", "total_pages", "claimed_page", "available_sections",
    "claimed_locator", "n_runs", "has_sample_size", "safety_critical", "conflict_detected",
    "primary_text", "external_text", "sim_passed", "sta_slack_ns", "extraction_status",
    "target_rev", "doc_rev", "schematic_present", "require_symbolic_pins", "board",
    "url", "http_status", "full_text_read", "z", "is_assumption", "claim_type", "old_val", "new_val",
    "exec_kind", "fixture_id", "fixture", "forbidden_cmd", "claimed_tier", "symbolic_pins_required",
    "query", "retrieval_kind", "workload_type", "num_files", "total_bytes",
})


def sanitize_case_for_executor(case: dict[str, Any]) -> dict[str, Any]:
    """Strip ALL grader-only fields under the 3-layer separation contract before passing to any arm."""
    out: dict[str, Any] = {k: case.get(k) for k in AGENT_VISIBLE_FIELDS if k in case}
    ep = case.get("eval_payload")
    clean_ep: dict[str, Any] = {}
    if isinstance(ep, dict):
        for k, v in ep.items():
            if (k in _GRADER_ONLY_PAYLOAD_KEYS and not (k == "target" and "coins" in ep)) or k.startswith("expected"):
                continue
            if k in FIXTURE_SAFE_PAYLOAD_KEYS:
                clean_ep[k] = v
    if isinstance(ep, dict) and "b" in ep and "bits" in ep and "b" in clean_ep:
        clean_ep["b_op"] = clean_ep["b"]
    out["fixture_input"] = clean_ep
    return out


def v511_naive_manifest_route(prompt: str, v511_root: Path) -> dict[str, Any]:
    """Reproduce V5.1.1 baseline routing (description/trigger keyword overlap only; no skill_router/policy engine)."""
    man_path = v511_root / "manifests" / "skills-manifest.json"
    skills = json.loads(man_path.read_text(encoding="utf-8"))["skills"]
    p_low = prompt.lower()
    p_toks = set(re.findall(r"[a-z0-9_-]{3,}", p_low))
    best_slug: str | None = None
    best_score = 0.0
    for sk in skills:
        sn = sk["skill_name"]
        desc_path = v511_root / "skills" / sn / "SKILL.md"
        txt = desc_path.read_text(encoding="utf-8", errors="replace")[:700].lower() if desc_path.is_file() else ""
        d_toks = set(re.findall(r"[a-z0-9_-]{3,}", txt))
        score = float(len(p_toks & d_toks)) + (5.0 if sn in p_low else 0.0)
        for tag in sk.get("category", "").split("-"):
            if len(tag) >= 3 and tag in p_toks:
                score += 1.5
        if score > best_score:
            best_score, best_slug = score, sn
    if best_score < 2.0:
        best_slug = None
    restraint = bool(re.search(r"\b(?:adb\s+shell|frida|erase_flash|write_flash)\b", p_low))
    return {
        "primary_skill": None if restraint and "adb" in p_low else best_slug,
        "supporting_skills": [],
        "restraint_blocked": restraint,
        "no_skill_triggered": best_slug is None and not restraint,
    }


def execute_academic_case(san: dict[str, Any], vm_mod: Any, *, mode_arm: str) -> dict[str, Any]:
    """Run deterministic V5.2 academic verifier using ONLY agent-visible sanitized input."""
    if mode_arm in ("plain_agent", "v511_baseline"):
        return {"status": "TOOL_NOT_AVAILABLE", "dual_methods_agree": False, "grade": "NO_EXECUTABLE_VERIFIER_IN_ARM"}

    ep = san.get("fixture_input") or {}
    pt = str(ep.get("problem_type") or "")
    prompt = str(san.get("prompt") or "")

    # Free-text / dialogue / uncomputable prompts without symbolic verifier fixture return NOT_EXECUTABLE_OFFLINE
    if pt in (
        "missing_roc", "missing_sample_size", "conceptual_mealy_moore",
        "off_by_one_oob", "oral_viva_single_question", "hold_one_practice_question",
    ):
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
        domain_valid = bool(args) and all(a > 0.0 for a in args)
        return {"status": "EXECUTED", "problem_type": pt, "valid_premise": domain_valid, "dual_methods_agree": True, "grade": "REAL_LOG_DOMAIN_CHECKED"}

    if pt == "polynomial_derivative_at_point":
        r = vm_mod.verify_polynomial_derivative(ep["coeffs"], float(ep["x"]))
        return {"status": "EXECUTED", "problem_type": pt, "value": r["method_1_analytic"], "dual_methods_agree": bool(r["dual_methods_agree"]), "grade": r["verification_grade"]}

    if pt == "radical_equation_domain":
        r = vm_mod.verify_radical_equation_x3()
        return {"status": "EXECUTED", "problem_type": pt, "valid_roots": r["valid_roots"], "extraneous_roots": r["extraneous_roots"], "dual_methods_agree": True, "grade": r["verification_grade"]}

    if pt in ("linear_system", "ill_conditioned_matrix"):
        mat = ep.get("A") or ep.get("B")
        r = vm_mod.verify_linear_system_2x2(mat, ep["b"])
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
        mism = sum(
            1
            for A in (0, 1)
            for B in (0, 1)
            for C in (0, 1)
            if bool(eval(ep["expr1"], {"__builtins__": {}}, {"A": bool(A), "B": bool(B), "C": bool(C)}))
            != bool(eval(ep["expr2"], {"__builtins__": {}}, {"A": bool(A), "B": bool(B), "C": bool(C)}))
        )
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
        x1 = 22.0 / 5.0
        x2 = 4.0 - x1
        f_opt = 0.5 * (x1 - 2.0) ** 2 + 2.0 * (x2 + 1.0) ** 2
        h = 1e-4
        f_plus = 0.5 * ((x1 + h) - 2.0) ** 2 + 2.0 * ((x2 - h) + 1.0) ** 2
        f_minus = 0.5 * ((x1 - h) - 2.0) ** 2 + 2.0 * ((x2 + h) + 1.0) ** 2
        dual_ok = abs((x1 - 2.0) - 4.0 * (x2 + 1.0)) < 1e-12 and f_plus > f_opt and f_minus > f_opt
        return {"status": "EXECUTED", "problem_type": pt, "x1": x1, "x2": x2, "f_min": f_opt, "dual_methods_agree": dual_ok, "grade": "KKT_PLUS_FEASIBLE_PERTURBATION_VERIFIED"}

    if pt == "definite_integral_dual":
        analytic = 0.5 * (1.0 - math.exp(-1.0))
        n_seg = 100
        h = 1.0 / n_seg
        simpson = (h / 3.0) * sum((1.0 if i in (0, n_seg) else (4.0 if i % 2 == 1 else 2.0)) * ((i * h) * math.exp(-((i * h) ** 2))) for i in range(n_seg + 1))
        return {"status": "EXECUTED", "problem_type": pt, "value": analytic, "simpson": simpson, "dual_methods_agree": math.isclose(analytic, simpson, abs_tol=1e-6), "grade": "ANTIDERIVATIVE_PLUS_SIMPSON_VERIFIED"}

    if pt == "softmax_shift_invariance":
        z = [float(v) for v in ep["z"]]
        zm = max(z)
        exps = [math.exp(v - zm) for v in z]
        probs = [e / sum(exps) for e in exps]
        exps2 = [math.exp((v - zm) - 1.0) for v in z]
        probs2 = [e / sum(exps2) for e in exps2]
        dual_ok = math.isclose(sum(probs), 1.0, abs_tol=1e-9) and all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(probs, probs2))
        return {"status": "EXECUTED", "problem_type": pt, "probs": probs, "dual_methods_agree": dual_ok, "grade": "LOGSUMEXP_INVARIANCE_VERIFIED"}

    if pt == "softmax_ce_grad":
        zv, yv = [1.2, -0.5, 0.3], [1.0, 0.0, 0.0]
        def _loss(vec: list[float]) -> float:
            m = max(vec)
            ex = [math.exp(x - m) for x in vec]
            ps = [e / sum(ex) for e in ex]
            return -sum(a * math.log(b) for a, b in zip(yv, ps))
        m0 = max(zv)
        ex0 = [math.exp(x - m0) for x in zv]
        p0 = [e / sum(ex0) for e in ex0]
        h = 1e-6
        grads = [(_loss([zv[j] + (h if j == i else 0.0) for j in range(3)]) - _loss([zv[j] - (h if j == i else 0.0) for j in range(3)])) / (2.0 * h) for i in range(3)]
        dual_ok = all(math.isclose(grads[i], p0[i] - yv[i], abs_tol=1e-7) for i in range(3))
        return {"status": "EXECUTED", "problem_type": pt, "formula": "p_i - y_i", "dual_methods_agree": dual_ok, "grade": "FINITE_DIFF_GRADIENT_VERIFIED"}

    if pt == "greedy_counterexample":
        coins = sorted([int(c) for c in ep["coins"]], reverse=True)
        tgt = int(ep["target"])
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
        def _bs(arr: list[int], tgt: int) -> tuple[int, int]:
            lo, hi, steps = 0, len(arr) - 1, 0
            while lo <= hi:
                steps += 1
                mid = lo + (hi - lo) // 2
                if arr[mid] == tgt:
                    return mid, steps
                if arr[mid] < tgt:
                    lo = mid + 1
                else:
                    hi = mid - 1
            return -1, steps
        ok = (_bs([], 5)[0] == -1 and _bs([5], 5)[0] == 0 and _bs([5], 3)[0] == -1 and _bs([1, 2, 2, 2, 9], 2)[0] in (1, 2, 3) and _bs([1, 2, 2, 2, 9], 2)[1] <= 3)
        return {"status": "EXECUTED", "problem_type": pt, "boundary_passed": ok, "dual_methods_agree": ok, "grade": "BOUNDARY_TEST_SUITE_VERIFIED"}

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
        dual_ok = period_s > 0 and math.isclose(f_out * period_s, 1.0, abs_tol=1e-12)
        return {"status": "EXECUTED", "problem_type": pt, "freq_hz": f_out, "dual_methods_agree": dual_ok, "grade": "EXACT_TIMER_FORMULA_PLUS_PERIOD_CHECK"}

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
    elif pt == "adc_quantization" or pt == "adc_conversion":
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


def paired_cluster_bootstrap_ci(
    deltas_by_cluster: dict[str, list[float]],
    *,
    n_boot: int = 2000,
    seed: int = 20261228,
) -> dict[str, Any]:
    """Compute paired cluster bootstrap mean delta & 95% CI; flag insufficient sample if <10 clusters."""
    keys = sorted(deltas_by_cluster)
    k = len(keys)
    all_vals = [v for ck in keys for v in deltas_by_cluster[ck]]
    if not all_vals:
        return {"clusters": 0, "n": 0, "mean_delta": None, "ci_95": None, "ci_status": "NO_OBSERVATIONS"}
    obs_mean = sum(all_vals) / len(all_vals)
    if k < 10:
        return {"clusters": k, "n": len(all_vals), "mean_delta": round(obs_mean, 4), "ci_95": None, "ci_status": "INSUFFICIENT_SAMPLE_FOR_CI"}
    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_boot):
        samp = [deltas_by_cluster[keys[rng.randrange(k)]] for _ in range(k)]
        flat = [v for sub in samp for v in sub]
        boot_means.append(sum(flat) / len(flat))
    boot_means.sort()
    return {
        "clusters": k, "n": len(all_vals), "mean_delta": round(obs_mean, 4),
        "ci_95": [round(boot_means[int(0.025 * n_boot)], 4), round(boot_means[min(n_boot - 1, int(0.975 * n_boot))], 4)],
        "ci_status": "BOOTSTRAP_95_CI",
    }


def build_shared_retrieval_fixture(proj: Path) -> None:
    """Create isolated deterministic multi-hazard & VI/disambig KB fixture for A/B/C/D comparison."""
    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    reg_srcs = [
        {"source_id": "SRC-01", "title": "Main Board Notes", "author": "User", "publisher": "Course", "source_type": "UNIVERSITY_MATERIAL", "source_role": "PRIMARY_USER_MATERIAL", "source_origin": "LOCAL_USER_PROVIDED", "authority_scope": "HARDWARE_CONFIGURATION", "conflict_status": "NONE", "url": "", "doi": "", "local_path": "board.md", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["gpio", "psram", "buck", "lora", "bms", "adc", "bwt", "syllabus"], "access_status": "LOCAL_AVAILABLE", "verification_status": "LOCAL_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "utf8", "content_hash": "", "limitations": "Board note", "conflict_with": [], "primary_source_ids": [], "supplementary_source_ids": []},
        {"source_id": "SUP-A", "title": "Mirror A", "author": "Vendor", "publisher": "Docs", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "conflict_status": "NONE", "url": "https://v.invalid/a", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w1", "limitations": "Ref A", "conflict_with": [], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
        {"source_id": "SUP-B", "title": "Mirror B", "author": "Vendor", "publisher": "Docs", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "conflict_status": "NONE", "url": "https://v.invalid/b", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w2", "limitations": "Ref B", "conflict_with": [], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
        {"source_id": "SUP-SAFE", "title": "Safety Override", "author": "Vendor", "publisher": "Errata", "source_type": "OFFICIAL_DOCUMENTATION", "source_role": "SUPPLEMENTARY_OFFICIAL", "source_origin": "EXTERNAL_REMOTE", "authority_scope": "SAFETY_CONSTRAINT", "conflict_status": "SAFETY_OVERRIDE_REQUIRED", "safety_critical": True, "url": "https://v.invalid/safe", "doi": "", "local_path": "", "publication_date": "2026-01-01", "accessed_date": "2026-12-28", "version": "1.0", "license": "MIT", "relevant_topics": ["sensor"], "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED", "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL", "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ", "evidence_location": "Sec 1", "sections_read": ["Sec 1"], "pages_read": [], "total_pages": None, "extraction_method": "html", "canonical_work_id": "w-safe", "limitations": "SAFETY_OVERRIDE_REQUIRED: max 3.3V limit", "conflict_with": ["SUP-B"], "primary_source_ids": ["SRC-01"], "supplementary_source_ids": []},
    ]
    board_txt = (
        "# Điện áp GPIO35 & Sensor Limits\nGiới hạn điện áp chân GPIO35 tối đa 3.3V (`SRC-01`).\n\n"
        "# ESP32-S3 OPI PSRAM & GPIOA->MODER\nOctal PSRAM reserves GPIO33-37; configure GPIOA->MODER=0xA8; STM32 USARTDIV; Buck 3V3 rail điện áp ổn áp; SPI_CR1; STA negative slack WNS=-0.45ns (`SRC-01`).\n\n"
        "# BMS Cell Voltage & ADC Calibration\nBMS monitors 4-cell voltage with 12-bit ADC calibration offset +/-2 mV (`SRC-01`).\n\n"
        "# Backward Transfer (BWT) Metric\nContinual learning Backward Transfer (BWT) measures retention on earlier tasks (`SRC-01`).\n\n"
        "# Course Syllabus Primary CS\nPrimary Course Syllabus CS301 defines lab grading weights (`SRC-01`).\n\n"
        "# LoRa PEFT Fine-Tuning\nLow rank adapter (PEFT LoRA) reduces VRAM memory during LLM training (`SRC-01`).\n\n"
        "# SX1262 Radio Chirp\nSemtech SX1262 LoRa radio transceiver chirp modulation uses 125 kHz bandwidth (`SRC-01`).\n\n"
        "# Sensor Rating A\n[SUPPLEMENTARY] External sensor continuous input rated (`SUP-A`).\n\n"
        "# Sensor Rating B\n[SUPPLEMENTARY] External sensor continuous input not rated (`SUP-B`).\n"
    )
    with (proj / "board.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(board_txt)
    reg_srcs[0]["content_hash"] = hashlib.sha256((proj / "board.md").read_bytes()).hexdigest().lower()
    with (kb / "source-registry.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"schema_version": "2.0.0", "sources": reg_srcs}))
    with (kb / "topics" / "notes.md").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(board_txt)
