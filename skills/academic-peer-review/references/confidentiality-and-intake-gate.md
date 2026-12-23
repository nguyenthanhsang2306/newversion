# Review Confidentiality, Intake Gate & Responsible Assessment

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`peer-review` and `scholar-evaluation`).

## 1. Mandatory Pre-Review Intake Checklist

Verify all 6 items before ingesting unpublished manuscripts or confidential peer-review documents:
1. **Material Classification:** `user_own_draft` | `authorized_confidential_review` | `public_preprint_arxiv` | `synthetic_example`.
2. **Authorization & Venue AI Policy:** Confirm whether the venue (`NeurIPS/ICLR/ICML/ACL/IEEE/Elsevier/NIH`) prohibits sending confidential manuscripts into cloud models or hosted assistants. If reviewing under a strict local-only / no-LLM policy, **STOP** immediately before ingesting restricted material in an incompatible hosted session.
3. **Strict Local-Only Privacy Rule:** Keep unpublished manuscripts, abstracts, titles, author names, equations, and review drafts **100% local-only**. External scholarly lookups may query ONLY independently public identifiers (`DOI`, published `arXiv ID`) or sanitized public domain terminology—never unpublished titles, private code, or confidential manuscript excerpts.
4. **Conflict & Competence Boundaries:** Record declared conflicts of interest (never silently override undisclosed conflicts) and explicitly note subfields outside your verification certainty (e.g., complex proof steps needing specialist check).
5. **Hard Person-Assessment Block:** Refuse requests using peer-review outputs to rank, score, screen, or decide on hiring, promotion, tenure, admissions, grants, fellowships, or awards. Offer qualitative feedback on the scholarly artifact only.
6. **Data Retention Hygiene:** Do not copy confidential manuscript quotes into global skills, eval prompts, or shared project templates.

## 2. Anti-Proxy Integrity Rules

- Reject evaluation heuristics grounded in: Journal Impact Factor, venue prestige, author institution, reputation, h-index, citation counts, or altmetrics.
- Every methodological strength or flaw must stand purely on **documented evidence inside the manuscript and verified cited literature**.
- Output explicitly notes: *"Working Draft — Human reviewer must verify every manuscript location, equation, citation, and final judgment independently."*
