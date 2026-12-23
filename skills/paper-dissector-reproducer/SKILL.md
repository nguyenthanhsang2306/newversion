---
name: paper-dissector-reproducer
description: Use when dissecting a published paper equation-by-equation, mapping notation, inspecting appendices/repos for missing hyperparameters, or planning baseline reproduction. Not for refereeing an unpublished draft or multi-paper systematic reviews.
---

# Paper Dissector & Clean-Room Reproducer (V5)

Turn published papers (PDF/LaTeX/arXiv + optional official codebases) into crystal-clear mathematical breakdowns, notation maps, appendix-audited reproduction specs, and clean-room PyTorch parity checks.

**Sibling Boundaries:**
- Broad topic search / PRISMA survey -> `sota-radar-researcher`.
- Confidential formal manuscript review -> `academic-peer-review`.
- Authoring your own `.tex` paper -> `latex-paper-workflow`.

## Epistemic Lock Rules (ARA-Distilled)

1. **Read Paper + Appendices Before Judging:** Always inspect every section, **including Appendices and official repo configs**, before assuming any hyperparameter, normalization, or training schedule is missing.
2. **Evidence Lock & Verbatim Capture:** Transcribe exact source captions (`Table 2`, `Eq. 7`) and exact unrounded metrics before summarizing. Never present a filtered subset as the complete source table.
3. **Explicit `[Reported]` vs `[Inferred]` Split:** If a detail (weight decay, Nesterov momentum, transform order, Continual Learning task order, replay buffer eviction rule) is absent from the paper, label it `[UNDOCUMENTED IN PAPER - SEE CODE/ABLATE]`—never silently fill gaps from memory.

## Workflow

### Step 1: Semantic Deconstruction & Evidence Capture
Record verified access scope (`Full PDF + Appendix + Repo` vs `Partial PDF / Abstract only`—never pretend to dissect unseen pages). Extract equations, assumptions, boundary conditions, exact metrics, and ablation findings into [paper-anatomy-template.md](./references/paper-anatomy-template.md).

### Step 2: Cross-Paper Notation & Mathematical Mapping
Build a **Notation Harmonization Table** mapping conflicting paper conventions (`t=0 noise vs data`, row-major vs column-major gradients, CL protocol `B0-Inc5` vs `B50-Inc10`) and map every core equation 1:1 to exact PyTorch tensor shapes `(B, C, H, W)` and separate **Training** vs **Inference** algorithms.

### Step 3: Appendix & Codebase Gap Audit (Pre-Reproduction)
Check official reference code and appendices for hidden implementation details:
- Transform ordering (before vs after `Normalize`), fill/padding conventions, gradient clipping, LR warmup/cosine milestones, AMP `fp16/bf16`, deterministic seed setup.
- **Continual Learning Parity Traps:** Backbone freeze mask, classifier head expansion (`cosine` vs `linear`), prompt/adapter/LoRA rank placement (`q,v` vs `q,k,v,mlp`), exemplar selection rule (`herding` vs `random`), task-ID availability at test time (`TIL` vs `CIL`).

### Step 4: Clean-Room Parity & Divergence Triage
Execute [reproduction-checklist.md](./references/reproduction-checklist.md): default to **static code inspection and a clean-room implementation plan**; execute external author repositories **only** after explicit user authorization, pinned commit/source review, dependency inspection, isolated environment verification, secret exclusion, and compute caps (`RULE-10`). Mark unrun baselines `NOT TESTED` and test **1 rival explanation at a time** whenever reproduced numbers diverge.
