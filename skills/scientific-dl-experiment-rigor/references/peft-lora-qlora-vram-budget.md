# PEFT / LoRA / QLoRA Under Tight VRAM Budgets (T4 16 GB & Consumer GPUs)

Use this checklist alongside `scientific-dl-experiment-rigor` before running fine-tuning on constrained GPUs (e.g., Kaggle T4 16 GB, Colab T4 16 GB, RTX 3060 12 GB, 8 GB laptops).

## 1. Upfront Peak VRAM Accounting Formula

Always estimate memory **before** launching training (`Pre-GPU Readiness Gate`):

$$\text{VRAM}_{\text{peak}} \approx M_{\text{base}} + M_{\text{adapter}} + M_{\text{grad}} + M_{\text{opt}} + M_{\text{act}} + M_{\text{kv/workspace}}$$

Quick reference bytes per parameter (for $N$ total model parameters and $P$ trainable adapter parameters, typically $P \ll N$):
- **Base Weights $M_{\text{base}}$:** FP32 = $4N$ B; FP16/BF16 LoRA = $2N$ B; QLoRA 4-bit (`nf4` + double-quant metadata) $\approx 0.55N$ B (plus non-quantized embeddings / `lm_head` / LayerNorms left in FP16/FP32!).
- **Trainable Adapter Weights $M_{\text{adapter}}$:** $2P$ B (FP16/BF16) or $4P$ B (FP32 master copy).
- **Gradients $M_{\text{grad}}$:** $4P$ B (or $2P$ B), strictly on trainable parameters (verify frozen weights have `requires_grad=False`).
- **Optimizer States $M_{\text{opt}}$:** AdamW FP32 states ($m, v$) = $8P$ B (with AMP often $+4P$ FP32 master weights = $12P$ B total); `paged_adamw_8bit` $\approx 2P$ B with host-spill safety against temporary fragmentation spikes.
- **Activations $M_{\text{act}}$:** scales with $\text{batch\_size}_{\text{micro}} \times \text{seq\_len}^2$ (without FlashAttention / SDPA) or $\text{batch\_size}_{\text{micro}} \times \text{seq\_len} \times d_{\text{model}} \times L$ — **frequently dominates OOM errors** even when weights easily fit!
- **Workspace Overhead:** CUDA context + cuBLAS/bitsandbytes buffers (`~0.7–1.5 GB`).

**T4 (`16 GB`, Compute Capability `sm_75`, Turing) Hardware Rules:**
1. T4 lacks native hardware **BF16** MMA throughput (Ampere+ `sm_80+`). Native `bf16=True` either raises runtime/CUBLAS errors or silently emulates slowly. Use `fp16=True` (LoRA) OR `bnb_4bit_compute_dtype=torch.float16` (QLoRA on T4; verify stability against overflow on large logits!). Reserve `bf16=True` for A100/L4/H100/RTX 30xx/40xx+.
2. Keep `micro_batch_size` (`per_device_train_batch_size`) at `1` or `2` and match effective batch size via `gradient_accumulation_steps`.
3. Enable `gradient_checkpointing` cleanly + `model.enable_input_require_grads()` (critical when combining frozen base weights + gradient checkpointing, otherwise `loss.backward()` raises or drops LoRA gradients!).
4. Pin `max_seq_length` explicitly (never feed unclipped longest samples on step 50 that trigger sudden OOM).

## 2. LoRA / QLoRA Configuration Rigor & Anti-Patterns

- **Target Modules & Parameter Budget Parity:** Explicitly list `target_modules` (e.g., `["q_proj", "k_proj", "v_proj", "o_proj"]` or all linear layers) and log exact `trainable params / total params (%)`! When comparing baselines or methods (e.g. LoRA vs DoRA vs Continual Learning adapters), **match total trainable budget $P$ and compute** unless studying parameter efficiency explicitly.
- **Scaling Factor Awareness ($\alpha / r$):** Changing `lora_r` without documenting `lora_alpha` silently alters effective update magnitude $\frac{\alpha}{r} B A$. Report `(r, alpha, dropout, target_modules, quant_type)` together cleanly.
- **Loss Masking Audit (`-100` Check):** On SFT / instruction tuning, inspect a decoded training batch to verify prompt tokens are masked with `-100` in `labels` (unless full-text LM is explicitly intended) AND verify `tokenizer.pad_token_id != eos_token_id` truncation/attention mask sanity so the model does not fail to stop or ignore EOS!
- **Continual Learning / Multi-Task LoRA:** Keep task adapters, replay buffers, and normalization layers strictly isolated per protocol; verify `requires_grad` and frozen parameter checksums before and after Step 1 dry-run.

## 3. Reproducibility, Quantization Parity & Evaluation Pitfalls

1. **Quantized Eval vs Merge Precision:** Merging 4-bit QLoRA adapters directly into dequantized/requantized 4-bit base weights degrades accuracy (`bitsandbytes` warns against direct 4-bit `merge_and_unload`). For final merged inference checkpoints, merge LoRA (`FP16/BF16`) into the **clean FP16/BF16 base weights**, NOT onto a doubly-quantized weight matrix, OR keep separate base + adapter and state that eval ran unmerged in `4-bit + FP16 adapter`!
2. **Dry-Run Pre-GPU Checks (Minimum 2 Steps):**
   - Run 2 consecutive steps on tiny synthetic/real batch (CPU or single GPU).
   - Check finite loss, non-zero finite `.grad` ONLY on intended LoRA/head params, zero change on frozen base weights, and expected peak `torch.cuda.max_memory_allocated()` under 85% of VRAM limit (leaving headroom for validation/eval generation!).
3. **Evaluation Separation:** Never tune rank $r$, `learning_rate`, `max_steps`, or checkpoint selection on test accuracy or test perplexity — tune strictly on validation split, and separate multi-seed variance ($n \ge 3$ where compute permits; state `n=1, between-seed SD/CI unavailable` honestly if constrained by Kaggle quota).
