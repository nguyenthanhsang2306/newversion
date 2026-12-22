---
name: sota-radar-researcher
description: >-
  Track, verify, and synthesize current State-of-the-Art (SOTA) models, LLM
  post-training and inference engines, FPGA/AI hardware accelerators, field
  overviews, and venue rankings (CORE, Scimago Q1, h5-index) via time-anchored
  searches. Use when researching SOTA trends, checking novelty vs closest
  competitors, evaluating publication viability, or comparing conference tiers. Do
  NOT use for reproducing one paper's code or debugging repositories.
---

# SOTA Radar & Venue Lookup

Synthesize citation-verified SOTA landscapes, closest-competitor comparisons, and publication viability without overclaiming novelty or promising venue tiers. Match the user's prompt language in responses; retain canonical English technical terms in parentheses when replying in non-English.

## Time-Anchored Search & Source Hierarchy

- **Anchor Queries to Present Time (Software/AI SOTA):** Always include current and prior calendar years from system metadata in SOTA web queries rather than relying on stale training priors.
- **Hardware & SDK Provenance Rule:** For hardware ICs, boards, or embedded frameworks (e.g., ESP-IDF / Xiaozhi), anchor searches by **exact IC part number, silicon/PCB revision, schematic, errata, and pinned repo commit or `idf_component.yml`**—an older official datasheet matching the exact part number outranks newer secondary summaries.
- **No Citation, No Claim:** Attach verified primary links and exact years to every rank (`CORE`, `h5-index`, `Scimago`), benchmark score, and parameter count. If a paper/repo link could not be opened or read in full, state `"not opened / snippet-only"` explicitly.

| Tier | Source Types | Used For | Verification Rule |
| :---: | :--- | :--- | :--- |
| **1** | `arXiv`, `OpenReview`, `IEEE`, `ACM`, official conference sites | Formulas, tables, reviewer rubrics | Check latest revision (`v2`/`v3`) or camera-ready |
| **2** | Official GitHub repos, Hugging Face cards, framework docs | Real hyperparameters, API specs, hardware flags | Cross-check tags/commits vs. published paper |
| **3** | CORE Portal, Google Scholar `h5-index`, Scimago `Q1–Q4` | Venue prestige, deadlines, acceptance rates | Always record the exact year of each statistic |
| **4** | Authoritative technical blogs & university lectures | Intuition and visual walkthroughs | Re-verify technical formulas against Tier 1 |

## 3-Step Research Viability Chain

When asked *"has anyone done this yet, what can I still do, or does this target A\* / Q1?"*:
1. **Closest Competitors & Formulation Split:** Disambiguate adjacent problem formulations immediately (e.g., *RL as a meta-controller/replay selector for Continual Learning* vs. *Continual RL of a control agent*) and build a competitor table listing **dataset, class/task split order, backbone, memory/replay budget, compute/wall-clock cost, and error bars**.
2. **Gap & Confounder Audit (No Novelty Hype):** Identify which baselines lacked equal compute/memory controls or tested narrow setups. **Never** promise `A*` or `Q1` acceptance, and **never** assert novelty merely because your search found no matching paper.
3. **Falsifiable Pilot Handoff:** Formulate a concrete testable hypothesis (handoff to `scientific-dl-experiment-rigor` for `Random` + `Heuristic` baselines, pre-registered thresholds, and falsification criteria).

## Hardware & Student-Scale Viability Lens

Evaluate directions across Roofline efficiency, quantization/FPGA readiness (`INT8`/`INT4`/`FP8`), LLM post-training (`LoRA`/`RLVR`/`GRPO`), inference systems (`vLLM`, `TensorRT-LLM`), and Physical AI, separating `64xH100` frontier baselines from student-scale `1x–2x T4` / educational FPGA pilots.

## Output Checklist

Include an explicit **Search Coverage & Evidence Limitations** block ([source-verification-rubric.md](./references/source-verification-rubric.md)) naming verified links, unopened/snippet-only items, and exact statistical bounds.
