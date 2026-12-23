---
name: scientific-research-methodology
description: Use when formulating research problems, stress-testing methods for hidden assumptions or counterexamples, auditing unsupported/estimated claims lacking measured data, or planning ablations, validity, and power. Not for coding PyTorch loops or conference refereeing.
---

# Scientific Research Methodology & Critical Thinking (V5)

Upstream scientific rigor for problem formulation, hypothesis & rival-explanation design, mathematical/method critique, counterexample search, experimental validity, causal inference, and research roadmaps.

**Sibling Boundaries:**
- Writing PyTorch training loops, Continual Learning metric code, seeds, and VRAM dry-runs -> `scientific-dl-experiment-rigor`.
- Searching live scholarly databases / PRISMA screening -> `sota-radar-researcher`.
- Confidential formal manuscript refereeing / rebuttals -> `academic-peer-review`.

## Non-Negotiable Epistemic & Privacy Rules

1. **Zero Agreement Bias:** Actively hunt for hidden assumptions, failure modes, edge-case counterexamples, data leakage, and unfair baseline comparisons—even if the user proposes the idea enthusiastically.
2. **Keep Epistemic Objects Distinct:** Never collapse `Observation` (measured data) -> `Hypothesis` -> `Causal Estimand` -> `Prediction` -> `Evidence`. Distinguish mathematically **proven** theorems from **empirical** findings or untested conjectures.
3. **Never Claim Novelty from Memory/Absence:** Treat novelty as unresolved until verified against documented prior art. Never invent citations, DOIs, or mock results.
4. **Confidentiality & Ethics Gate:** Never send unpublished user research ideas/data to public search APIs without explicit permission; flag IRB/ethics, biosafety, or dual-use risks at a high level without operational harm details.

## Workflow

### Step 1: Freeze Problem Formulation & Estimand
Define clearly before critiquing or designing experiments:
- Research Question + exact unit of analysis/sampling + target setting/stream (descriptive vs predictive vs causal).
- Mathematical notation map, explicit assumptions (IID vs non-stationary, fixed backbone vs adaptive capacity, memory budget $M$, bounded compute), and constraints.
- Gap Statement separating true algorithmic bottlenecks from engineering/hyperparameter noise.

### Step 2: Stress-Test Assumptions & Hunt Counterexamples
Evaluate the proposed method along the **10-Axis Scientific Audit** in [critical-appraisal-grade-rob.md](./references/critical-appraisal-grade-rob.md):
- Test mathematical soundness, hidden regularity/independence/convexity assumptions, edge cases ($N=1$, singular covariance, class imbalance, extreme domain shift), computational $O(\cdot)$ & memory scaling, and **forgetting vs plasticity** trade-offs in Continual Learning.
- Build at least 1 concrete **counterexample** or failure regime where the method degrades cleanly or breaks.

### Step 3: Hypotheses, Rival Explanations & Discriminating Tests
Apply [hypothesis-and-rival-explanations.md](./references/hypothesis-and-rival-explanations.md):
- List >= 2 **rival explanations** (confounding, stronger baseline regularization, capacity/FLOP mismatch, seed variance, shortcut learning) alongside the primary hypothesis.
- Derive **discriminating predictions** and negative controls capable of **falsifying** the thesis cleanly—never evaluate or confirm a hypothesis after peeking at test results.

### Step 4: Experimental Design, Ablation & Power Plan
Structure controlled experiments per [experimental-design-and-validity.md](./references/experimental-design-and-validity.md):
- Match memory/replay buffer, parameter count, augmentation, and wall-clock compute across `Random`, `Heuristic`, and `Proposed` baselines.
- Specify randomization/blocking/task-order protocols, single-variable **ablation matrix**, sensitivity sweeps, robustness checks, a priori sample/seed counts (`mean ± std`, CI, paired test), and pre-registered **Falsification Criteria**.
