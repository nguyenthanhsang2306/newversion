# Source Verification Rubric, Venue Rankings & SOTA Briefing Template (V5)

Reference framework for verifying publications, comparing closest competitors fairly, and positioning SOTA without overclaiming.

## 1. Academic Venue Verification Table (Verify Current Year Before Quoting)

Populate all columns from verified sources; never promise acceptance outcomes (`A*`/`Q1` depends on executed empirical and theoretical proof):

| Acronym & Full Name | Subfield | Type | Ranking (`CORE` / `Scimago Q` / `h5`) | Cycle | Acceptance Rate (Year) | Source URL |
|---|---|---|---|---|---|---|
| `NeurIPS / ICML / ICLR / CVPR / ICCV / ECCV / ACL / EMNLP / AAAI` | AI / ML / CV / NLP | Conf | Check current `CORE` / `Google Scholar` | ... | Verify year | `[url]` |
| `DAC / ICCAD / FPGA / FCCM / ISCA / MICRO / MLSys / IEEE TCAD / TPAMI` | Hardware / Systems / Journals | Conf/Journal | Check current `CORE` / `JCR / Scimago` | ... | Verify year | `[url]` |

## 2. SOTA & Closest-Competitor Briefing Template

```markdown
# SOTA Radar: <Topic> (Updated <YYYY-MM>)

## 1. Formulation Disambiguation & Executive Summary
- Disambiguate adjacent setups (e.g., Exemplar-Free Class-Incremental ViT + LoRA vs Replay-Based CL vs Continual RL).
- Summarize leading mechanisms, verified bottlenecks, and explicit limits (no claimed absolute novelty from search absence).

## 2. Closest Competitors & Fair-Comparison Table
| Method (Year + Link) | Dataset & Task Order | Backbone | Memory / Params / Replay | Compute Cost | Primary Metrics (`mean ± std`) | Evidence Tag |
|---|---|---|---|---|---|---|

## 3. Research Gap Audit & Falsifiable Hypothesis Handoff
- Confounders or unfair controls identified in prior tables.
- Concrete falsifiable hypothesis (`Random` + `Heuristic` + matched compute/memory controls).

## 4. Search Coverage & Epistemic Limitations
- `[Direct-Read]` primary papers opened completely: ...
- `[Abstract-Only]` / `[Snippet-Only]` / `[Offline-Unverified]`: ...
```
