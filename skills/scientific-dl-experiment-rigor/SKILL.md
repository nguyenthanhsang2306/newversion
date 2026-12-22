---
name: scientific-dl-experiment-rigor
description: >-
  Enforce scientific experiment rigor for PyTorch training pipelines, ablation
  studies, falsifiable pilot experiments, LLM LoRA post-training, GenAI/Flow
  Matching, and cloud GPU runs (Tesla T4, dual-GPU Kaggle, Colab). Use when
  designing controlled experiments, building training loops, running Karpathy
  sanity checks, debugging NaN/precision, or logging multi-seed runs. Do NOT use
  for MCU firmware, SystemVerilog RTL, or Git branch cleanup.
---

# Scientific DL & Cloud GPU Experiment Rigor

Run reproducible, leak-free PyTorch experiments and budget-matched pilots without confounders or cloud GPU bottlenecks.

## 6 Non-Negotiable Experiment Rules

1. **Predict & Set Falsification Thresholds First:** Before launching runs, log expected outcomes, rival explanations, a **meaningful improvement threshold**, and a **falsification rule** (e.g., if an RL selector loses its edge once replay memory and compute overhead match baselines, reject/revise the hypothesis).
2. **Pass Karpathy Sanity Checks First:** Verify initial loss matches theoretical chance (`~ ln(C)`), a `deepcopy` overfits 1 small batch (`16–32` samples) to `~0` loss / `100%` accuracy, and inputs/targets/`-100` SFT masks inspect cleanly.
3. **Touch Test Set Once:** Tune hyperparameters and early stopping strictly on Validation; score Test once with the best validation checkpoint.
4. **Budget-Matched Controls & 1-Variable Ablations:** Benchmark new mechanisms against **both `Random` AND a strong `Heuristic` baseline** holding **dataset, class/task split order, backbone, memory/replay budget, and compute/wall-clock cost** constant (`1` varied factor per ablation row).
5. **Complete Metric Logging & Error Bars:** Report primary accuracy/metric, task-specific degradation (e.g., forgetting), memory footprint, compute/wall-clock cost, and **3+ seed `mean ± std`** (`[42, 43, 44]`, or justify compute if heavy runs use 1 seed). For on-device/edge deployments, record post-quantization quality, latency, peak SRAM/PSRAM/Flash, and power draw—never impose multi-seed GPU training ceremonies on pure MCU peripheral bring-up checks.

Use [experiment-log-template.md](./references/experiment-log-template.md) for consistent per-branch `README.md` experiment logs.

## Cloud GPU & Framework Safeguards

| Scenario | Verified Pitfall | Required Fix |
| :--- | :--- | :--- |
| **Tesla T4 GPU** | No hardware `BF16` support (`bf16=True` fails or slows down) | Use `FP32` for tiny models (<= 0.5B) or `FP16` base + `FP32` LoRA adapter (`fp16=True`) |
| **Small-Image Dataloader** | Per-image CPU PIL transforms starve the GPU | Cache normalized tensor dataset in RAM; run vectorized augmentation on GPU |
| **Dual-GPU (`2xT4`)** | `DataParallel` sync overhead hurts small/medium nets | Run 2 independent experiments concurrently (`CUDA_VISIBLE_DEVICES=0` & `1`) with throttled logs |
| **SFT Loss Masking** | Computing CE loss over prompt/context wastes capacity | Mask non-target tokens with `-100` so loss applies strictly to target output |
| **Non-ASCII / Unicode ROUGE** | Default `rouge_score` strips non-`[a-z0-9]` diacritics | Pass an explicit whitespace/word-level tokenizer preserving full Unicode characters |
| **LoRA Merge Parity** | Adapter merge bugs alter inference behavior | Verify identical outputs before and after `merge_and_unload()` on test prompts |

See [kaggle-t4-and-pitfalls.md](./references/kaggle-t4-and-pitfalls.md) for full details and package conflict guards.

## Completion Checklist & Skill Coordination

- Sanity checks passed, NaN/Inf guards active, budget-matched `Random` + `Heuristic` baselines included, `mean ± std` + compute/memory table matches raw logs, and inference evaluated on >= 10 OOD samples.
- **Role Split:** Serve as Primary Skill for ML/DL/RL experimental validity; pair with `analytics-data-analysis` as Supporting Skill for EDA/plots (without relaxing baseline, leakage, or seed rules) and `academic-report-and-paper-writer` for final report/paper drafting.
