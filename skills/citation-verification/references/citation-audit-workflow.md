# Citation Verification & Claim-Entailment Audit Workflow

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`citation-management`, `paper-lookup`) and local scientific verification standards.

## 1. Two-Stage Verification Matrix

| Stage | What It Checks | Possible Verdicts |
|---|---|---|
| **Stage A: Bibliographic Existence** | DOI/PMID/arXiv resolves to real record AND title, authors (order/spelling), year, venue, pages match | `VERIFIED_EXACT`, `VERSION_DRIFT` *(arXiv cited instead of archival proceedings)*, `METADATA_MISMATCH`, `RETRACTED`, `NOT_FOUND_SUSPECT`, `UNVERIFIED_OFFLINE` |
| **Stage B: Claim Entailment** | Cited full text actually states/proves the quantitative or methodological claim attached to `\cite{key}` | `SUPPORTED`, `OVERSTATED_SCOPE`, `WRONG_CITATION_SECONDARY`, `CONTRADICTED`, `NOT_CHECKED_ABSTRACT_ONLY` |

## 2. Claim-Entailment Failure Modes to Catch

1. **Secondary-Source Misattribution:** Paper X summarizes Paper Y; manuscript cites Paper X as the originator. Trace back to the original primary work when full text is available.
2. **Numerical / Dataset Scope Inflation:** Cited paper showed result on `CIFAR-10` under `epoch=200` with buffer `M=500`, but manuscript cites it as general evidence for `ImageNet` exemplar-free learning.
3. **arXiv-vs-Published Mismatch:** Keeping stale `@article` or `arXiv` preprints when an archival `NeurIPS`/`CVPR`/`IEEE` version exists—verify whether page numbers, title, or numbers changed between preprint and camera-ready.
4. **Placeholder Protocol:** When verification fails or offline tools are blocked, insert:
   - `% PLACEHOLDER [UNVERIFIED]: check author/title/DOI against Crossref/OpenAlex before submission`

## 3. Audit Report Table Template

```markdown
| Cite Key | Cited DOI/ID | Metadata Status | Retraction Check | Claim Entailment Status | Verified Evidence / Fix Needed |
|---|---|---|---|---|---|
| `smith2024adapt` | `10.xxxx/...` | `VERIFIED_EXACT` | `No notice found in sources checked` *(or `RETRACTED` / `CORRECTION` / `NOT CHECKED`)* | `OVERSTATED_SCOPE` | Cited paper tested ViT-B/16 only; narrow claim text |
```
