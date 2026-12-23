# LaTeX Paper Section Blueprints & Claim-to-Evidence Rules

Synthesized from top ML/CV/Systems paper-writing patterns (`ml-paper-writing`, `systems-paper-writing`, `presenting-conference-talks`) with strict anti-overclaiming discipline.

## 1. Section-by-Section Structural Contract

1. **Title & Abstract (150–250 words):**
   - Sentence 1–2: Problem + why it matters technically.
   - Sentence 3: Specific bottleneck/failure of existing approaches (never vague hand-waving).
   - Sentence 4: Core proposed mechanism in concrete terms.
   - Sentence 5–6: Headline empirical/theoretical findings (report exact tested benchmarks/seeds + scope; never cherry-pick or round up misleadingly).
2. **Introduction:** Hook -> Concrete gap -> Key insight -> Summary of **3–4 Verifiable Contributions** (every bullet links to a Section, Theorem, or Table).
3. **Related Work / Preliminaries:** Group thematically by technical mechanism (compare assumptions, complexity, failure modes against ours) rather than chronological name-dropping. Lock notation in Preliminaries.
4. **Proposed Method & Theoretical Analysis:**
   - Problem setup + assumptions explicit ($x \in \mathbb{R}^{d}$, task stream $t=1..T$, buffer capacity $M$).
   - Step-by-step equations preserving exact tensor dimensions and transpose orientation.
   - Distinct **Algorithm 1 (Training)** and **Algorithm 2 (Inference)** pseudocode (`algorithm2e` / `algpseudocode`) showing input/output types and asymptotic complexity.
   - Distinguish **Theorem/Proposition** (proven cleanly under stated assumptions), **Empirical Hypothesis**, and **Heuristic**.
5. **Experiments & Implementation Details:**
   - Datasets, splits, architectures, hyperparameters, optimizer, seeds (`mean ± std`), compute hardware/budget (VRAM, GPU hours, parameter count vs active FLOPs).
   - Fair comparison tables (`booktabs`: bold best, underline runner-up **only** if statistically distinct or standard metric rule declared in caption).
   - **Ablation Study:** Isolate each component on identical seeds/budget to verify causality; report negative/mixed ablations honestly.
6. **Limitations & Conclusion:** Candidly list failure cases, unverified assumptions, compute/memory bottlenecks, and ethical/dual-use considerations without hollow AI exaggeration.
