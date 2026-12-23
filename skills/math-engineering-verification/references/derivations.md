# Derivation and engineering checks

Use a compact record for each claim.

```text
Claim and quantifiers | knowns with units and uncertainty | unknowns
Domain, conventions, assumptions and missing data
Step | transformation or law | conditions | units and shape | reversible?
Independent check | discrepancy | validity range | open cases
```

## Continuous and discrete problems

- For a limit check both sides and domain endpoints. For integration check
  singularities and convergence, then differentiate the antiderivative.
  Establish domination or other sufficient conditions before interchanging
  limits, integrals, expectations or derivatives.
- In multivariable calculus specify the region, boundary orientation,
  coordinate map and absolute Jacobian determinant for volume changes.
  Compare directional derivatives with the gradient. Search the boundary
  as well as stationary points. A singular Hessian may be inconclusive.
- For differential equations specify order, initial or boundary conditions,
  regularity and interval of existence. Check the residual and **every**
  condition. For $y'+ay=0$, $y(0)=b$, substitution of $be^{-at}$ cancels
  the two terms. Uniqueness follows from the linear IVP with constant $a$.
  Here $a$ has units of inverse time. Check $a=0$ independently.
- For discrete proofs pin the starting index, empty case and invariant.
  For $\sum_{k=1}^n k=n(n+1)/2$, verify $n=0$, assume the formula at
  $n\ge0$, add $n+1$ and factor $(n+1)(n+2)/2$. In counting arguments
  check disjointness and exhaustiveness before summing cases.
- In probability specify support, measure, normalization, conditioning
  events and independence. Check the denominator of conditional probabilities.
  In statistics identify sampling unit, dependence, estimand, estimator bias,
  sample size, missingness and interval assumptions. Distinguish standard
  deviation from standard error. With correlated inputs use first-order
  propagation $u_y^2\approx J\Sigma J^\mathsf{T}$ and check linearity.

## Circuits, electronics and transforms

1. Mark reference node, current arrows, passive signs, initial energy,
   source/load impedances and operating range. Apply KCL/KVL and check
   power balance. For analog devices verify bias region, headroom, saturation,
   bandwidth and slew against the actual model. For digital paths check
   logic thresholds, noise margins, fanout, setup and hold at worst corners.
2. Example — an ideal unloaded series RC low-pass with output across C has
   $RC\,dv_o/dt+v_o=v_i$. For $R,C>0$, zero initial voltage and a step of
   amplitude $V$, $v_o=V(1-e^{-t/(RC)})$ for $t\ge0$. Check $RC$ in seconds,
   initial slope $V/(RC)$ and DC gain one. Recompute if loaded.
3. State Fourier convention $X(f)=\int x(t)e^{-j2\pi ft}\,dt$ and inverse
   scaling. For DSP fix sample rate, anti-alias assumptions, window, DFT
   length and normalization. Verify bin spacing $f_s/N$, leakage, Parseval
   scaling and DC/Nyquist treatment in one-sided spectra.
4. Specify unilateral or bilateral Laplace and Z-transform, initial terms,
   poles and region of convergence. For $a^nu[n]$, $a\ne0$, sum the geometric
   series to get $1/(1-az^{-1})$ on $|z|>|a|$. Check the unit circle before
   using the DTFT. Require the imaginary axis for ordinary Fourier evaluation
   of a bilateral Laplace transform.
5. For negative unity feedback derive $T=L/(1+L)$. Inspect internal modes
   before cancellation, continuous left-half-plane or discrete unit-disk
   stability, delay, margins, saturation and sampling effects. Check
   controllability and observability ranks for state-space claims.
   Verify final-value theorem conditions before reporting steady state.
