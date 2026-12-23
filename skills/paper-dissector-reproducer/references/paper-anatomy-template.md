# Paper Anatomy, Epistemic Extraction & Rival Explanations Template

Upgraded from V4.1 with ARA 4-stage epistemic capture (`Orchestra-Research/AI-Research-SKILLs`, MIT).

## 1. Identity & Verified Read Scope
- **Title / Authors / Year / Venue:** `<...>`
- **Primary Source & Official Code:** `<PDF / DOI / GitHub SHA>`
- **Verified Access Scope:** `<Full PDF + Appendices + Configs read>` | `<Abstract / Excerpt ONLY — gaps flagged below>`

## 2. Verbatim Evidence Capture & Core Synthesis
- Capture source tables/equations with exact IDs (`Eq. (3)`, `Table 1`, `Appendix B.2`) before computing derived views.
- **Problem Setup:** Inputs, outputs, constraints, objective.
- **SOTA Bottleneck:** Quantified runtime/memory/statistical failure of prior baselines.
- **Core Mechanism (`2-3` sentences):** Distinct algorithmic shift separated from rhetorical framing.

## 3. Cross-Paper Notation & Protocol Harmonization

| Paper Symbol | Tensor Shape & Semantics | Canonical Project Symbol | Conversion / Trap Note |
|---|---|---|---|
| e.g., `B0-10x10` | `10` incremental tasks, `10` classes/task, `0` base warm-up | `T=10, C_t=10` | Verify zero exemplar overlap (`exemplar=0` vs `M=20/class`) |

## 4. Equation-to-Tensor Code Mapping
For every core equation:
1. Exact formula + stated validity assumptions + boundary conditions.
2. Separate **Algorithm 1 (Training)** vs **Algorithm 2 (Inference)**—never merge training-only heads/regularizers/losses into test forward pass.
3. Exact tensor shape annotations (`(B, N, D)`, `(r, d)`) mapped line-by-line to PyTorch operations.

## 5. Divergence Triage & Rival Explanations
When clean-room vs paper/repo results diverge, toggle **strictly 1 factor per run**:
- `[Reported]` vs `[Undocumented-Code-Detail]` (normalization timing, init scale, LR schedule, weight decay on bias/LayerNorm, CL classifier temperature).
- Compute `mean ± std` differences over >= 3 seeds under matched budget (`scientific-dl-experiment-rigor`) to separate variance from implementation bugs.
