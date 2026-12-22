# Cloud GPU, LLM Post-Training & RL Field Pitfalls

Battle-tested engineering fixes for resource-constrained PyTorch runs on Kaggle/Colab GPUs.

## 1. Cloud GPU Throughput & Stability (T4 / Dual-T4 / Colab)
1. **No Hardware BF16 on Tesla T4:** Use `FP32` when small models fit comfortably (e.g., `0.5B` with gradient checkpointing), or load base weights in `FP16` with `FP32` LoRA adapters and `fp16=True` in `Trainer`. Never force `bf16=True` on Turing GPUs.
2. **Eliminate CPU PIL Dataloader Bottlenecks:** On small-image datasets (`32x32` or `64x64`), per-sample PIL transforms inside `DataLoader` starve the GPU. Load dataset tensors into RAM once (`RAMTensorDataset`), move batches to CUDA, and execute mathematically identical vectorized crop/flip augmentations on GPU.
3. **Parallelize Independent Runs Across Dual T4s:** Launch distinct configs on `CUDA_VISIBLE_DEVICES=0` and `CUDA_VISIBLE_DEVICES=1` instead of wasting bandwidth on `DataParallel`; redirect worker-1 logs to file and throttle `tqdm` heartbeat updates to avoid notebook UI freezes.
4. **Deferred Checkpointing & Dependency Pinning:** Save only best/final checkpoints on fast multi-second epochs to minimize disk stalls; pin known-conflicting libraries (e.g., `torchao` vs `transformers`/`peft`) before long runs.

---

## 2. LLM Post-Training & Sequence Evaluation Traps
1. **Strict Target-Only Loss Masking (`-100`):** In instruction/summarization SFT (`prompt + input_doc + target`), assign label `-100` to all prompt and input document tokens. Computing loss over input tokens wastes adapter capacity memorizing source passages.
2. **Unicode / Diacritic Loss in `rouge_score`:** The default regex tokenizer inside `rouge_score` strips every non-ASCII character outside `a-z0-9`, silently mangling non-English languages (such as Vietnamese). Always pass a whitespace/syllable tokenizer or language-aware splitter to `RougeScorer`.
3. **Post-Merge Equivalence Verification:** Run identical greedy-decoding prompts before and after `model.merge_and_unload()` to confirm outputs and latency behave as expected.

---

## 3. RL Simulation & Control Stability Guardrails
1. **Separate Randomized Plant Parameters from Controller Compensation:** Keep physical simulation randomization (`deadband_range`, `km_scale_range`, `latency_steps_range`) strictly isolated from firmware compensation constants.
2. **Smooth Friction & Long Evaluation Horizons:** Avoid harsh discontinuous static-kinetic friction jumps that induce artificial high-frequency chatter; evaluate policies over 2,000–3,000+ steps (10–30 s) to uncover slow position drift and static angle bias.
