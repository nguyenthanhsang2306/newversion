# Reproducible local checks

Run each Python block independently in a normal interpreter with assertions
enabled. Record package versions, actual errors and exceptions. These small
well-scaled examples use float64. Select tolerances anew for real data.

## NumPy directional gradient, curvature and factorization

```python
import numpy as np
rng = np.random.default_rng(42)
A = rng.normal(size=(7, 3))
b, x, v = (rng.normal(size=n) for n in (7, 3, 3))
v /= np.linalg.norm(v)
f = lambda z: (np.linalg.norm(A @ z - b)**2 + 0.5*(z @ z))/2
g = lambda z: A.T @ (A @ z - b) + 0.5*z
H = A.T @ A + 0.5*np.eye(3)
assert g(x).shape == x.shape and H.shape == (3, 3)
assert np.isfinite(H).all()
L = np.linalg.cholesky(H)
np.testing.assert_allclose(L @ L.T, H, rtol=1e-12, atol=1e-12)
for h in (1e-3, 1e-5):
    d = (f(x+h*v)-f(x-h*v))/(2*h)
    Hv = (g(x+h*v)-g(x-h*v))/(2*h)
    print(h, abs(d-g(x)@v), np.linalg.norm(Hv-H@v), np.linalg.cond(H))
    np.testing.assert_allclose(d, g(x)@v, atol=1e-8, rtol=1e-8)
    np.testing.assert_allclose(Hv, H@v, atol=1e-8, rtol=1e-8)
```

Repeat with dependent columns and zero regularization. Expect loss of
positive definiteness in exact arithmetic. Inspect singular values.
Reject nonfinite values before comparisons and check shapes before broadcasting.

## Optional SciPy integration and SymPy residual

```python
from math import exp
from scipy.integrate import solve_ivp
s = solve_ivp(lambda t,y: -2*y, (0,1), [3.], rtol=1e-10, atol=1e-12)
assert s.success and s.t[-1] == 1
err = abs(s.y[0,-1] - 3*exp(-2))
print(err)
assert err < 1e-8
```

```python
import sympy as sp
a,b,t = sp.symbols("a b t", real=True)
y = b*sp.exp(-a*t)
assert sp.simplify(sp.diff(y,t)+a*y) == 0
assert y.subs(t,0) == b
print(sp.latex(y))
```

Construct trusted expressions directly. Never evaluate untrusted formula
strings. A solver's unknown result leaves the claim open. For numerical
methods check convergence by refinement, stability, stopping residual and
iteration limits. For MATLAB record release/toolboxes and use a clean
workspace. Check one-based indexing, column order, `.*` versus `*`, and
`.'` versus conjugate transpose before comparing arrays.

Workflow inputs include REPO-07 sympy, uncertainty-and-units and matlab
(MIT repository) and REPO-18 NumPy and SciPy best practices (Apache-2.0).
