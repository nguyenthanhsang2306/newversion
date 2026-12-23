---
name: math-engineering-verification
description: "Use when proving or verifying linear algebra (SVD/Cholesky/QR/Schur/eigen), matrix calculus gradients/Hessians, convex optimization, Fourier/Laplace/Z-transforms, control/circuits, units, or checking symbolic/numerical equivalence with Python (SymPy/NumPy/SciPy/MATLAB). Not for beginner conceptual tutoring."
license: MIT-Custom
---

# Math and engineering verification

## Define the claim

1. Restate the proposition, quantifiers, requested accuracy and physical model.
2. List givens, unknowns, constants, domains, units and coordinate conventions.
   Declare real or complex fields, differentiability, rank and boundary data.
3. Record the dimensions of each input, intermediate result and output.
   Distinguish scalars, column vectors, row vectors and batches.
4. If a missing sign convention, initial value or sampling rate changes the
   answer, give conditional branches or request the specific datum.
   Keep unknown parameters symbolic. Label illustrative values.
5. Route an introductory explanation to `first-principles-tutor`.

## Derive before computing

- State the theorem or physical law and verify its hypotheses at each use.
- Track implication versus equivalence. Preserve excluded denominators,
  branches, convergence regions, orientation and integration constants.
- Verify matrix products and transpose conventions before cancellation.
  Never commute factors without justification.
- Check homogeneous dimensions before addition and dimensionless arguments
  for logarithms, trigonometric functions and exponentials.
- Substitute into the original system. Check a boundary, a limiting case,
  a degenerate example and a potential counterexample.

Choose the relevant reference for the derivation.

- [Derivation templates](references/derivations.md) covers calculus, ODEs,
  discrete mathematics, probability, statistics, circuits, electronics,
  signals and systems, DSP and feedback control.
- [Matrix checks](references/matrix-checks.md) covers numerical linear algebra,
  matrix calculus, covariance, regularization and convex optimization.

## Independent verification

Use [runnable checks](references/numerical-checks.md) for local Python
experiments or translation to MATLAB. Work from the original definition.
Use exact arithmetic when feasible. State package availability, dtype,
conditioning, seed, tolerances and why the tolerance fits the claim.
Compare a residual and an independent observable. Vary step or precision
when cancellation or unstable discretization could mask an error.
If tools are absent, show a hand check and label unexecuted code.

## Report evidence separately

- **Mathematical proof** requires a valid argument for the full stated domain.
  A counterexample disproves a universal claim. Give its exact inputs.
- **Symbolic check** records transformations and assumptions. Inspect branch
  conditions and unresolved expressions before inferring an identity.
- **Numerical sanity check** reports sampled cases, errors and tolerances.
  Agreement on samples is never mathematical proof.
- **Engineering result** includes units, uncertainty, limits and model validity.
  Distinguish predicted behavior from measurements.

Check LaTeX grouping, indices, limits, superscripts and equation references.
Use `\mathbf{A}^{\mathsf T}` for transpose, `A^*` for the declared adjoint,
and `\mathrm{V}` for volts. Recheck the final displayed expression against
the derivation, including minus signs and factors of $2\pi$.
