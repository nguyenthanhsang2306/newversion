# Per-Folder Study-Workspace Skill Pack Blueprint (`Mode B` — V5)

Generate a self-contained, subject-tailored study workspace (`.agents/skills/<topic>-*`, `AGENTS.md`, `progress.md`, verified `textbook-index.md`, and `read_pdf.py`) with **curated primary sources discovered specifically for that folder**.

## 0. Decision Gate: Dedicated Study Pack vs. Library Presets
- Short coursework / 1-2 week cram -> use V5 presets `academic-study` or `exam-preparation` (pass **`-IncludeSupporting`** if you want both `first-principles-tutor` and `exam-and-lab-strategist` installed together).
- Multi-week full course / deep research track (textbooks, sequential labs, long state) -> build a dedicated **Study Pack** below.

## 1. Phase 1: Per-Folder Audit & 4-Tier Live Discovery
Inspect workspace files (`*.pdf`, `*.pptx`, `*.ipynb`, code) first. If empty and track unspecified, ask 1 concise clarifying question. Otherwise curate **4-8 high-signal open sources** tagged strictly:
- `[Local-Verified]` (inspected via `read_pdf.py`), `[Online-Verified]` (verified live URL/instructor/year without fake video timestamps), `[Download Suggested]` (explicit `curl.exe` command requiring user confirmation).

## 2. Phase 2: Study-Workspace Layout & Local Git Isolation
```text
<StudyWorkspace>/
|-- AGENTS.md, progress.md, sources/, labs/
`-- .agents/skills/<topic>-{tutor,lab,paper}/
    |-- SKILL.md, references/{syllabus-roadmap,teaching-standards,textbook-index}.md
    `-- scripts/read_pdf.py
```
Generated project-local `<topic>-{tutor,lab,paper}` skills stay user-owned custom local skills under `.agents/skills/` (never auto-registered in the central V5 library ledger unless added and validated via `skills-manifest.json`). Keep project-local `.agents/` isolated via `<git-dir>/info/exclude` (`use-skills.ps1` updates only its own `/.agents/` and `/.agents-tx/` exclusions; inspect `git ls-files` and `git check-ignore` cleanly for extra files). Author skills in crisp English while setting `AGENTS.md` to teach in bilingual EN/VI when requested.

## 3. Portable `read_pdf.py` Script Template
Use `pymupdf` (`fitz`) with UTF-8 Windows console handling (`sys.stdout.reconfigure(encoding="utf-8", errors="replace")`), failing clearly if `pymupdf` is missing (`uv pip install pymupdf`). Support `--file`, `--toc`, `--pages START-END`, and `--search QUERY --max-hits N` before citing any textbook page number.

## 4. Verification Gate
Preview curated source kit + folder layout + syllabus roadmap first. After writing, run `read_pdf.py --toc`, validate YAML/fences/`./references/` links, and check `git check-ignore` cleanly.
