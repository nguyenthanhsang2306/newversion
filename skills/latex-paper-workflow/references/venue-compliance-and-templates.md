# Venue Compliance Verification & Official Template Matrix

Adapted and generalized under MIT attribution from `K-Dense-AI/scientific-agent-skills` (`venue-templates`) and `Orchestra-Research/AI-Research-SKILLs` (`ml-paper-writing`, `systems-paper-writing`).

## 1. Venue Verification Protocol (Live Official Docs or Dated User-Supplied Offline Guide)

1. Identify exact: `Venue`, `Year`, `Track`, `Article Type`, `Submission Stage` (`initial / rebuttal / camera-ready`).
2. Read the live official Author Instructions / CFP URL (logging the check date) or a **user-supplied, dated official CFP/author-kit document** when operating offline; never verify venue rules from stale memory and flag unverified constraints `[UNVERIFIED VENUE RULE]`.
3. Verify:
   - Exact style file/class (`neurips_YYYY.sty`, `icmlYYYY.sty`, `iclrYYYY_conference.sty`, `cvpr.sty`, `acl.sty`, `IEEEtran.cls`, `acmart.cls`, `llncs.cls`, `elsarticle.cls`).
   - Exact main-body page limit + excluded sections (References, Impact/Limitations, Reproducibility Checklist, Appendix).
   - Double-blind anonymization rules (author names, acknowledgments, GitHub URLs, hardware institution clues).
   - Supplementary ZIP/PDF policy and mandatory checklist/ethics/LLM-usage disclosure rules.
4. Keep official `.cls`/`.sty` files byte-unmodified; never alter `\geometry`, `\fontsize`, or `\linespread` outside official package options (`[final]`, `[preprint]`, `[conference]`, `[manuscript]`).

## 2. Structural Reference (Verify Current Cycle Before Submitting)

| Venue Group | Typical Format | Anonymity Stage | Common LaTeX Pitfalls |
|---|---|---|---|
| **NeurIPS / ICLR / ICML** | Two-col (ICML/CVPR) or Single-col (NeurIPS/ICLR) | Double-blind initial | Forgetting `[final]`/`[accepted]`; leaking repo/author links in initial PDF; omitting Limitations/Paper Checklist |
| **CVPR / ICCV / ECCV** | Two-col IEEE-like / Springer LNCS (ECCV) | Double-blind initial (Paper ID macro) | Forgetting `\review` vs final option; high-res PNG bloat instead of vector PDF; unnumbered equations |
| **ACL / EMNLP / AAAI** | Two-col `acl.sty` / `aaaiYYYY.sty` | ACL anonymous; ARR rules apply | Missing mandatory **Limitations** section (ACL desk-reject risk); forbidden `hyperref` overrides in older AAAI kits |
| **IEEE (`IEEEtran`)** | Two-col conf or journal | Varies by transaction/conf | Breaking `\IEEEauthorrefmark`; using raw `cite` vs `natbib`/`biblatex-ieee`; missing ORCID/biography for journals |
| **ACM (`acmart`)** | `\documentclass[sigconf]{acmart}` | Double-blind depends on SIG | Omitting **CCS Concepts** or `acmcopyright` rights block |
| **Springer (`llncs`) / Elsevier (`elsarticle`)** | Single-col | Single/Double per journal | Modifying `llncs` margins; omitting highlights/credit authorship statements for Elsevier |

## 3. Rebuttal Typesetting & Cover Letter Blueprint

*(Confidential refereeing, claim-evidence checks, and drafting rebuttal arguments originate in `academic-peer-review`; `latex-paper-workflow` owns only final LaTeX response formatting, layout constraints, and cover-letter submission mechanics.)*

- **Rebuttal Typesetting & Submission Principle:** Preserve verbatim reviewer tags and quote each concern accurately, enforce strict character/page caps cleanly, avoid formatting hacks on official rebuttal `.sty` packages, and clearly cross-reference updated Table/Section numbers finalized with `academic-peer-review`.
- **Journal Cover Letter:** Address Editor-in-Chief by title/journal name, summarize manuscript title + core problem/contribution in 3–4 sentences, confirm originality/non-duplicate submission + conflict/ethics disclosures, and list suggested/excluded reviewers only when requested by the journal.
