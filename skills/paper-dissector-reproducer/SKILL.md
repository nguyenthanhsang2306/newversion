---
name: paper-dissector-reproducer
description: >-
  Dissect arXiv and conference research papers equation-by-equation, build
  cross-paper math notation maps, uncover undocumented repository details, and
  reproduce baselines on student GPUs using falsification and rival explanations.
  Use when reading, translating, or re-implementing a scientific paper against
  official code. Do NOT use for broad multi-paper field surveys, academic venue
  rankings, or drafting final reports.
---

# Paper Dissector & Reproducer

Reverse-engineer scientific papers down to individual equations, expose implementation details omitted from prose, and validate clean-room re-implementations against official repositories. Match the user's prompt language in responses; retain canonical English technical terms in parentheses when replying in non-English.

## Source Honesty, Convention Lock & Guided Check

1. **Verified Links & Explicit Scope:** Provide directly checked primary links (`arXiv` / official repo / course URL) or state explicitly `"not opened / snippet-only"`—**never** fabricate URLs, page numbers, equation numbers, or experimental figures.
2. **Harmonize Conflicting Conventions Upfront:** Lock time/sign directions explicitly before deriving equations (e.g., Flow Matching $t=0$ noise $\to t=1$ data vs. DDPM $t=0$ data $\to t=T$ noise; Test Error % = `100 - Accuracy %`).
3. **Self-Check Exercise on Walkthroughs:** When guiding a learner through a paper's core equations, include a tiny self-checkable numerical/tensor exercise (with verifiable check rules when requested) so intuition is tested directly.

## Clean-Room Reproduction & Fairness Protocol

| Phase | Action | Verification Output |
| :--- | :--- | :--- |
| **1. Official Repo Baseline** | Patch legacy APIs; lock exact `subset_seed`, class/task split order, backbone, memory budget, and early stopping (plus firmware/SDK commit, board revision, resolution & background load for edge-system papers) | `PATCH_NOTES.md` documenting every compatibility edit |
| **2. Clean-Room Build** | Implement directly from paper Method section *before* peeking at author code | List of **Undocumented Details** (normalization order, boundary clamp, optimizer flags) |
| **3. Fairness & Parity Check** | Compare under matched **dataset, class split order, backbone, memory/replay budget, compute/wall-clock cost, and 3-seed `mean ± std`** | 3-way table (`Paper` vs `Official Repo` vs `Clean-Room`) + 1-variable ablation |
| **4. Rival Explanations** | When numbers diverge, formulate >= 2 competing hypotheses and run discriminating probes | Eliminated hypotheses (e.g., subset scale vs LR schedule vs augmentation order) |

Consult [paper-anatomy-template.md](./references/paper-anatomy-template.md) for deep section-by-section dissection and [reproduction-checklist.md](./references/reproduction-checklist.md) during implementation.

## Student-Scale Research Gaps

Propose follow-up experiments grounded strictly in weak assumptions, missing ablations, or compute/memory confounders exposed by the paper itself — scoped for `1x–2x` consumer or cloud T4 GPUs with explicit `Random` + `Heuristic` baselines and falsification criteria.
