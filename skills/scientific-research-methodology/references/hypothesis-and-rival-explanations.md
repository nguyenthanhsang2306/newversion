# Hypothesis Generation, Rival Explanations & Falsification Design

Adapted under MIT license from `K-Dense-AI/scientific-agent-skills` (`hypothesis-generation`).

## 1. Epistemic Object Separation

| Object | Definition | Common Failure to Block |
|---|---|---|
| **Observation** | Empirical measurement or documented artifact with provenance/uncertainty | Smuggling causal interpretation inside raw observation phrasing |
| **Hypothesis ($H_1$)** | Falsifiable mechanistic or relational proposition | Treating an unverified mechanism as established fact |
| **Rival Explanation ($H_{\text{rival}}$)** | Non-target account predicting the *same* initial observation (e.g., data leakage, capacity gain, seed luck, confounders, optimizer artifact) | Building only a strawman baseline (`weak SGD vs tuned Proposed`) |
| **Negative Control** | Intervention or perturbation where target mechanism should yield null effect | Passing sanity check only when target condition improves |
| **Falsification Criterion** | Quantitative pre-registered threshold that rejects $H_1$ cleanly | Moving goalposts post hoc after observing test numbers |

## 2. Constructing Discriminating Experiments (Chamberlin's Multiple Working Hypotheses)

For any observed performance gain or anomaly:
1. Write **Mechanistic Hypothesis $H_1$** + exact condition under which it applies.
2. Write at least **2 Plausible Rivals** ($H_{\text{confound}}$, $H_{\text{capacity/compute}}$, $H_{\text{leakage}}$).
3. Design a **Crucial Test** ($T_{\text{disc}}$) where $H_1$ predicts Outcome $A$ and $H_{\text{rival}}$ predicts Outcome $B \neq A$ (with equal compute, parameters, and augmentation across arms).
4. Record **Falsification Rule** *before* touching held-out data or launching multi-GPU sweeps (e.g., define minimum practically meaningful effect $\Delta_{\min}$ and test via confidence/equivalence interval across adequately powered replicates—notice exact two-sided Wilcoxon over only `5` pairs has minimum reachable $p = 2/2^5 = 0.0625$, so non-rejection must be reported honestly as **`INCONCLUSIVE` / underpowered**, never proof that a gain disappeared!).

## 3. Research Proposal & Roadmap Structure

1. **Problem & Verified Gap:** Quantify limitation of SOTA cleanly without claiming unmatched *first-ever* novelty unless verified.
2. **Core Method & Theoretical Intuition:** Assumptions + complexity bounds + failure modes.
3. **Research Questions (`RQ1..RQn`) & Milestones:** Each `RQ` maps 1:1 to a controlled benchmark, ablation matrix, and explicit **Go/No-Go falsification gate** before scaling compute.
4. **Risk Mitigation Matrix:** Identify highest-risk mathematical, empirical, and compute failure modes + cheap `<= 1 GPU` diagnostic probes upfront.
