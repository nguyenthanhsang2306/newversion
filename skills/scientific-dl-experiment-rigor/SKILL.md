---
name: scientific-dl-experiment-rigor
description: Use as primary when designing or auditing PyTorch/DL/Continual Learning experiments (forgetting/BWT/FWT/plasticity, multi-seed stats, leakage checks, LoRA/PEFT, GPU dry-runs), including vision datasets. Not for active crash debugging or standalone OpenCV ops.
---

# Scientific Machine Learning & Continual Learning Rigor (V5)

Turn ML/DL/Continual Learning codebases into reproducible, leak-free, fair, statistically grounded experiments **before** burning GPU quota.

**Sibling Boundaries:**
- Pre-code experimental theory/hypothesis/statistical power design -> `scientific-research-methodology`.
- OpenCV image ops, spatial/video leakage, detection/seg metrics -> `computer-vision-workflow`.
- Offline vector plots and diagrams -> `scientific-visualization`.

## Non-Negotiable Safety & Rigor Rules

1. **Zero GPU Launch Without Gate Approval:** Do NOT auto-launch long GPU training runs or download heavyweight weights unless explicitly requested. Pass the **Pre-GPU Readiness Gate** first. Route active runtime exceptions, crashes, or regressions to `plan-first-debugger` (`CP-03`).
2. **Never Tune on Test or Oracle Checkpoints:** Select hyperparameters, LR schedules, early stopping, and thresholds strictly on held-out validation splits—never on test accuracy or test confusion matrices.
3. **Never Fabricate Runs or Round Cherry-Picked Seeds:** Report raw result + `between-seed SD/CI unavailable` when $n=1$; for $n \ge 2$, report exact sample SD (`ddof=1`), 95% CI, estimator/paired design, and individual seed numbers alongside separate val vs test.
4. **Separate Oracle vs Deployable & Tag Evidence Provenance:** Keep Oracle diagnostics (e.g., `TIL` task-ID oracle, joint-training upper bound, oracle thresholds) strictly separate from deployable methods (`CIL` unified head, val-selected thresholds). Tag every reported figure `[Measured]`, `[Simulated]`, or `[Estimated]`.

## Workflow

### Step 1: Pre-GPU Readiness & Leakage Gate (Mandatory)
Before proposing or launching any GPU run, audit:
1. **Syntax & Integrity:** Parse Python/Jupyter notebooks cleanly (JSON/AST syntax, determinism `set_seed`, checkpoint save/resume parity, no NaN/Inf silently masked).
2. **Data Leakage & Split Isolation:** Fit scalers, tokenizers, PCA, augmentations, and exemplar buffers strictly on `train` splits; verify sample and relevant group/patient/video isolation between train/val/test (require class-disjoint splits only on explicit unseen-class protocols; keep Class-IL task partitions documented separately).
3. **Configuration-Aware Sanity, Trainable Consistency & Budget Checks:** Verify `expected_trainable` ↔ `requires_grad` ↔ optimizer `param_groups` ↔ finite gradients ↔ frozen parameter immutability across frozen/trainable backbones, Adapter, AdaptFormer, LoRA, prompt tuning, trainable/expanding heads, and task-active/inactive modules. Apply init-loss and 1-batch overfit checks **conditionally** by model/loss configuration (see [continual-learning-evaluation.md](./references/continual-learning-evaluation.md)), inspect batch tensors/`-100` SFT masks and `train()`/`eval()` parity, estimate **peak VRAM** and warmup-excluded latency protocol, and run a **>= 2 consecutive-step deterministic CPU/single-GPU dry-run**.

### Step 2: Fair Baselines & Continual Learning Protocol
Compare models under **strictly matched** backbone, pretrained weights, class order, input transforms, optimizer budget, and replay/parameter/prompt budgets (`LoRA`, `AdaptFormer`, replay buffer $M$):
- **Conditional Baseline Gate:** Include explicit `Random` + simple `Heuristic` baselines alongside SOTA competitors **whenever** designing replay/exemplar selection, pruning, scheduling, active learning, or RL exploration policies (when `proposed` matches `Random` at equal budget, reject complexity).
- **Continual Learning Full Metric Suite:** Track and report **both forgetting AND plasticity** per [continual-learning-evaluation.md](./references/continual-learning-evaluation.md): Average Accuracy ($A_T$, $\bar{A}$), Final/Last Accuracy, Average Forgetting ($F_T$), Backward Transfer ($\text{BWT}$), Forward Transfer ($\text{FWT}$), representation/feature drift, class-wise breakdown, and memory/FLOP footprint.

### Step 3: Multi-Seed Statistical Analysis & T4/Colab Pitfalls
Apply [experiment-log-template.md](./references/experiment-log-template.md) and [kaggle-t4-and-pitfalls.md](./references/kaggle-t4-and-pitfalls.md); for PEFT/LoRA/QLoRA peak VRAM budgeting on constrained GPUs (e.g., T4 16 GB), see [peft-lora-qlora-vram-budget.md](./references/peft-lora-qlora-vram-budget.md):
- Report `mean ± std` + paired statistical CI across `>= 3` seeds cleanly (state `ddof=1`, independent unit, and all raw seeds; if compute limits allow only `n=1` large run, report raw metric and label `between-seed SD/CI unavailable`), catching T4 `FP16` vs `BF16` crashes cleanly while routing unexpected runtime crashes to `plan-first-debugger`.
