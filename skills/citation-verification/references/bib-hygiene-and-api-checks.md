# BibTeX Hygiene & Authoritative API Verification Checks

## 1. `.bib` Structural & Formatting Checklist
- **Unique Cite Keys & Deduplication:** Detect duplicate DOIs or identical normalized titles appearing under two keys (e.g., `vaswani2017attention` vs `attention2017`).
- **Brace Protection in Titles:** Wrap uppercase acronyms, model names, and proper nouns in `{...}` (`{ViT}`, `{LoRA}`, `{STM32}`, `{Bayesian}`, `{ImageNet}`) so BibTeX lowercase style files (`IEEEtran`, `plain`) do not corrupt capitalization.
- **No Raw Unescaped LaTeX Symbols:** Escape `&` (`\&`), `%`, `_` inside non-URL title/journal fields; protect UTF-8 accents cleanly for `pdflatex` (`\'`, `\v`) unless targeting `biber`+`xelatex`/`lualatex`.
- **Canonical Entry Types:** Use `@inproceedings` with `booktitle` + `year` + `pages` for conference papers, `@article` with `journal` + `volume` + `number` + `year` + `doi` for journals, and `@misc` with `eprint` + `archivePrefix={arXiv}` + `primaryClass` ONLY for unpublished preprints.

## 2. Authoritative Registry Hierarchy & HTTP-200 Verification Traps
*(Never trust HTTP 200 alone without checking payload semantics.)*

| Registry | Primary Role | Known Trap to Verify |
|---|---|---|
| **Crossref (`api.crossref.org/works/{doi}`)** | Official DOI metadata & Crossref notice queries (`filter=updates:{doi}`) | Preprint DOIs vs publisher DOIs differ; `update-to` lives on the **notice DOI**, not reliably on the retracted article record itself; check `title[0]`, `author`, `type` |
| **arXiv (`export.arxiv.org/api/query?id_list=...`)** | Preprint ID existence & `vN` revision check | Returns `200 OK` with `totalResults=1` + entry title `Error` on malformed query |
| **OpenAlex / Semantic Scholar** | Multidisciplinary search & citation counts | Merged/stale author disambiguation and incomplete `venue` fields; cross-check publisher DOI before finalizing BibTeX |
| **PubMed / Europe PMC** | `PMID` / `PMCID` verification & OA full text | `Europe PMC` puts `errCode` inside `200 OK`; `PMC eFetch` omits `<body>` for restricted publishers |

## 3. Safe Read-Only Python Static Audit (`bibtexparser`-free)
Check duplicate keys, missing required fields (`author`, `title`, `year`), unresolved LaTeX `\cite{}` keys across `.tex` <-> `.bib`, and empty DOIs cleanly via standard-library Python `re`/`pathlib` offline without touching network.
