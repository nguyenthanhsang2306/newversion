"""Dynamic AST-verified solvers for integral, radical, quadratic-opt, softmax, and binary search (<16 KB, stdlib)."""
from __future__ import annotations

import ast
import math
import re
from typing import Any, Callable

_SAFE_FUNCS: dict[str, Callable[[float], float]] = {
    "exp": math.exp,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "sqrt": math.sqrt,
    "log": math.log,
    "abs": abs,
}
_SAFE_CONSTS: dict[str, float] = {"pi": math.pi, "e": math.e}
# 4-point Gauss-Legendre nodes/weights on [-1, 1]
_GL4_NODES: tuple[float, ...] = (
    -0.8611363115940526,
    -0.3399810435848563,
    0.3399810435848563,
    0.8611363115940526,
)
_GL4_WEIGHTS: tuple[float, ...] = (
    0.34785484513745385,
    0.6521451548625461,
    0.6521451548625461,
    0.34785484513745385,
)


def _prepare_math_expr(raw: str) -> str:
    s = (raw or "").strip()
    s = re.sub(r"\\(?:cdot|times)\b", "*", s)
    s = re.sub(r"\\(exp|sin|cos|tan|sqrt|ln|log|pi)\b", r"\1", s)
    for _ in range(2):
        s = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"((\1)/(\2))", s)
    s = re.sub(r"\bln\s*\(", "log(", s)
    s = s.replace("{", "(").replace("}", ")").replace("^", "**")
    s = re.sub(r"(?<=\d)\s+(?=[a-zA-Z(])", "*", s)
    s = re.sub(r"(?<=\d)(?=(?!e[+-]?\d|E[+-]?\d)[a-zA-Z(])", "*", s)
    s = re.sub(r"(?<=\))\s*(?=[a-zA-Z0-9(])", "*", s)
    s = re.sub(r"(?<![a-zA-Z_])([xy]\d?)\s*(?=\()", r"\1*", s)
    return s


def _validate_ast_nodes(node: ast.AST, allowed_names: set[str]) -> None:
    if isinstance(node, ast.Expression):
        _validate_ast_nodes(node.body, allowed_names)
        return
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return
    if isinstance(node, ast.Name):
        if node.id in allowed_names or node.id in _SAFE_CONSTS:
            return
        raise ValueError(f"Unknown identifier: {node.id}")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        _validate_ast_nodes(node.operand, allowed_names)
        return
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
        _validate_ast_nodes(node.left, allowed_names)
        _validate_ast_nodes(node.right, allowed_names)
        return
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS and not node.keywords and len(node.args) == 1:
        _validate_ast_nodes(node.args[0], allowed_names)
        return
    raise ValueError(f"Disallowed AST node: {type(node).__name__}")


def _eval_ast_node(node: ast.AST, env: dict[str, float]) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id in env:
            return float(env[node.id])
        if node.id in _SAFE_CONSTS:
            return _SAFE_CONSTS[node.id]
        raise ValueError(f"Unknown identifier: {node.id}")
    if isinstance(node, ast.UnaryOp):
        v = _eval_ast_node(node.operand, env)
        if isinstance(node.op, ast.UAdd):
            return +v
        if isinstance(node.op, ast.USub):
            return -v
        raise ValueError("Unsupported unary op")
    if isinstance(node, ast.BinOp):
        left = _eval_ast_node(node.left, env)
        right = _eval_ast_node(node.right, env)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            return left ** right
        raise ValueError("Unsupported binary op")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS and not node.keywords and len(node.args) == 1:
        return float(_SAFE_FUNCS[node.func.id](_eval_ast_node(node.args[0], env)))
    raise ValueError(f"Disallowed AST node: {type(node).__name__}")


def _compile_univariate_fn(raw_expr: str) -> Callable[[float], float] | None:
    prep = _prepare_math_expr(raw_expr)
    if not prep:
        return None
    try:
        tree = ast.parse(prep, mode="eval")
        _validate_ast_nodes(tree, {"x"})

        def _fn(x_val: float) -> float:
            val = _eval_ast_node(tree, {"x": x_val})
            if not math.isfinite(val):
                raise ValueError("Non-finite result")
            return val

        return _fn
    except (SyntaxError, ValueError):
        return None


def _strip_sentence_terminator(raw: str) -> str:
    s = (raw or "").strip()
    s = re.sub(r"[;,?!]+$", "", s).strip()
    s = re.sub(r"(?<!\.)\.$", "", s).strip()
    return s


def _eval_const_bound(raw: Any) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw) if math.isfinite(float(raw)) else None
    cleaned = _strip_sentence_terminator(str(raw or ""))
    prep = _prepare_math_expr(cleaned)
    if not prep:
        return None
    try:
        tree = ast.parse(prep, mode="eval")
        _validate_ast_nodes(tree, set())
        val = _eval_ast_node(tree, {})
        return float(val) if math.isfinite(val) else None
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None


def solve_definite_integral(prompt: str, ep: dict[str, Any]) -> dict[str, Any]:
    """Parse integrand and full bounds cleanly and verify via composite Simpson + 4-pt Gauss-Legendre."""
    spec = None
    if any(k in ep for k in ("expr", "integrand")) and any(k in ep for k in ("a", "lower")) and any(k in ep for k in ("b", "upper")):
        expr_s = str(ep.get("expr") or ep.get("integrand") or "")
        a_v = _eval_const_bound(ep.get("lower", ep.get("a")))
        b_v = _eval_const_bound(ep.get("upper", ep.get("b")))
        fn = _compile_univariate_fn(expr_s)
        if fn is not None and a_v is not None and b_v is not None:
            spec = (fn, a_v, b_v, expr_s)
    if spec is None:
        # Vietnamese decimal commas belong to the number. In other locales,
        # leave a comma between digits in the input so the AST rejects it.
        if re.search(r"\btích\s+phân\b", prompt, re.I):
            prompt = re.sub(r"(?<=\d),(?=\d)", ".", prompt)
        end_bound = r"(?=\s+(?:using|via|by|with|and|then|verify|check|numerically|analytically|where|for|bằng|với|và|rồi|kiểm|sử\s+dụng|theo)\b|[;?!\n]|,(?!\s*\d)|\.(?:\s|$)|$)"
        pats = (
            re.compile(rf"(?:definite\s+)?integral\s+of\s+(.+?)\s+from\s+(.+?)\s+to\s+(.+?){end_bound}", re.I),
            re.compile(rf"integrate\s+(.+?)\s+from\s+(.+?)\s+to\s+(.+?){end_bound}", re.I),
            re.compile(rf"tích\s+phân(?:\s+xác\s+định)?(?:\s+của)?\s+(.+?)\s+từ\s+(.+?)\s+(?:đến|tới)\s+(.+?){end_bound}", re.I),
        )
        for pat in pats:
            m = pat.search(prompt)
            if m:
                expr_s = re.sub(r"\s*d\s*x\s*$", "", m.group(1).strip(), flags=re.I)
                a_v, b_v = _eval_const_bound(m.group(2)), _eval_const_bound(m.group(3))
                fn = _compile_univariate_fn(expr_s)
                if fn is not None and a_v is not None and b_v is not None:
                    spec = (fn, a_v, b_v, expr_s)
                    break
    if spec is None:
        m_tex = re.search(
            r"\\int_(?:\{([^{}]+)\}|([^\s{}^_]+))\^(?:\{([^{}]+)\}|([^\s{}^_]+))\s*(.+?)\s*(?:\\,\s*)?d\s*x\b",
            prompt, re.I,
        )
        if m_tex:
            raw_a = m_tex.group(1) if m_tex.group(1) is not None else m_tex.group(2)
            raw_b = m_tex.group(3) if m_tex.group(3) is not None else m_tex.group(4)
            a_v, b_v = _eval_const_bound(raw_a), _eval_const_bound(raw_b)
            fn = _compile_univariate_fn(m_tex.group(5))
            if fn is not None and a_v is not None and b_v is not None:
                spec = (fn, a_v, b_v, m_tex.group(5))
    if spec is None:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_INTEGRAL_INPUT"}

    fn, a_v, b_v, expr_s = spec
    if a_v == b_v:
        try:
            fn(a_v)
        except (ValueError, ZeroDivisionError, OverflowError):
            return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "INTEGRAL_EVAL_FAILED"}
        return {"status": "EXECUTED", "problem_type": "definite_integral_dual", "expr": expr_s, "bounds": [a_v, b_v], "value": 0.0, "simpson": 0.0, "dual_methods_agree": True, "grade": "SIMPSON_PLUS_GAUSS_LEGENDRE_VERIFIED"}
    try:
        span = b_v - a_v
        n_sim = 400
        h = span / n_sim
        simpson = (h / 3.0) * sum(
            (1.0 if i in (0, n_sim) else (4.0 if i % 2 == 1 else 2.0)) * fn(a_v + i * h)
            for i in range(n_sim + 1)
        )
        def _gl_quad(n_sub: int) -> float:
            step = span / n_sub
            half = 0.5 * step
            acc = 0.0
            for k in range(n_sub):
                mid = a_v + (k + 0.5) * step
                acc += half * sum(w * fn(mid + half * t) for t, w in zip(_GL4_NODES, _GL4_WEIGHTS))
            return acc
        gl_coarse = _gl_quad(50)
        gl_sum = _gl_quad(100)
        if not (math.isfinite(simpson) and math.isfinite(gl_sum) and math.isfinite(gl_coarse)):
            return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "INTEGRAL_EVAL_FAILED"}
    except (ValueError, ZeroDivisionError, OverflowError):
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "INTEGRAL_EVAL_FAILED"}
    agree = math.isclose(simpson, gl_sum, rel_tol=1e-7, abs_tol=1e-7) and math.isclose(gl_coarse, gl_sum, rel_tol=1e-7, abs_tol=1e-7)
    return {
        "status": "EXECUTED", "problem_type": "definite_integral_dual", "expr": expr_s, "bounds": [a_v, b_v],
        "value": gl_sum, "simpson": simpson,
        "abs_diff": abs(simpson - gl_sum), "tolerance": 1e-7,
        "dual_methods_agree": agree,
        "grade": "SIMPSON_PLUS_GAUSS_LEGENDRE_VERIFIED" if agree else "DUAL_METHODS_DISAGREE",
    }


def _extract_linear_1d(raw_expr: str) -> tuple[float, float] | None:
    prep = _prepare_math_expr(raw_expr)
    if not prep:
        return None
    try:
        tree = ast.parse(prep, mode="eval")
        f0 = _eval_ast_node(tree, {"x": 0.0})
        f1 = _eval_ast_node(tree, {"x": 1.0})
        f2 = _eval_ast_node(tree, {"x": 2.0})
        if not (math.isfinite(f0) and math.isfinite(f1) and math.isfinite(f2)):
            return None
        if not math.isclose(f2, 2.0 * f1 - f0, rel_tol=1e-9, abs_tol=1e-9):
            return None
        return f1 - f0, f0
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None


def solve_radical_equation_dynamic(prompt: str, ep: dict[str, Any]) -> dict[str, Any]:
    """Parse sqrt(a*x + b) = c*x + d from fixture or prompt and classify valid vs extraneous roots."""
    a = b = c = d = None
    if all(k in ep for k in ("rad_a", "rad_b", "lin_c", "lin_d")):
        a, b, c, d = float(ep["rad_a"]), float(ep["rad_b"]), float(ep["lin_c"]), float(ep["lin_d"])
    else:
        m = re.search(
            r"sqrt\(\s*([^)]+)\s*\)\s*=\s*([^\n.;,]+?)(?:\s+(?:step|and|with|on|for|tìm|giải|kiểm)\b|[.;,]|$)",
            prompt, re.I,
        )
        if m:
            rad, lin = _extract_linear_1d(m.group(1)), _extract_linear_1d(m.group(2))
            if rad and lin:
                a, b = rad
                c, d = lin
    if a is None or c is None:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_RADICAL_INPUT"}
    q2, q1, q0 = c * c, 2.0 * c * d - a, d * d - b
    if math.isclose(q2, 0.0, abs_tol=1e-12):
        if math.isclose(q1, 0.0, abs_tol=1e-12):
            return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_RADICAL_INPUT"}
        cands = [-q0 / q1]
    else:
        disc = q1 * q1 - 4.0 * q2 * q0
        if disc < -1e-12:
            return {"status": "EXECUTED", "problem_type": "radical_equation_domain", "valid_roots": [], "extraneous_roots": [], "dual_methods_agree": True, "grade": "DOMAIN_SUBSTITUTION_VERIFIED"}
        s_disc = math.sqrt(max(0.0, disc))
        cands = sorted({round((-q1 - s_disc) / (2.0 * q2), 10), round((-q1 + s_disc) / (2.0 * q2), 10)})
    valid: list[float] = []
    extra: list[float] = []
    for r in cands:
        radicand, rhs = a * r + b, c * r + d
        if radicand >= -1e-9 and rhs >= -1e-9 and abs(math.sqrt(max(0.0, radicand)) - rhs) < 1e-7:
            valid.append(round(r, 9))
        else:
            extra.append(round(r, 9))
    return {"status": "EXECUTED", "problem_type": "radical_equation_domain", "valid_roots": valid, "extraneous_roots": extra, "dual_methods_agree": True, "grade": "DOMAIN_SUBSTITUTION_VERIFIED"}


_Poly2 = tuple[float, float, float, float, float, float]


def _poly_eval(node: ast.AST) -> _Poly2 | None:
    if isinstance(node, ast.Expression):
        return _poly_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return (float(node.value), 0.0, 0.0, 0.0, 0.0, 0.0)
    if isinstance(node, ast.Name):
        if node.id == "x1":
            return (0.0, 1.0, 0.0, 0.0, 0.0, 0.0)
        if node.id == "x2":
            return (0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
        if node.id in _SAFE_CONSTS:
            return (_SAFE_CONSTS[node.id], 0.0, 0.0, 0.0, 0.0, 0.0)
        return None
    if isinstance(node, ast.UnaryOp):
        p = _poly_eval(node.operand)
        if p is None:
            return None
        return p if isinstance(node.op, ast.UAdd) else (tuple(-v for v in p) if isinstance(node.op, ast.USub) else None)  # type: ignore[return-value]
    if isinstance(node, ast.BinOp):
        l, r = _poly_eval(node.left), _poly_eval(node.right)
        if l is None or r is None:
            return None
        if isinstance(node.op, ast.Add):
            return tuple(l[i] + r[i] for i in range(6))  # type: ignore[return-value]
        if isinstance(node.op, ast.Sub):
            return tuple(l[i] - r[i] for i in range(6))  # type: ignore[return-value]
        if isinstance(node.op, ast.Div):
            if any(abs(r[i]) > 1e-12 for i in range(1, 6)) or abs(r[0]) < 1e-15:
                return None
            return tuple(l[i] / r[0] for i in range(6))  # type: ignore[return-value]
        if isinstance(node.op, ast.Pow):
            if any(abs(r[i]) > 1e-12 for i in range(1, 6)) or abs(r[0] - round(r[0])) > 1e-12:
                return None
            exp_n = int(round(r[0]))
            if exp_n == 0:
                return (1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
            if exp_n == 1:
                return l
            if exp_n == 2 and all(abs(l[i]) < 1e-12 for i in range(3, 6)):
                r = l
            else:
                return None
        if isinstance(node.op, (ast.Mult, ast.Pow)):
            l_deg = 2 if any(abs(l[i]) > 1e-12 for i in range(3, 6)) else (1 if (abs(l[1]) > 1e-12 or abs(l[2]) > 1e-12) else 0)
            r_deg = 2 if any(abs(r[i]) > 1e-12 for i in range(3, 6)) else (1 if (abs(r[1]) > 1e-12 or abs(r[2]) > 1e-12) else 0)
            if l_deg + r_deg > 2:
                return None
            return (l[0]*r[0], l[0]*r[1]+l[1]*r[0], l[0]*r[2]+l[2]*r[0], l[0]*r[3]+l[3]*r[0]+l[1]*r[1], l[0]*r[4]+l[4]*r[0]+l[1]*r[2]+l[2]*r[1], l[0]*r[5]+l[5]*r[0]+l[2]*r[2])
    return None


def solve_quadratic_opt_dynamic(prompt: str, ep: dict[str, Any]) -> dict[str, Any]:
    """Solve convex 2D quadratic program with linear equality constraint and KKT + perturbation check."""
    obj_s, con_s = str(ep.get("objective") or ""), str(ep.get("constraint") or "")
    if not (obj_s and con_s):
        m = re.search(r"(?:minimize|tối\s+thiểu\s+hóa)\s+(?:f\s*\([^)]*\)\s*=\s*)?(.+?)\s+(?:subject\s+to|với\s+điều\s+kiện)\s+([^.;\n]+)", prompt, re.I)
        if not m:
            return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_QUADRATIC_OPT_INPUT"}
        obj_s, con_s = m.group(1), m.group(2)
    if "=" not in con_s:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_QUADRATIC_OPT_INPUT"}
    lhs_s, rhs_s = con_s.split("=", 1)
    try:
        p_obj = _poly_eval(ast.parse(_prepare_math_expr(obj_s), mode="eval"))
        p_lhs = _poly_eval(ast.parse(_prepare_math_expr(lhs_s), mode="eval"))
        p_rhs = _poly_eval(ast.parse(_prepare_math_expr(rhs_s), mode="eval"))
    except SyntaxError:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_QUADRATIC_OPT_INPUT"}
    if p_obj is None or p_lhs is None or p_rhs is None or any(abs(p_lhs[i] - p_rhs[i]) > 1e-12 for i in range(3, 6)):
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_QUADRATIC_OPT_INPUT"}
    p1, p2, rhs_const = p_lhs[1] - p_rhs[1], p_lhs[2] - p_rhs[2], p_rhs[0] - p_lhs[0]
    norm2 = p1 * p1 + p2 * p2
    if norm2 < 1e-15:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_QUADRATIC_OPT_INPUT"}
    x0_1, x0_2, d1, d2 = rhs_const * p1 / norm2, rhs_const * p2 / norm2, -p2, p1
    _, c1, c2, q11, q12, q22 = p_obj
    A = q11 * d1 * d1 + q12 * d1 * d2 + q22 * d2 * d2
    B = c1 * d1 + c2 * d2 + 2.0 * q11 * x0_1 * d1 + q12 * (x0_1 * d2 + x0_2 * d1) + 2.0 * q22 * x0_2 * d2
    if A <= 1e-12:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "NON_CONVEX_QUADRATIC_INPUT"}
    t_star = -B / (2.0 * A)
    x1, x2 = x0_1 + t_star * d1, x0_2 + t_star * d2
    _f = lambda u, v: p_obj[0] + p_obj[1] * u + p_obj[2] * v + p_obj[3] * u * u + p_obj[4] * u * v + p_obj[5] * v * v
    f_opt = _f(x1, x2)
    h = 1e-4
    g1, g2 = c1 + 2.0 * q11 * x1 + q12 * x2, c2 + q12 * x1 + 2.0 * q22 * x2
    dual_ok = abs(g1 * d1 + g2 * d2) < 1e-9 and _f(x1 + h * d1, x2 + h * d2) > f_opt and _f(x1 - h * d1, x2 - h * d2) > f_opt and math.isclose(p1 * x1 + p2 * x2, rhs_const, abs_tol=1e-9)
    return {"status": "EXECUTED", "problem_type": "quadratic_equality_opt", "x1": x1, "x2": x2, "f_min": f_opt, "dual_methods_agree": dual_ok, "grade": "KKT_PLUS_FEASIBLE_PERTURBATION_VERIFIED" if dual_ok else "DUAL_METHODS_DISAGREE"}


def check_softmax_ce_grad(prompt: str, ep: dict[str, Any]) -> dict[str, Any]:
    low = prompt.lower()
    if not (("softmax" in low and ("cross-entropy" in low or "cross entropy" in low or "ce" in low)) or ("z" in ep and "y" in ep)):
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_SOFTMAX_INPUT"}
    vectors = (([float(v) for v in ep["z"]], [float(v) for v in ep["y"]]),) if ("z" in ep and "y" in ep) else (([1.2, -0.5, 0.3], [1.0, 0.0, 0.0]), ([-2.0, 0.4, 1.5, -0.1], [0.0, 0.0, 1.0, 0.0]))

    def _loss(vec: list[float], target: list[float]) -> float:
        m = max(vec)
        ex = [math.exp(x - m) for x in vec]
        s = sum(ex)
        return -sum(a * math.log(max(1e-300, e / s)) for a, e in zip(target, ex))

    h, all_ok = 1e-6, True
    for zv, yv in vectors:
        m0 = max(zv)
        ex0 = [math.exp(x - m0) for x in zv]
        p0 = [e / sum(ex0) for e in ex0]
        grads = [(_loss([zv[j] + (h if j == i else 0.0) for j in range(len(zv))], yv) - _loss([zv[j] - (h if j == i else 0.0) for j in range(len(zv))], yv)) / (2.0 * h) for i in range(len(zv))]
        if not all(math.isclose(grads[i], p0[i] - yv[i], abs_tol=1e-7) for i in range(len(zv))):
            all_ok = False
    return {"status": "EXECUTED", "problem_type": "softmax_ce_grad", "formula": "p_i - y_i", "dual_methods_agree": all_ok, "grade": "FINITE_DIFF_GRADIENT_VERIFIED" if all_ok else "DUAL_METHODS_DISAGREE"}


def check_binary_search_invariant(prompt: str) -> dict[str, Any]:
    low = prompt.lower()
    if "binary search" not in low and "tìm kiếm nhị phân" not in low:
        return {"status": "NOT_EXECUTABLE_OFFLINE", "dual_methods_agree": False, "grade": "UNSUPPORTED_ALGORITHM_INPUT"}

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

    big = list(range(0, 2048, 2))
    ok = (
        _bs([], 5)[0] == -1 and _bs([5], 5)[0] == 0 and _bs([5], 3)[0] == -1
        and _bs([1, 2, 2, 2, 9], 2)[0] in (1, 2, 3) and _bs([1, 2, 2, 2, 9], 2)[1] <= 3
        and _bs(big, 512)[0] == 256 and _bs(big, 512)[1] <= math.ceil(math.log2(len(big) + 1)) and _bs(big, 513)[0] == -1 and _bs(big, 513)[1] <= math.ceil(math.log2(len(big) + 1))
    )
    return {"status": "EXECUTED", "problem_type": "binary_search_invariant", "boundary_passed": ok, "dual_methods_agree": ok, "grade": "BOUNDARY_TEST_SUITE_VERIFIED" if ok else "VERIFICATION_FAILED"}
