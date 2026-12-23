---
name: latex-paper-workflow
description: Use when writing, formatting, or revising LaTeX (.tex), BibTeX/BibLaTeX, TikZ/PGFPlots, algorithm blocks, or Overleaf conference/journal papers (NeurIPS/ICML/ICLR/CVPR/ACL/IEEE/ACM/Springer) and camera-ready/typesetting author-response documents. Not for Word .docx course/lab reports, formal peer reviewing, or drafting rebuttal arguments (use academic-peer-review).
---

# LaTeX Academic Paper & Venue Workflow (V5)

Author and audit publication-grade LaTeX manuscripts (`.tex`, `.bib`, `TikZ/PGFPlots`, `algorithm2e`/`algorithmicx`), camera-ready packages, and LaTeX formatting of finalized author-response documents for AI/ML, CV, NLP, and IEEE/ACM venues.

**Sibling Boundaries:**
- Word/Markdown lab, capstone, or thesis reports -> `academic-report-and-paper-writer`.
- Auditing `.bib`/DOI/entailment standalone -> `citation-verification`.
- Formal confidential refereeing, reviewer-response reasoning, claim-checking, and drafting rebuttal arguments -> `academic-peer-review` (this skill handles LaTeX response typesetting/diff compilation afterward).

## Non-Negotiable Principles

1. **Mandatory Currency Rule (Live or Supplied Dated Official Docs):** Never trust memorized conference rules or rename an old `.sty` year by guessing. Verify the current venue, year, track, page limit, anonymity rule, appendix rule, and AI-disclosure policy via official CFP/author instructions or a **user-supplied, dated official guide** when operating offline; label unverified rules `[UNVERIFIED VENUE RULE]`.
2. **Zero Fabricated Citations or Numbers:** Never invent BibTeX from memory. Verify via `citation-verification` APIs/records, or emit an explicit placeholder:
   `\cite{PLACEHOLDER_author2025_verify} % TODO: verify DOI and metadata`
   Distinguish executed experimental results from projected runs; mark missing numbers `[Missing: metric]`.
3. **Mathematical & Notation Consistency:** Keep every symbol, domain, index convention, and matrix dimension identical from Preliminaries through Appendix (`d_model`, `B`, `L`, `H`, `K`).
4. **Honest AI-Writing & Integrity Policy:** Preserve justified passive voice, literal technical terms (*loss landscape, gating, robust*), and required venue checklists/Limitations; strip hollow hype (*"groundbreaking, not X but Y"*).

## Workflow

### Step 1: Lock Venue Compliance Profile
Before writing `.tex`, record in task notes or header comment:
- Venue + Year + Track + Submission Stage (`initial`, `rebuttal`, `camera-ready`) + AI Policy.
- Style package provenance (official template untouched vs draft scaffold) and compilation engine (`pdflatex` vs `xelatex`/`lualatex`). See [venue-compliance-and-templates.md](./references/venue-compliance-and-templates.md).

### Step 2: Section Architecture & Evidence Mapping
Draft from workspace code/configs/logs using [paper-section-blueprints.md](./references/paper-section-blueprints.md):
- **Abstract (4-6 sentences):** Problem -> Bottleneck -> Core Idea -> Verified Quantitative Gain (`[Missing]` if unrun).
- **Introduction:** Concrete motivation + numbered verifiable contributions mapped 1:1 to Theorems/Experiments.
- **Method & Theoretical Analysis:** Formal Problem Definition -> Preliminaries/Notation Table -> Core Method + Proof sketches + Separate Training vs Inference Algorithm pseudocode -> Complexity ($O(\cdot)$ time/VRAM/FLOPs).
- **Experiments, Ablations & Limitations:** Exact splits, compute, multi-seed `mean ± std`, fair baselines, causal ablations, error analysis, and explicit Limitations/Broader Impact.

### Step 3: Typesetting, Math, Floats & Citations
Apply clean LaTeX macros, `booktabs` tables, `\cref`/`\autoref`, TikZ/PGFPlots vector figures, and BibLaTeX/BibTeX rules in [latex-typesetting-and-checks.md](./references/latex-typesetting-and-checks.md). Never override official `.sty` margins, `\baselineskip`, or `\vspace` hacks to game page limits.

### Step 4: Compile & Audit Gate Before Completion
Inspect before claiming paper is ready:
- [ ] Run compiler check if installed (`pdflatex` + `bibtex` / `latexmk`) -> record `COMPILED` (`0` fatal errors, zero undefined `??` references/citations). If `pdflatex` is missing on host, state `"LaTeX source structurally checked; PDF compilation NOT TESTED (pdflatex unavailable)."`
- [ ] Verify every Abstract/Intro claim traces to a table, figure, or derivation without overclaiming.
- [ ] Check notation consistency, matrix shapes, units, and unresolved `[Missing]`/`PLACEHOLDER` markers explicitly listed for the author.
