# Deep 14-Section Lesson Blueprint & Notation Rules

Template for structured deep lessons across AI/ML, Embedded Systems, Control Theory, and Digital VLSI. Scale down cleanly to compact mode on single targeted questions.

## 1. The 14-Section Blueprint
1. **Learning Objectives (3-5):** Measurable capabilities (`derive X, debug Y`).
2. **Prerequisites:** Minimal dependencies + quick refresher.
3. **Problem Statement:** Bottleneck motivating the concept.
4. **Intuition:** Physical or geometric analogy without jargon.
5. **Theoretical Foundation:** Definitions, assumptions, theorems, addressing *what / why / role / alternatives / tradeoffs*.
6. **Derivation & Proof:** Zero skipped algebraic transitions; distinguish definition vs theorem vs empirical heuristic.
7. **Hand Calculations (1D -> 2D -> nD):** Pen-and-paper numbers.
8. **Visuals & Diagrams:** Clean ASCII/Mermaid/Matplotlib scripts.
9. **From-Scratch Code:** Minimal PyTorch/C/SV annotated with shapes/registers back to step 6.
10. **Common Pitfalls:** 3-5 classic student bugs.
11. **Key Takeaways:** 3-6 crisp bullets.
12. **Check Questions:** Counterfactual *"What happens if..."* (withhold answers only in interactive self-check mode).
13. **Practice Exercises:** 1 hand math + 1 coding/sim task (immediate worked solution if requested!).
14. **Verified References:** Only directly verified sections/pages.

## 2. Cross-Source Notation Lock
Build a top-of-course Notation Mapping Table when conventions collide (e.g., Flow Matching `t=0 noise -> t=1 data` vs DDPM `t=0 data -> t=T noise`), declaring variable types, units, tensor `(B, C, H, W)` shapes, register bit positions, and `always_comb`/`always_ff` sensitivity explicitly.
