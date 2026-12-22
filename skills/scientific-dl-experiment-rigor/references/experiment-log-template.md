# Reproducible DL Experiment Log Template

Copy into any experiment branch `README.md` to enforce scientific rigor from setup through error analysis.

## 1. Data, Controls & Reproducibility Specification
- **Source dataset & split order:** `<name / fixed class or task ordering>`
- **Subset & Backbone Lock:** `<classes, samples/class, val_ratio, fixed subset_seed, shared backbone>`
- **Matched Resource Budget:** `<memory/replay buffer size, wall-clock/FLOPs cap held constant across Random, Heuristic, and Proposed>`
- **Preprocessing & Augmentation:** `<train transforms only; zero augmentation on val/test>`
- **Seeds:** `<e.g., [42, 43, 44] for light runs; [42] with compute justification for heavy runs>`

## 2. Pre-Run Predictions, Threshold & Falsification Condition
*(Fill columns 1–3 BEFORE running training)*
- **Minimum meaningful gain & falsification rule:** `<e.g., reject hypothesis if accuracy/forgetting gain disappears once replay memory and wall-clock time match Random and Heuristic baselines>`

| Experiment | Expected Result | Theoretical Rationale / Rival Hypothesis | Actual Result | Root Cause of Discrepancy |
| :--- | :--- | :--- | :--- | :--- |
| Baseline (`Random`) | | | | |
| Baseline (`Heuristic`) | | | | |
| Proposed / Ablation 1 | | | | |

## 3. Pre-Training Sanity Checklist
- [ ] Initial cross-entropy loss verified at `~ ln(num_classes)`.
- [ ] Single-batch overfit (16–32 samples) reaches `loss ~ 0` and `acc ~ 100%`.
- [ ] Inspected decoded batch inputs/labels (or `-100` SFT mask boundaries) directly.
- [ ] Verified `model.train()` / `model.eval()`, `optimizer.zero_grad()`, and NaN/Inf early bailout.

## 4. Quantitative Results (`mean ± std`, Budget & Degradation)

| Configuration / Model | Backbone & Memory Budget | Val / Test Accuracy | Forgetting / Secondary Metric | Stop Step | Wall-Clock Time & Peak VRAM |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Random` Baseline | | | | | |
| `Heuristic` Baseline | | | | | |
| Proposed Method | | | | | |

## 5. Out-of-Distribution Inference & Qualitative Error Analysis
- **External test samples:** `<minimum 10 real/unseen samples>`
- **Measured inference latency:** `<ms/sample or tokens/s on device X>`
- **Manual failure categories:** `<hallucination, repetition, occlusion sensitivity, small-object misses, concrete examples>`

## 6. Open Questions & Self-Check Answers
- Record anomalies seen in loss/LR curves and answer core conceptual questions in your own words.
