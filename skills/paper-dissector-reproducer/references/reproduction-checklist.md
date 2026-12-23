# Clean-Room Paper Reproduction Checklist (V5)

3-phase protocol ensuring faithful baseline reproduction without hidden data leakage or silent code shortcuts.

## Phase 1: Reference Baseline Verification (Static Inspection Default; No Auto-Run External Code)
- [ ] Pin repository commit SHA, Python, PyTorch, `timm`/`transformers`/`peft`, and CUDA versions; inspect external dependency/setup scripts statically BEFORE any execution (never auto-run unreviewed external repo scripts).
- [ ] Execute author code ONLY when explicitly authorized inside an isolated environment with secrets excluded and resource caps set (`NOT TESTED` otherwise); log compatibility patches in `PATCH_NOTES.md`.
- [ ] Lock dataloader to canonical `subset_seed`, `class_order_seed`, and `val_ratio` (never tune on official test split!).
- [ ] Audit Training vs Inference path separation (e.g., verify test inference does **not** peek at task IDs in Class-Incremental Learning `CIL`).

## Phase 2: Clean-Room Build & Undocumented Hyperparameter Log
- [ ] Implement equations cleanly from paper + appendix *before* copying author scripts line-by-line.
- [ ] Document every missing/ambiguous item found in official repo configs vs paper prose:
  - Preprocessing order, padding fill values, batch size per GPU vs gradient accumulation.
  - Optimizer settings (momentum/Nesterov, cosine warmup epochs, bias/LN weight-decay exclusion).
  - PEFT/CL internals (`LoRA` scaling `alpha/r`, `AdaptFormer` bottleneck placement/init, Fisher EMA/damping factor, classifier cosine scaling).

## Phase 3: Parity, Controlled Ablations & Out-of-Distribution Probes
- [ ] **Input & Gradient Parity:** Verify identical batch shapes, transformed sample hashes/visuals, and step-1 forward/backward loss values under matched initialization/seed.
- [ ] **3-Row Benchmark Ledger (`mean ± std` >= 3 seeds; mark unrun paths `NOT TESTED`):**
  1. Original paper reported figure (explicitly disclose full-set / multi-GPU protocol deltas).
  2. Authorized isolated official-code run under standardized seed/compute budget (or `NOT TESTED` if unrun/unauthorized).
  3. Clean-room implementation on identical split/budget.
- [ ] **Single-Variable Sensitivity & Failure Audit:** Vary the main novel parameter while holding everything else fixed; log failure examples and peak VRAM/throughput.
