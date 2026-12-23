# Scholarly API Routing & HTTP-200 Silent Failure Traps

Distilled under MIT license from `K-Dense-AI/scientific-agent-skills` (`paper-lookup`, 18 scholarly APIs) for reproducible metadata and open-access retrieval.

## 1. Primary API Routing by Intent

| Need | Primary API(s) | Secondary / Disambiguation | Notes |
|---|---|---|---|
| **AI/ML/CS/Math/Physics Preprints** | `arXiv` | `Semantic Scholar`, `OpenAlex` | Always resolve published venue version via DOI before citing preprint only |
| **Multidisciplinary Literature & Institutions** | `OpenAlex` | `Crossref`, `Semantic Scholar`, `ROR` | Inverted-index abstracts require reconstruction; filter `is_retracted:false` |
| **Canonical DOI Metadata & Retractions** | `Crossref` | `OpenCitations` | Notice DOIs use `update-to` pointing to target DOIs; check notice-to-article records, publisher notices & `OpenAlex`/`PubMed`, distinguishing corrections vs retractions (empty result != non-retracted) |
| **AI/ML Conference Reviews & Rebuttals** | `OpenReview` / `Semantic Scholar` | `arXiv` | Useful for verifying camera-ready revisions vs declined submissions |
| **Biomedical / Life Sciences** | `PubMed` / `Europe PMC` | `bioRxiv/medRxiv` (via `Europe PMC`) | `bioRxiv` lacks keyword search; query `Europe PMC (SRC:"PPR")` first |
| **Open-Access Full Text / PDF** | `Unpaywall` | `CORE`, `PMC` | Separate publisher version from accepted manuscript (`oa_status`) |
| **Engineering Journals / Conf Proceedings** | `IEEE Xplore`, `ACM DL`, `Springer`, `ScienceDirect` | `Crossref`, `OpenAlex` | Paywalled full text often returns metadata only—mark `[Abstract-Only]` honestly |

## 2. Critical HTTP-200 Silent Failure Traps
Never treat HTTP `200 OK` as `"valid search result"` without payload schema checks:
1. **`arXiv`:** Malformed query parameters return HTTP `200` with `<opensearch:totalResults>1</opensearch:totalResults>` and an entry titled **`Error`**; unknown field prefixes silently degrade to `all:`.
2. **`Europe PMC`:** Puts application errors (`errCode`) inside HTTP `200` JSON/XML bodies; OA subsets return abstracts cleanly but licensed full-text XML omits `<body>`.
3. **`PMC eFetch`:** Returns well-formed JATS XML with HTTP `200` containing zero `<body>` elements when publisher redistribution is blocked.
4. **`bioRxiv` / `medRxiv`:** Cursor is an **absolute record offset**, not page index (`cursor=0, 100, 200`); mis-stepping skips or repeats batches; no keyword search endpoint exists.
5. **`OpenCitations`:** Returns `200 OK` with empty-like counts (`[{"count": "0"}]`) even on nonexistent DOIs rather than `404`.
6. **`Figshare` / Deposit APIs:** Invalid search query params on `GET /articles?search_for=` can still return `200` ignoring the query!
7. **Untrusted Data & Identifier Hygiene Rule:** Never pass API-returned titles, URLs, or strings into shell commands; validate full identifier syntax requiring a nonempty suffix and excluding whitespace plus C0/DEL/C1 control characters (`^10\.\d{4,9}/[^\s\x00-\x1f\x7f-\x9f]+$`, `^\d{4}\.\d{4,5}(v\d+)?$`), URL-encode safely per endpoint, and verify resolved metadata rather than syntax alone.
