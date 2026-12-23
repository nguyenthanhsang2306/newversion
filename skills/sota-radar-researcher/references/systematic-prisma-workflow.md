# Systematic PRISMA-2020 Literature Review Workflow

Absorbed and adapted under MIT attribution from `K-Dense-AI/scientific-agent-skills` (`literature-review`).

## 1. Seven-Phase Systematic Pipeline

1. **Planning & Scoping:** Lock research question, target populations/tasks, and explicit Inclusion / Exclusion criteria (publication window, peer-reviewed vs preprint, language, evaluation benchmark, modality) *before* screening hits.
2. **Multi-Database Query Construction:** Query >= 2 complementary sources (e.g., `OpenAlex + arXiv + IEEE/ACM/OpenReview`) to avoid single-index bias. Record **exact** Boolean query strings, API parameters, database names, and ISO execution date cleanly in a search log.
3. **Deduplication & Records-vs-Studies Linking:** Deduplicate by DOI and normalized title (`records`), then link multiple reports belonging to the **same study** (e.g., `arXiv` preprint + `ICLR` camera-ready + GitHub errata) so results are never double-counted.
4. **Two-Stage Screening (`Title/Abstract -> Full Text`):** Record counts at every step and classify exact **exclusion reasons** (wrong problem setup, duplicate study, non-empirical opinion, unavailable full text).
5. **Structured Data Extraction & Risk-of-Bias Check:** Extract dataset splits, backbone, compute/memory budget, seeds, primary metrics, and confounders verbatim; keep missing fields explicit (`Not reported`) rather than interpolating.
6. **Thematic Synthesis (Not Chronological Summary):** Organize prior work by *mechanism, assumptions, complexity bottleneck, and failure regime*; contrast tradeoffs explicitly rather than listing `"Paper A did X; Paper B did Y"`.
7. **Bibliography & PRISMA Reconciliation:** Verify every included citation (`citation-verification` workflow) and reconcile PRISMA-2020 flow counts (`Identified -> Deduplicated -> Screened -> Sought -> Not Retrieved -> Assessed -> Included Reports/Studies`).

## 2. Reproducible Search Log Schema

```markdown
| Search ID | Database / API | Exact Query / Filter String | Execution Date (UTC) | Raw Hits | Notes / Limits |
|---|---|---|---|---:|---|
| `Q1` | OpenAlex / arXiv | `("continual learning" OR "class-incremental") AND ("vision transformer" OR "PEFT")` | `YYYY-MM-DD` | `...` | Preprints included; verify proceedings matches |
```

## 3. Non-Overclaiming Screening Discipline
- Citation counts may prioritize reading order **never** exclude recent low-citation papers or replace methodological rigor appraisal.
- Disclose explicitly when screening was performed by a single reviewer/agent rather than dual independent reviewers.
