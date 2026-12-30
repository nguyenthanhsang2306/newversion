---
name: academic-report-and-paper-writer
description: Use when drafting or auditing structured academic, lab, capstone, internship, thesis, progress, or engineering reports (Word .docx, PDF, Markdown) in Vietnamese or English, including TOC, figure/table numbering, and code appendices. Not for pure OOXML/PDF file manipulation (use docx/pdf), LaTeX conference papers/BibTeX (use latex-paper-workflow), or standalone slides (use pptx).
---

# Academic, Capstone & Technical Report Writer (V5)

Produce factual, audit-traceable reports in **Vietnamese or English** (`.docx`, `.pdf`, Markdown) aligned to project rubrics, workspace code, configs, schematics, and execution logs.

**Sibling Boundaries:**
- For LaTeX (`.tex`), BibTeX/BibLaTeX, TikZ, conference/journal manuscripts (`IEEE/ACM/NeurIPS/ICML/ICLR/ACL`), and response-PDF typesetting -> `latex-paper-workflow`.
- For confidential peer refereeing, claim-evidence matrices, and drafting rebuttal arguments -> `academic-peer-review`.
- For standalone slide decks (`pptx`) or pure developer tutorials (`technical-writing`), treat this skill as Supporting only if quoting verified workspace metrics.

## Core Execution Workflow

### Step 1: Select Scope Mode & Precedence
Choose immediately from user intent:
- **Fast Mode** (single-section edit, prose polish, numeric update, appending chronological `WORKLOG.md` or defense Q&A): ask `0` questions when facts exist on disk, skip outlining, and preserve untouched numbers, tags, and formatting.
- **Deep Mode** (new lab report, thesis, capstone, system design spec, firmware/hardware doc, or proposal): execute Stages 1–4 in [report-factcheck-protocol.md](./references/report-factcheck-protocol.md).

Resolve conflicts strictly in order:
`1. Explicit User Request > 2. Rubric / Provided Template > 3. Verified Workspace Ground Truth > 4. Primary Skill Rules > 5. Supporting / Third-Party Defaults`.

### Step 2: Read Template & Lock Workspace Evidence
Before drafting:
1. Read user-provided templates/rubrics (`.docx`/`.pdf`/`.md`), source code (`src/`, `firmware/`, `rtl/`), configs (`configs/*.yaml`, `*.ioc`, headers), and latest logs (`results/`, `outputs/`, `logs/`).
2. Ask **at most 1 short batch** only for blocking gaps absent on disk (submitter names, target course rubric, unstored hardware logs). Never recycle board names or author lists from unrelated repos.
3. Separate suites (`Normal DUT` vs `SELFTEST`) and build a **Pre-Draft Fact-Lock Ledger** tagging every claim: `[Real-Measured]`, `[Simulated]`, `[Prior-Log]`, `[Untested]`, or `[Missing: <needed item>]`. Never extrapolate simulated numbers onto hardware columns.

### Step 3: Structure & Document Engineering
Verify the deliverable covers required structural elements (details in [vietnamese-report-templates.md](./references/vietnamese-report-templates.md)):
- **Front Matter:** Standard/provided cover page, auto Table of Contents (`TOC`), List of Figures, List of Tables, List of Abbreviations, consistent chapter numbering.
- **Body & Floats:** Numbered chapters/figures/tables (`Figure 1.1`, `Bảng 2.1`), valid internal cross-references, legible equations, block/algorithm diagrams, and source code appendices cleanly fenced or linked.
- **Exports & Formats:** Pair with `docx`, `pdf`, `xlsx`, or `pptx` (when preparing defense slides + speaker notes + Q&A from the report). Apply Windows PowerShell 5.1 export translations in [skill-routing-and-windows-export.md](./references/skill-routing-and-windows-export.md).

### Step 4: Pre-Release Quality & Visual Verification Gate
Never declare a report ready without verifying:
- [ ] Zero fabricated logs, citations, hardware measurements, or extrapolated claims; unresolved fields marked `[Missing: ...]`.
- [ ] Derived percentages, units (`ms` vs `us`, `Mbps` vs `MB/s`), and code-to-config parameters match ground truth.
- [ ] Output file opens (`> 0` bytes), Unicode/Vietnamese diacritics preserve intact without font substitution glyphs, margins do not overflow, tables/formulas/figures are unclipped, and internal cross-references resolve. Explicitly disclose if `soffice`/`pdftoppm` visual page rendering is unavailable on host.
