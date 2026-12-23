# Referee Evaluation Dimensions & Claim-Evidence Audit Matrix

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`peer-review`) and `Orchestra-Research/AI-Research-SKILLs` (`rigor-reviewer` ARA Seal Level 2), preserving V4.1 conference rubric criteria.

## 1. Claim-to-Evidence Traceability Audit

Build this mapping table before summarizing strengths/weaknesses:

| Claim ID | Exact Claim Location (`Abs/Intro/Sec`) | Claim Scope & Strength | Cited Backing (`Thm / Fig / Table`) | Audit Verdict | Gap / Risk |
|---|---|---|---|---|---|
| `C1` | e.g. Abstract L4 | *"Outperforms SOTA with zero forgetting"* | Table 2 (`CIFAR-100`) | **Overclaimed** | Missing replay/param-matched baseline; forgetting > 0 on split B (`2.4%`) |

## 2. Six Epistemic & Peer-Review Dimensions

| Dimension | Core Evaluation Checks | Major Weakness Examples |
|---|---|---|
| **1. Soundness & Proofs** | Assumptions explicit & realistic? Bounds/gradients error-free? Baselines share backbone, split, compute, memory? | Proof assumes full-rank impossible covariance; tuning hyperparameters on test |
| **2. Claim Scope Calibration** | Does prose match evidence **precisely**—neither overclaiming nor hiding caveats? | *"Guarantees zero forgetting"* supported only by 1 seed on 1 small dataset |
| **3. Methodological & Statistical Rigor** | Ablations isolate causal contribution? Multi-seed `mean ± std`, CIs, variance reported? | Removing proposed module yields identical score within 1 std; single seed |
| **4. Exploration & Failure Integrity** | Negative results, failure regimes, runtime/VRAM bottlenecks, and Limitations reported candidly? | Missing Limitations; cherry-picked qualitative examples |
| **5. Novelty & Attribution** | Clear mechanistic delta from closest competitors? Prior art cited accurately & fairly? | Mischaracterizing prior work; missing recent direct baselines |
| **6. Presentation & Reproducibility** | Undefined notation, unreadable tiny figure text, missing seeds/LR/hyperparameters/data splits? | Cannot implement Algorithm 1 without guessing tensor shapes or normalization |

## 3. Severity Taxonomy (Qualitative — Never Checklist Score Sums)
- **Blocking / Major Issue:** Breaks soundness, fairness, validity, or core claim; must be resolved via proof fix, controlled run, or scope reduction.
- **Minor Issue:** Clarifies exposition, notation, plots, or missing hyperparameter metadata without invalidating central findings.
- **Verification Question:** Specific check for author response whose answer determines whether concern is Minor or Major.
- Keep **Reviewer Notes** strictly factual: cite page/section/table/line numbers and propose concrete remediations rather than vague criticism.
