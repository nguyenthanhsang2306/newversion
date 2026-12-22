# Per-Folder Study-Workspace Skill Pack Blueprint (`Mode B`)

Generate a self-contained, subject-tailored study workspace (`.agents/skills/<topic>-*`, `AGENTS.md`, `progress.md`, verified `textbook-index.md`, and `read_pdf.py`) with **curated primary sources discovered specifically for that folder**.

## 0. Decision Gate: Dedicated Study Pack vs. Global Skills

| Study Horizon & Scope | Recommended Setup |
| :--- | :--- |
| Short coursework, 1–2 week exam cram, single small homework | Reuse global `first-principles-tutor` + `exam-and-lab-strategist` + a lightweight `progress.md`. |
| Multi-week deep mastery, research track, or full course (textbooks, arXiv papers, sequential labs, multi-session state) | Run **Mode B** below to build a dedicated per-folder **Study Pack**. |

---

## 1. Phase 1: Per-Folder Scope Audit & Live Primary Source Discovery

**Core Rule:** Run a **fresh, folder-specific source hunt** for every study workspace—never paste a generic cross-topic link list.

### Step 1A — Local Inventory & Gap Detection
1. Inspect the workspace directory name, existing files (`.pdf`, `.pptx`, `.ipynb`, `.py`, `.sv`, `.c/.h`, `README.md`, syllabi), and Git status (`git status -s`).
2. Classify what already exists on disk vs. what is missing (e.g., papers present but missing a unifying monograph spine, lecture playlist, or from-scratch lab repo).
3. If the folder is empty and goal, timeframe, or compute constraints are unspecified, ask **1 concise question** before searching.

### Step 1B — 4-Tier Live Search Queries (Date-Anchored)
Construct 4 targeted web searches parameterized by `<FolderTopic>` and `<CurrentYear>`:

| Tier | Target & Cap | Search Query Template | Selection Standard |
| :--- | :--- | :--- | :--- |
| **1. Monograph / Course Spine** | **1 primary text** | `"<FolderTopic>" lecture notes pdf site:edu OR site:arxiv.org` | Open university notes (MIT, Stanford, Berkeley, CMU, ETH, Oxford) or canonical textbook with proofs & exercises |
| **2. Foundational Papers / Manuals** | **2–4 sources** | `"<FolderTopic>" ("tutorial" OR "guide" OR "survey") site:arxiv.org` | Seminal `arXiv` papers + unifying survey/guide (with exact ID/year), or official vendor Reference Manuals (`RMxxxx`/ISA) |
| **3. Structured Lecture Series** | **1–2 playlists** | `"<FolderTopic>" full course lectures (MIT OR Stanford OR Berkeley OR CMU) youtube playlist` | Verified course playlist URL, instructor & year; **never** fabricate playlist IDs, lecture titles, or timestamps |
| **4. Codebases, Labs & Simulators** | **1–2 repos** | `"<FolderTopic>" ("official" OR "from scratch" OR "course labs") site:github.com` | Clean, actively maintained repo runnable on the learner's GPU/toolchain (e.g., Colab/Kaggle T4, Verilator, STM32) |

### Step 1C — Domain-Aware Adaptation Matrix

| Folder Track | Tier 1 & Tier 2 Priority | Tier 4 Lab / Verification Target |
| :--- | :--- | :--- |
| **AI / ML / GenAI / RL** | University course notes (MIT 6.S184, CS229/CS231n/CS336, CS285) + `arXiv` seminal & guide PDFs | Pure PyTorch from-scratch scripts + official reference repo; Colab/Kaggle T4 benchmarks |
| **FPGA / VLSI / Digital Design** | Harris & Harris / Rabaey / course slides + vendor app notes & FPGA datasheets | `HDLBits` / university SystemVerilog labs; ModelSim/Verilator/Yosys testbench parity |
| **Embedded / Control / Robotics** | Control/RTOS notes + MCU Reference Manual (`RMxxxx`) & sensor datasheets | `MuJoCo`/`Gymnasium` Python sim + bare-metal/HAL C firmware repo with timing checks |
| **Systems / Compilers / CUDA** | Top systems syllabus (CMU 15-418, OSTEP) + official ISA / CUDA programming guide | Lab starter repo + microbenchmark suite (`nsight`, `perf`, `valgrind`) |

### Step 1D — Anti-Junk Filter, Provenance Tags & Fetch Etiquette
- **Reject:** SEO listicles, unvetted Medium rewrites, paywalled dead links, and unordered 20+ link dumps. Cap the folder's kit at **4–8 high-signal sources** ordered by study sequence.
- **Provenance Tags (mandatory in `progress.md` and `textbook-index.md`):**
  - `[Local-Verified]` — file is on disk **and** inspected via `read_pdf.py` (exact page citations allowed).
  - `[Online-Verified]` — live URL/title verified via web search (**zero** uninspected page numbers or video timestamps).
  - `[Download Suggested]` — direct `arXiv` / open PDF / GitHub URL ready for user approval.
- **Download Etiquette:** Never silently download large PDFs or clone huge repos. Present explicit fetch one-liners (e.g., `curl.exe -L -o sources/<file>.pdf <url>`) for user approval; once saved locally, run `read_pdf.py --toc` to upgrade the tag to `[Local-Verified]`.

---

## 2. Phase 2: Canonical Per-Folder Study-Workspace Layout

```text
<StudyWorkspace>/
|-- AGENTS.md                            # Always-on persona, canonical notation, hard honesty rules, local skill routing
|-- progress.md                          # N-session syllabus status, progressive labs, Weak Areas Log, Source Inventory
|-- sources/                             # Read-only primary PDFs, vendor manuals, slides
|-- labs/                                # Progressive from-scratch implementations (Colab/Kaggle/RTL/MCU)
`-- .agents/skills/
    |-- <topic>-tutor/
    |   |-- SKILL.md                     # Core 14-section lesson loop & grading rules
    |   |-- references/
    |   |   |-- syllabus-roadmap.md      # N-session breakdown & learning objectives
    |   |   |-- teaching-standards.md    # 10 concept questions, math rigor, Socratic rules
    |   |   `-- textbook-index.md        # Verified PDF page map + cross-paper notation table
    |   `-- scripts/read_pdf.py          # Windows UTF-8 PDF TOC/page/search inspector
    |-- <topic>-lab/                     # (Optional: include if coding/RTL/hardware labs apply)
    |   |-- SKILL.md
    |   `-- references/
    |       |-- projects-spec.md         # Ordered mini-projects & shape/verification specs
    |       `-- debug-checklist.md       # Domain failure modes & diagnostic probes
    `-- <topic>-paper/                   # (Optional: or <topic>-exam/ for exam tracks)
        |-- SKILL.md
        `-- references/reading-rubric.md
```

- **Dual-View Git Local Isolation:** When equipping a Git repository or worktree (manually or via `use-skills.ps1`), append `/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, and `/use-skills.ps1` non-destructively (UTF-8 without BOM, zero duplicates) to the file returned by `git rev-parse --git-path info/exclude`. Never edit shared `.gitignore`, hide `src/`/`tests/`/`docs/`/`README.md`, or auto-untrack `git ls-files` paths (warn only if already tracked). Opt into hiding `sources/*.pdf` via `info/exclude` only if remote `main` must exclude local study PDFs.
- **Routing Rule in `AGENTS.md`:** Prioritize local `.agents/skills/<topic>-*` skills for subject lessons, labs, and paper dissections while keeping global utility skills (`token-budget-guard`, `git-branch-hygiene`) complementary.

---

## 3. Phase 3: Pedagogical, Notation & Honesty Rules for Generated Packs

1. **Language Separation:** Author generated `SKILL.md` and `references/` in concise technical English to save tokens; instruct `AGENTS.md` to teach and reply in the user's preferred language (e.g., Vietnamese explanations retaining canonical English technical terms in parentheses).
2. **Notation Lock:** Choose one canonical convention in `AGENTS.md` and `textbook-index.md` upfront (e.g., $t=0$ noise $\to t=1$ data) and document explicit conversions against conflicting papers.
3. **Deliverable-First Scaling & 14-Section Rigor:** For full multi-session lessons, cover the 10 core questions (`what, used for, why needed, problem solved, origin, derivation, mechanism, system role, alternatives, trade-offs`) in Sections `I`–`XIV` (`<= 1` session per turn). Scale down immediately for narrow single-topic questions (`Purpose -> Tiny Example -> Formula/Shapes -> Code`), return direct answers without quiz friction when asked for copy-ready results, and pivot representations whenever the learner is stuck rather than repeating longer text.
4. **Conditional Socratic Honesty & Privacy:** Withhold Section `XIII` / quiz solutions **only** when the learner asks to practice, self-attempt, or be quizzed one question at a time (each quiz turn emits one complete question with all needed inputs and waits). Pinpoint the exact broken step in flawed answers, log weak spots in `progress.md` **only** from observed mistakes in learner work (never from mere questions), inspect local PDFs via `read_pdf.py` before citing pages, and never store credentials, student IDs, or personal transcripts inside generated skills.

---

## 4. Phase 4: Portable `read_pdf.py` Template

Drop into `.agents/skills/<topic>-tutor/scripts/read_pdf.py` (uses `pymupdf`; fails clearly with install instructions if absent):

```python
"""Inspect local PDF table of contents, page ranges, or search hits safely on Windows."""
import argparse, sys
from pathlib import Path

try:
    import pymupdf
except ImportError:
    print("Missing dependency: run `uv pip install pymupdf` or `pip install pymupdf`.", file=sys.stderr)
    raise SystemExit(1)

WORKSPACE_ROOT = Path(__file__).resolve().parents[4]

def find_default_pdf() -> Path | None:
    for folder in (WORKSPACE_ROOT / "sources", WORKSPACE_ROOT):
        pdfs = sorted(folder.glob("*.pdf")) if folder.exists() else []
        if pdfs:
            return pdfs[0]
    return None

def parse_range(spec: str, total: int) -> tuple[int, int]:
    parts = spec.split("-")
    start = int(parts[0])
    end = int(parts[1]) if len(parts) == 2 else start
    if len(parts) > 2 or start < 1 or end < start or end > total:
        raise ValueError(f"Page range '{spec}' out of bounds (1-{total}).")
    return start - 1, end

def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Inspect local study PDFs.")
    parser.add_argument("--file", type=Path, default=find_default_pdf(), help="Path to PDF")
    parser.add_argument("--toc", action="store_true", help="Print page count and embedded TOC")
    parser.add_argument("--pages", type=str, help="1-indexed page or range, e.g. '14-18'")
    parser.add_argument("--search", type=str, help="Case-insensitive substring search")
    parser.add_argument("--max-hits", type=int, default=20, help="Max search matches")
    args = parser.parse_args()
    if not (args.toc or args.pages or args.search):
        parser.error("Specify at least one of --toc, --pages, or --search.")
    if not args.file or not args.file.exists():
        print(f"PDF not found: {args.file}", file=sys.stderr)
        return 1
    with pymupdf.open(args.file.resolve()) as doc:
        if args.toc:
            print(f"File: {args.file.name} | Total pages: {len(doc)}")
            for lvl, title, page in doc.get_toc() or []:
                print(f"{'  ' * max(0, lvl - 1)}- {title} (p. {page})")
        if args.pages:
            s, e = parse_range(args.pages, len(doc))
            for i in range(s, e):
                print(f"=== PAGE {i + 1} ===\n{doc[i].get_text('text')}")
        if args.search:
            needle, hits = args.search.lower(), 0
            for i in range(len(doc)):
                for line in doc[i].get_text("text").splitlines():
                    if needle in line.lower():
                        print(f"[p. {i + 1}] {line.strip()}")
                        hits += 1
                        if hits >= args.max_hits:
                            return 0
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

---

## 5. Phase 5: Interactive Preview & Verification Gate

1. **Preview First:** Present the folder's **(a) Curated 4-Tier Source Kit (with provenance tags)**, **(b) Proposed Directory Tree**, and **(c) N-Session Roadmap Outline** for user confirmation before writing files.
2. **Verify After Writing:**
   - Run `python .agents/skills/<topic>-tutor/scripts/read_pdf.py --file <pdf> --toc` on every local PDF and record real page numbers in `textbook-index.md`.
   - Confirm every generated `SKILL.md` passes YAML checks, `./references/...` links exist, fences balance, `AGENTS.md` routes cleanly, and inside Git workspaces verify local exclude isolation via `git check-ignore` and `git status --porcelain=v1 --untracked-files=all`.
