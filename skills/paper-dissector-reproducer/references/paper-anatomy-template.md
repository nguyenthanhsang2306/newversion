# Paper Anatomy & Rival Explanations Template

Structured template for deep technical dissection of a research paper and systematic investigation of reproduction gaps.

## 1. Identity & Verified Access Scope
- **Title / Authors / Year / Venue:** `<arXiv / NeurIPS / ICLR / CVPR>`
- **Official Links:** `<PDF URL>` · `<Official GitHub Repo>`
- **Verified Access:** `<Full PDF + Appendices read directly / Abstract + partial sections only>`

## 2. Motivation & Core Contribution
- **Problem Statement:** Exact input, output, and task formulation.
- **Bottleneck of Prior SOTA:** Why earlier approaches fail (speed, $O(d^3)$ cost, instability, VRAM).
- **Core Insight:** The single key idea in 2-3 sentences.
- **Contributions:** Separate theoretical, algorithmic, architectural, and empirical claims.

## 3. Cross-Paper Notation Harmonization Map

| Paper Symbol | Meaning & Tensor Shape | Canonical Course/Project Symbol | Conversion Rule |
| :--- | :--- | :--- | :--- |
| e.g., $t \in [0, 1]$ | $t=0$: data, $t=1$: noise | $t=0$: noise, $t=1$: data | Substitute $t \leftrightarrow 1-t$, negate velocity sign |

## 4. Equation-by-Equation & Code Mapping
For every core equation:
- Exact formula + validity assumptions / boundary conditions.
- Geometric and probabilistic intuition behind each term.
- Training algorithm vs. Inference/Sampling pseudocode (kept strictly distinct).
- Direct line-by-line mapping to PyTorch tensor operations.

## 5. Experimental Fairness & Rival Explanations
- **Evaluation setup:** Dataset, metric conversions (Error % vs Acc %), seed count, compute budget.
- **Baseline fairness audit:** Same backbone, augmentation pipeline, and compute budget?
- **Ablation dissection:** Which component drives the main gain vs. marginal noise?
- **Rival Explanations (When reproduction diverges from reported paper numbers):**
  - *Hypothesis 1 (Data / Stopping):* Subset size or early-stopping variance.
  - *Hypothesis 2 (Undocumented Code Detail):* Pre- vs post-normalization transform order, boundary clipping, Nesterov momentum, or LR milestones.
  - *Discriminating Test:* Toggle strictly 1 factor at a time to falsify or confirm each rival explanation.

## 6. Limitations & Feasible Student-GPU Research Gaps
- Author-stated limitations vs. unstated empirical/theoretical gaps.
- 2-3 concrete hypotheses testable on 1x-2x T4 GPUs with minimal code changes and clear metrics.
