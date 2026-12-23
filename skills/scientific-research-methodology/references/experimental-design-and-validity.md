# Experimental Design, Ablation Strategy & Statistical Validity

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`experimental-design`, `statistical-power`, `statistical-analysis`).

## 1. Core Design Pillars (Pre-Data Lock)

1. **Independent Sampling Unit vs Pseudoreplication:** Identify the true independent replicate (`random seed`, `subject`, `task ordering`, `site`). Never treat correlated frame/token/patch predictions inside one run as independent $n$ when computing p-values or confidence intervals.
2. **Baseline Fairness Contract:** Lock backbone architecture, pretrained weights, image/token preprocessing, optimizer budget, replay memory/prompt tokens, and stopping rule identically across baselines and proposed method. Disclose any unavoidable difference (e.g., extra adapter parameters) alongside both parameter-matched and compute-matched controls.
3. **Randomization, Blocking & Order Control:** In Continual Learning, evaluate across multiple shuffled task sequences or standard published class orders to cancel order luck. Block nuisances (`hardware node`, `batch`, `day`) cleanly before randomizing treatments.
4. **Single-Variable Ablation Matrix:** Test removing or substituting **one component at a time** (keeping seeds & LR schedule locked, or tuning LR cleanly on validation only if component alters gradient norms—never tune on test!). Measure full $2 \times 2$ factorial interaction relative to zero-component baseline $Y_0$ via $I = Y_{AB} - Y_A - Y_B + Y_0$ (declaring scale and paired uncertainty across matched seeds/compute).
5. **Sensitivity & Robustness Sweeps:** Vary key hyperparameters (`rank r`, `lambda`, `buffer M`, `noise level`), distribution shift, and sample budget cleanly rather than reporting one lucky point.

## 2. Statistical Power & Multi-Seed Planning

- **Pre-Specify Estimator & Multiplicity Family:** State exact primary endpoint (`Average Accuracy`, `Forgetting`, `F1`, effect difference) and adjust if screening dozens of datasets/hypotheses (`Holm-Bonferroni` / `FDR`). Never switch tests post hoc from $p$-values.
- **Sample / Seed Sizing:** Under `3–5` seeds, confidence intervals and nonparametric power are wide—report **all** seeds raw alongside `mean ± std` and **paired** per-seed differences (`Method - Baseline` paired Wilcoxon/t-CI with assumption/outlier sensitivity checks). Never interpret a non-significant $p$-value using post-hoc "observed power."
- **Separation of Exploratory vs Confirmatory:** Label post-hoc error-analysis discoveries **exploratory**; confirm on fresh held-out splits/seeds before presenting them as confirmatory evidence.
