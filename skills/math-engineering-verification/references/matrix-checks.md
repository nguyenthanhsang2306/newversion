# Linear algebra and optimization

## Select the factorization by its assumptions

For real $A\in\mathbb R^{m\times n}$ let $k=\min(m,n)$. Use adjoints for
complex inner products. Compare reconstructions and invariant subspaces
when signs, phases or repeated eigenvalues make individual vectors ambiguous.

| Method | Preconditions and independent check |
|---|---|
| Thin SVD | $A=U\Sigma V^\mathsf{T}$ with $U:m\times k$, $V:n\times k$. Test orthonormal columns, descending nonnegative singular values and reconstruction. State numerical rank threshold. |
| Eigendecomposition | For square A test $AV=V\Lambda$. Hermitian A admits an orthonormal eigenbasis. A defective matrix lacks a full basis. Use Schur form for general square A. |
| Cholesky | Verify symmetry and positive definiteness before $A=LL^\mathsf{T}$. Check positive diagonal and reconstruction. Report failures before adding any jitter. |
| QR | Reduced $Q:m\times k$, $R:k\times n$. Test $Q^\mathsf{T}Q=I$ and $QR=A$. For pivoting use the permuted columns. Check least-squares stationarity $A^\mathsf{T}(Ax-b)=0$. |
| Schur complement | In symmetric blocks $[A,B;B^\mathsf{T},D]$, solve $AX=B$ with invertible A. Then $S=D-B^\mathsf{T}X$. With $A\succ0$, full positive definiteness is equivalent to $S\succ0$ by completing the square. |

For a nonsingular square system report condition number
$\kappa_2(A)=\sigma_{\max}/\sigma_{\min}$ and scaled residual
$\|Ax-b\|/(\|A\|\|x\|+\|b\|)$. Treat a zero denominator separately.
A small residual may coexist with large forward error. Prefer solves to
explicit inverses. For full column rank, normal equations square the
2-norm condition number. Use QR or SVD for sensitive least squares.

For $N>1$ iid row observations of dimension $p$, center each column to form
$X_c$. Estimate sample covariance by $X_c^\mathsf{T}X_c/(N-1)$. Check
symmetry, PSD and rank at most $\min(p,N-1)$. Report missing-data policy.
Diagonal loading $\lambda I$ changes the estimator. Explain scale, units
and choice of $\lambda$ and show sensitivity to it.

## Gradient and Hessian template

Let $x\in\mathbb R^n$, $b\in\mathbb R^m$, $\lambda\ge0$ and $r=Ax-b$.
For $f=(r^\mathsf{T}r+\lambda x^\mathsf{T}x)/2$,

$$df=r^\mathsf{T}A\,dx+\lambda x^\mathsf{T}dx,\quad
\nabla f=A^\mathsf{T}r+\lambda x,\quad
H=A^\mathsf{T}A+\lambda I_n.$$

Gradient is $n\times1$, Hessian $n\times n$. Since
$v^\mathsf{T}Hv=\|Av\|^2+\lambda\|v\|^2\ge0$ for all $v$, this quadratic
is convex on $\mathbb R^n$. Positive $\lambda$ gives a unique minimizer.
For matrix variables collect $df=\operatorname{tr}(G^\mathsf{T}dX)$
with $G$ shaped like $X$. State any symmetry restrictions on perturbations.

For inequalities $g_i\le0$ and affine equalities $h=0$ form
$L=f+\mu^\mathsf{T}g+\nu^\mathsf{T}h$. Check primal feasibility, $\mu\ge0$,
stationarity and $\mu_i g_i=0$. Distinguish KKT necessity under a constraint
qualification from sufficiency in the differentiable convex case.
