---
name: sota-radar-researcher
description: Use when benchmarking current SOTA models/accelerators, conducting systematic PRISMA literature reviews, logging reproducible queries, checking CORE/Scimago venues, or positioning novelty. Not for auditing existing .bib DOIs (use citation-verification) or peer-reviewing drafts.
---

# SOTA Radar & Systematic Literature Review (V5)

Benchmark frontier ML/AI/hardware-accelerator methods, conduct reproducible **PRISMA-2020** literature surveys across multi-database scholarly APIs, verify venue standings, and position research novelty honestly without fabrication.

**Sibling Boundaries:**
- Auditing an existing `.bib` file or manuscript reference list -> `citation-verification`.
- Dissecting 1 chosen paper equation-by-equation to implement code -> `paper-dissector-reproducer`.
- Stress-testing your own experimental design or refereeing unpublished drafts -> `scientific-research-methodology` / `academic-peer-review`.

## Non-Negotiable Grounding Rules

1. **Zero Fabricated Literature or SOTA Claims:** Never invent paper titles, arXiv IDs, authors, benchmark tables, or venue rankings (`CORE A*`, `Scimago Q1`). Never promise publication acceptance from topic fit alone.
2. **Evidence Tier Tagging:** Label every cited paper explicitly: `[Direct-Read]` (opened primary text/table), `[Abstract-Only]`, `[Snippet-Only]`, or `[Unverified - Offline/Unchecked]`. Never state deep technical equations from title/abstract alone.
3. **Verify HTTP-200 Payloads:** Many scholarly APIs (`arXiv`, `Europe PMC`, `bioRxiv`, `Figshare`, `OpenCitations`) return **HTTP 200** on empty, malformed, or partial records (details in [api-lookup-http200-traps.md](./references/api-lookup-http200-traps.md)).
4. **Never Treat Search Absence as Proof of Novelty:** State exact query coverage and date bounds; absent hits may indicate vocabulary differences or database gaps.

## Workflow

### Step 1: Pre-Network Privacy Gate, Scope & Formulation Disambiguation
Before transmitting any external query: classify inputs cleanly—restrict outbound queries **strictly to public identifiers (`DOI/arXiv`) or sanitized public domain terms**; strip unpublished method names, private manuscript titles, proprietary code, and credentials; honor offline constraints; and redact sensitive identifiers before logging queries.
Separate lookalike problem setups immediately (e.g., *Class-Incremental Continual Learning with frozen ViT + LoRA/AdaptFormer* vs *Online Task-Free CL* vs *Continual RL*) so baselines are never cross-conflated. Choose mode:
- **Fast SOTA Radar:** Benchmark 3–8 closest active competitors and publication venues with fairness controls (`dataset/split/backbone/memory/FLOPs`).
- **Systematic PRISMA Review:** Follow 7-phase reproducible search + Records -> Reports -> Studies reconciliation in [systematic-prisma-workflow.md](./references/systematic-prisma-workflow.md).

### Step 2: Reproducible Multi-Database Search & Screening
Search complementary databases justified by domain (`OpenAlex`, `Semantic Scholar`, `arXiv`, `Crossref`, `IEEE Xplore`, `ACM DL`, `OpenReview`, `PubMed/Europe PMC`), log exact query strings, timestamps, and inclusion/exclusion rules, and keep deduplicated records separate from linked preprints/camera-ready reports of the same study.

### Step 3: Fair Closest-Competitor Audit & Venue Verification
Using [source-verification-rubric.md](./references/source-verification-rubric.md):
- Compare competitors across matched split order, backbone, parameter budget, replay memory, compute cost, and `mean ± std`.
- When evaluating target journals/conferences (`NeurIPS/ICML/ICLR/CVPR/ACL/DAC/FPGA/IEEE TCAD`), record verified ranking source (`CORE/Scimago`), year, and acceptance rate only if verified in-session.

### Step 4: Output SOTA / Survey Deliverable & Honest Gaps
Present thematic synthesis, closest-competitor table, falsifiable gap/hypothesis handoff, and an explicit **Search Coverage & Unverified Boundaries** section marking every abstract-only or inaccessible paper cleanly.
