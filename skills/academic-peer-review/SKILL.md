---
name: academic-peer-review
description: Use when reviewing an unpublished manuscript/preprint, simulating conference/journal peer reviewers, building claim-evidence traceability audits, enforcing review confidentiality gates, or drafting point-by-point rebuttals. Not for dissecting a published paper to write code (use paper-dissector-reproducer).
---

# Academic Peer Review & Rebuttal Coach (V5)

Produce constructive, evidence-traceable peer-review assessments, referee simulations, claim-evidence matrices, and point-by-point author rebuttals for academic venues (`NeurIPS/ICML/ICLR/CVPR/ACL/IEEE/ACM/Springer`).

**Sibling Boundaries:**
- Dissecting a **published** paper equation-by-equation to implement baselines -> `paper-dissector-reproducer`.
- Verifying raw DOIs/BibTeX/entailment standalone -> `citation-verification`.
- Writing/editing your `.tex` manuscript -> `latex-paper-workflow`.

## Mandatory Confidentiality, Ethics & Non-Discrimination Gate

Before reading an unpublished manuscript or review draft, enforce [confidentiality-and-intake-gate.md](./references/confidentiality-and-intake-gate.md):
1. **Strict Local-Only Confidentiality Privacy:** Confirm user authorization (own draft or authorized review) and venue AI/review policy BEFORE ingesting restricted text; **STOP** if venue/review terms forbid hosted-model ingestion. Under V5, keep unpublished manuscripts, supplements, private reviews, and source code **100% local-only**—permit external network lookups ONLY for independently public identifiers (DOI/arXiv ID) or sanitized public terminology.
2. **Accountable Human Ownership:** Label outputs as **Working Draft for Accountable Human Review**. Never impersonate a human referee, program chair, editor, or journal. Never declare final editorial accept/reject decisions.
3. **Zero Person-Ranking or Proxy Bias:** NEVER evaluate or score hiring, tenure, admissions, grants, prizes, or people. Never infer paper quality from author affiliation, prestige, h-index, or Journal Impact Factor.

## Workflow

### Step 1: Audit Intake & Available Evidence
Record submission stage (`preprint / initial / revision / rebuttal`), venue, and actually present files (main PDF/tex, appendix, code/data statement). Mark missing supplements `"not available for review"`—never guess unseen proofs or appendices.

### Step 2: Construct Claim-Evidence Traceability Matrix
Apply [referee-rubric-and-claim-audit.md](./references/referee-rubric-and-claim-audit.md):
- Extract every headline claim in Abstract/Introduction and map it 1:1 to exact equations, theorems, tables, or ablation rows.
- Audit across **Soundness, Novelty/Contribution, Significance, Presentation, Reproducibility & Ethics** using explicit qualitative diagnosis (`location -> defect -> impact -> actionable fix`), NOT checklist-sum quality scores.

### Step 3: Severity-Ranked Constructive Critique (or Referee Simulation)
- Classify findings clearly: **Blocking / Major** (invalid baseline, leakage, broken proof, unsupported headline claim), **Minor** (missing ablation clarity, notation ambiguity, typo), and **Questions for Author**.
- Highlight genuine strengths first; maintain professional, bias-free tone. Do not invent fake comparative papers or fake numbers during review.

### Step 4: Point-by-Point Rebuttal Drafting (When Revision Requested)
Follow [rebuttal-and-response-guide.md](./references/rebuttal-and-response-guide.md): quote each comment cleanly, lead with direct Yes/No + executed evidence, separate what was actually added from unrun promises (`[Missing: ...]`), and respect venue character/page limits.
