# Task Routing, Conflict Precedence & Windows Output Interoperability (V5)

Coordinate V5 report/document skills cleanly on Windows PowerShell 5.1 without loading unnecessary skills or faking visual checks.

## 1. Selective V5 Skill Routing Matrix

| Deliverable / Task Type | Primary Skill | Supporting Skill(s) | Authority Boundary |
|---|---|---|---|
| **Academic, Lab, Capstone & Thesis Reports (`.docx`, `.pdf`, `.md`)** | `academic-report-and-paper-writer` | `docx`, `pdf`, `xlsx`, `scientific-visualization`, `humanizer`, domain skill (`esp32-firmware`, `stm32-firmware`, `rtl-systemverilog-mentor`) | Report writer owns structure, evidence tags, Vietnamese/EN formatting, and numerical parity. |
| **LaTeX Conference / Journal Papers & Camera-Ready Typesetting** | `latex-paper-workflow` | `citation-verification`, `scientific-visualization`, `academic-peer-review` | `latex-paper-workflow` owns `.tex` structure, venue compliance, notation lock, response-PDF typesetting, and build checks. |
| **Confidential Refereeing, Claim Audit & Rebuttal Drafting** | `academic-peer-review` | `scientific-research-methodology`, `citation-verification`, `latex-paper-workflow` | `academic-peer-review` owns referee critique, claim-evidence matrices, and drafting rebuttal arguments cleanly before optional LaTeX formatting. |
| **Presentations, Defense Decks & Speaker Notes** | `pptx` | `scientific-visualization`, `academic-report-and-paper-writer`, `latex-paper-workflow` (Beamer) | `pptx` owns layout mechanics; source skill locks metrics and defense Q&A facts. |
| **Developer Guides & API Docs** | `technical-writing` | `humanizer`, `software-engineering-workflow` | Developer docs prose style applies only when `technical-writing` is Primary. |
| **Team Weekly 3P & Leadership Digests** | `internal-comms` | `humanizer` | Never overwrite append-only hardware `WORKLOG.md` diaries. |
| **Prose AI-Tell Cleanup Only** | `humanizer` | — | Never modifies equations, BibTeX keys, code blocks, or evidence tags. |

## 2. Five-Tier Precedence Hierarchy
1. **Explicit User Request** -> 2. **Rubric / Official Template** -> 3. **Workspace Ground Truth** -> 4. **Primary Skill** -> 5. **Supporting / Third-Party Skill Defaults**.

## 3. Windows PowerShell 5.1 Interoperability & Export Gate

Always probe installed tools before generating conversion scripts:
```powershell
Get-Command python, node, soffice, pdftoppm, pandoc, pdflatex -ErrorAction SilentlyContinue | Select-Object Name, Source
@'
import importlib.util
for m in ["docx", "pptx", "openpyxl", "pypdf", "pdfplumber", "fitz", "reportlab", "defusedxml", "lxml", "PIL"]:
    print(f"{m}: {importlib.util.find_spec(m) is not None}")
'@ | python -
```
- **Bash Translations:** Replace `rm -f` -> `Remove-Item`, `grep` -> `Select-String`, `(cd x && zip ...)` -> Python `zipfile` with relative POSIX `arcname` (excluding directory entries), and `soffice.py` Linux `gcc` socket shims -> direct Windows `soffice --headless --convert-to pdf` when `soffice` is installed.
- **No Hard-Coded Personal Paths:** Use relative paths, `$PSScriptRoot`, `Path(__file__).resolve()`, or `$env:TEMP`.
- **Mandatory Post-Export Gate:** Verify (1) non-zero file size, (2) structural XML / text extraction / Vietnamese UTF-8 survival via `python-docx` / `pymupdf` (`fitz`), and (3) visual page inspection when `soffice` + `pdftoppm` exist; if absent, report `"Structural/text checks passed; visual page rendering not verified (missing soffice/pdftoppm)."`
