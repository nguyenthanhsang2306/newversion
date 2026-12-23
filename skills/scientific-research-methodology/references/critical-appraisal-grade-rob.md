# Critical Appraisal, 10-Axis Evaluation & Evidence Grading

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`scientific-critical-thinking`).

## 1. Ten-Axis Method & Proposal Assessment Checklist

When evaluating any research method (user's own or prior work), never assign an arbitrary composite numerical score—audit and give verifiable concrete observations across all 10 axes:

| Axis | Key Critical Questions | Red-Flag Failure Mode |
|---|---|---|
| **1. Mathematical Correctness** | Are assumptions stated cleanly? Dimensions consistent? Gradients/bounds valid? Any silent division by zero / non-PSD covariance? | Valid on convex/orthogonal toy case only; breaks on real correlated features |
| **2. Novelty & Mechanism** | What specific mechanism changes compared to closest baselines? Is novelty verified against literature? | Rebranding standard regularization/projection without distinct behavior |
| **3. Technical Contribution** | Does insight generalize beyond one narrow dataset/architecture? | Gains vanish outside 1 toy benchmark |
| **4. Experimental Validity** | Are baselines fair, splits leak-free, validation separated from test, and ablations causal? | Tuning hyperparameters on test accuracy / oracle stopping |
| **5. Computational Complexity** | Asymptotic time & wall-clock FLOPs per step/inference relative to baselines? | Hidden $O(d^3)$ inversion or multi-forward cost omitted from comparison |
| **6. Memory Complexity** | Peak VRAM, activation memory, stored covariances/replay exemplars, scaling with $T$ tasks / $C$ classes? | Unbounded per-task memory growth violating fixed-budget claim |
| **7. Scalability** | Behavior at large feature dim $d$, 100+ classes, long task streams? | Matrix rank collapse or wall-clock explosion at scale |
| **8. Reproducibility** | Seeds, deterministic flags, code/config completeness, hyperparameter sensitivity? | Brittle LR spike sensitivity or undocumented code tricks |
| **9. Limitations** | Honest boundary conditions, failure regimes, negative tradeoffs (e.g., high stability hurting plasticity)? | Claiming universal improvement across all regimes |
| **10. Publication Readiness** | Are claims proportional to executed proof? Missing baselines/proofs explicitly listed? | Overclaiming SOTA or theorem scope unsupported by evidence |

## 2. GRADE & Risk-of-Bias Integrity Rules (Domain-General)

- **Outcome-Level Certainty (Never Paper-Score Sums):** Assess risk of bias per outcome across *selection/allocation*, *confounding*, *measurement/blinding*, *attrition/exclusions*, *selective reporting*, and *multiplicity*.
- **Qualitative Reasoning Only:** Never sum checklist ticks into an arbitrary quality number (`"Score = 7/10"`). State each defect's **location -> mechanism -> impact on conclusion -> concrete fix**.
- **Anti-Fallacy Scan:** Catch survivorship bias, post-hoc rationalization (HARKing), Goodhart's law, ecological fallacy, and base-rate neglect cleanly.
