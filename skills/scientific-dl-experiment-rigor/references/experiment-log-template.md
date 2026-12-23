# Reproducible DL Experiment Log Template (V5)

Copy into any experiment branch `README.md` to enforce scientific rigor from setup through statistical error analysis.

## 1. Data, Controls & Reproducibility Specification
- **Source dataset, split & class order:** `<dataset / fixed class ordering seed>`
- **Backbone & Pretrain Lock:** `<exact timm/hf checkpoint + frozen vs trainable layers>`
- **Matched Resource Budget:** `<buffer M / prompt-adapter params / GPU steps held identical across Random, Heuristic, and Proposed>`
- **Preprocessing & Leakage Boundary:** `<fit stats on train only; val/test deterministic eval transforms>`
- **Seeds & Uncertainty Convention:** `<min 3 seeds e.g. [42, 43, 44] for tabular/CIL ViT; for n=2 report both raw seeds + sample SD (ddof=1) without relying on narrow CIs; for n=1 record raw run and mark 'between-seed SD/CI unavailable'>`

## 2. Pre-Run Predictions & Falsification Condition
*(Complete Columns 1-3 BEFORE running training — never tune on test accuracy)*

| Experiment | Expected Direction / Bounds | Mechanistic / Rival Hypothesis | Actual `mean ± std` (Test on Locked Val Choice) | Root Cause of Delta |
|---|---|---|---|---|
| `Random` Baseline | | | | |
| `Heuristic` Baseline | | | | |
| Proposed Method | | | | |

## 3. Pre-GPU Sanity Checklist
- [ ] Python AST & `.ipynb` JSON valid; config hashes logged; deterministic seeds set.
- [ ] Peak VRAM & 2-step dry-run passed; `expected_trainable` ↔ `requires_grad` ↔ optimizer `param_groups` ↔ finite gradients ↔ frozen immutability verified (including head/PEFT/task-module scope); init-loss & 1-batch overfit checked **conditionally** per loss/model config (`continual-learning-evaluation.md` §3.2); checkpoint save/resume parity verified.
- [ ] Oracle diagnostics separated from deployable results; every metric tagged `[Measured]`, `[Simulated]`, or `[Estimated]` with GPU budget recorded.
- [ ] Decoded inputs/labels (`-100` SFT masks verified); `train()/eval()` & NaN guards verified.

## 4. Quantitative & Statistical Table (`mean ± std` (`ddof=1`), 95% CI, Paired Design & Raw Seeds)

| Method / Ablation | Protocol (`Oracle`/`Deployable`) | Provenance (`[Measured]`/`[Simulated]`/`[Estimated]`) | Raw Seeds | Trainable Params & Stored Bytes | Avg Acc ($A_T$ / $\bar{A}$) | Forgetting ($F_T$) / BWT | FWT (or `UNAVAILABLE: reason`) | Diagonal Acc ($\bar{R}_{\text{diag}}$) & Gain ($\Delta_{\text{learn}}$) | Paired $\Delta$ vs Baseline (p / CI) | Peak VRAM & Time |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | | | | | | | | | — | |
| Proposed | | | | | | | | | | |

## 5. Error Analysis & Qualitative Checks
- Inspect >= 10 errors per regime (confounded classes, distribution shift, extreme length/occlusion) plus calibrated latency (`ms/sample`).
