# Paper Reproduction Checklist

3-phase workflow ensuring clean-room fidelity and transparent comparison against an author's reference code.

## Phase 1: Official Repository Baseline
- [ ] Pin Python, PyTorch, CUDA versions and verify the original README command.
- [ ] Log every compatibility fix in `PATCH_NOTES.md` (e.g., replacing deprecated `torch.autograd.Variable`, switching `loss.data[0]` to `loss.item()`, adapting data paths, adding validation early stopping).
- [ ] Lock the author's dataloader to your exact `subset_seed` and `val_ratio` for apples-to-apples comparison.

## Phase 2: Clean-Room Implementation & Undocumented Details Log
- [ ] Implement the core method purely from the paper's equations/prose before inspecting the reference implementation.
- [ ] Log every detail omitted or ambiguous in the paper:
  - *Transform ordering:* Applied before or after `ToTensor()` / `Normalize()`?
  - *Fill / boundary handling:* Zero-fill before normalization (black) vs. zero-fill after normalization (dataset mean)? Allowed to extend past image borders (`clamp`) or forced inside?
  - *Hidden hyperparameters:* Weight initialization, Nesterov flag, weight decay, EMA decay, gradient clipping, LR milestones.

## Phase 3: Parity Checks, Ablation & OOD Inference
- [ ] **Visual / Numerical Parity:** Plot a 16-sample side-by-side grid (author repo vs. clean-room) under identical seeds.
- [ ] **3-Benchmark Comparison Table (`mean ± std` over >= 3 seeds):**
  1. Original paper reported number (full dataset -- explicitly note protocol differences).
  2. Author repo run on standardized subset & stopping rule.
  3. Clean-room implementation on identical subset & seeds.
- [ ] **Single-Variable Ablation:** Sweep the method's primary hyperparameter (e.g., patch size, rank, noise scale) after logging pre-run predictions.
- [ ] **Out-of-Distribution Probe:** Evaluate qualitative and latency behavior on external real-world samples (e.g., occluded inputs).
