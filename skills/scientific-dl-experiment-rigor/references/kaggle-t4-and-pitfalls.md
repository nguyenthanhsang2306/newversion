# Cloud GPU, LLM Post-Training & RL Field Pitfalls (V5)

Battle-tested engineering fixes for resource-constrained PyTorch runs on Kaggle/Colab GPUs (`T4 / P100 / L4 / A100`).

## 1. Cloud GPU Throughput & Stability
1. **No Hardware BF16 on Tesla T4 (SM 7.5):** Use `FP32` when small adapters/models fit cleanly, or `FP16` base weights with `FP32` LoRA/AdaptFormer modules and `GradScaler` (`fp16=True`); never force `bf16=True` on Turing T4 GPUs.
2. **Eliminate CPU PIL DataLoader Bottlenecks:** On small vision datasets (`CIFAR/TinyImageNet`), preloading decoded uint8 tensors to RAM (`RAMTensorDataset`) and executing vectorized crop/flip transforms on GPU eliminates PCIe/worker starvation. Keep augmentation RNG independent across workers if multi-worker enabled.
3. **Dual-T4 Independent Config Runs:** Run distinct seeds/configs on `CUDA_VISIBLE_DEVICES=0` and `1` in parallel rather than `DataParallel`; throttle `tqdm` logging so Kaggle/Colab notebooks stay responsive.
4. **Deferred Checkpointing:** Save lightweight adapter checkpoints (`best_val`, `last`) separately from frozen backbones to stay within Kaggle disk limits.

## 2. LLM Post-Training & Knowledge Distillation Traps
1. **Target-Only Loss Masking (`-100`):** In SFT/instruction tuning, mask prompt and context tokens to `-100` so adapters optimize solely on assistant/target outputs.
2. **Multilingual / Vietnamese Evaluation Bug (`rouge_score`):** Default ASCII regexes strip diacritics (`ă, ê, ơ, ư, đ`). Pass a custom syllable/whitespace tokenizer or UTF-8 preserving scorer.
3. **Post-Merge Equivalence Verification:** Run identical greedy-decoding prompts before and after `LoRA` `merge_and_unload()` (or quantization export) to verify logits/outputs agree within expected numeric precision.

## 3. RL Simulation & Control Guardrails
1. **Separate Plant Randomization from Controller Compensation:** Keep randomized plant physics (`deadband_range`, `latency_steps`) strictly decoupled from controller firmware constants.
2. **Smooth Friction & Long Evaluation Horizons:** Evaluate policies over long trajectories (`2,000-3,000+` steps) to catch low-frequency drift and steady-state error masked by short rollouts.
