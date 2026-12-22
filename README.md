# Portable Antigravity Skills Library (`v4.1` Hybrid Edition)

A modular collection of **23 open-standard Agent Skills (`SKILL.md` + `references/`)** distilled from hands-on Computer Engineering coursework, Deep Learning & Generative AI research, Reinforcement Learning Sim-to-Real robotics, Embedded MCU hardware bring-up, Networking & IELTS exam workflows, and SystemVerilog/FPGA design — combined with engineering patterns from [`anthropics/skills`](https://github.com/anthropics/skills), [`obra/superpowers`](https://github.com/obra/superpowers), [`K-Dense-AI/scientific-agent-skills`](https://github.com/K-Dense-AI/scientific-agent-skills), [`undefdev/token-efficiency`](https://github.com/undefdev/token-efficiency), [`muratcankoylan/Agent-Skills-for-Context-Engineering`](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering), [`kenming/project-scaffold-skill`](https://github.com/kenming/project-scaffold-skill), [`SpecterOps/skills`](https://github.com/SpecterOps/skills), [`yulonghe97/ystack`](https://github.com/yulonghe97/ystack), [`blader/humanizer`](https://github.com/blader/humanizer), and [`DietrichGebert/ponytail`](https://github.com/DietrichGebert/ponytail).

> **Why English inside `skills/`?** Writing skills in concise technical English reduces BPE token overhead, aligns 1:1 with `arXiv` / `GitHub` / `OpenReview` / compiler terminology, and stays 100% portable across repositories. Interactive skills automatically match your prompt language (e.g., Vietnamese explanations with English technical terms in parentheses) and obey a **Deliverable-First Intent Gate** before applying pedagogical depth.

---

## 1. Skill Catalog (23 Skills)

| Skill | Category | Core Focus & Key Safeguards | Open |
| :--- | :--- | :--- | :--- |
| `first-principles-tutor` | Learning & Code Study | Deliverable-first routing (exact answers, focused queries, 1-question quiz, representation pivots), 14-section lessons, dry-runs, evidence-gated `progress.md` | [SKILL.md](./skills/first-principles-tutor/SKILL.md) |
| `exam-and-lab-strategist` | Exams, Labs & IELTS | 80/20 textbook triage, Cisco Packet Tracer topology/CLI playbooks, IELTS Reading/Listening evidence rules, oral viva stress tests, lab blueprints | [SKILL.md](./skills/exam-and-lab-strategist/SKILL.md) |
| `paper-dissector-reproducer` | Research Papers | Verified links + access disclosure, notation locks, self-check exercises, cross-paper fairness (`dataset`, split, backbone, memory, compute), rival explanations | [SKILL.md](./skills/paper-dissector-reproducer/SKILL.md) |
| `sota-radar-researcher` | SOTA & Venues | Time-anchored search, 3-step research viability chain (competitors -> confounders -> falsifiable pilot), 4-tier citations, zero venue promises | [SKILL.md](./skills/sota-radar-researcher/SKILL.md) |
| `scientific-dl-experiment-rigor` | DL & Cloud GPUs | Predict-before-run + falsification thresholds, Karpathy sanity checks, budget-matched `Random` + `Heuristic` baselines, `mean ± std`, T4/Unicode fixes | [SKILL.md](./skills/scientific-dl-experiment-rigor/SKILL.md) |
| `rtl-systemverilog-mentor` | RTL & AI-on-FPGA | Latch-free `.sv`, non-vacuous `PASS/INCOMPLETE/FAIL` testbenches, separate `SELFTEST` reporting, 5-point `run.do` path parity, `Qm.n` BRAM tiling | [SKILL.md](./skills/rtl-systemverilog-mentor/SKILL.md) |
| `sim-to-real-edge-ai` | Embedded AI & RL | Decoupled randomization, 5-stage verification separation, `verify_export.py` for model-bearing tasks, chip-matched profiling (`DWT`/timer/`esp_timer`) | [SKILL.md](./skills/sim-to-real-edge-ai/SKILL.md) |
| `embedded-bringup` | Hardware Bring-Up | Arduino/ESP32/STM32 4-tier provenance, electrical & battery hard-stop, SKU vs pinout & USB/UART checks, staged SPI/I2C/display/camera/I2S isolation | [SKILL.md](./skills/embedded-bringup/SKILL.md) |
| `git-branch-hygiene` | Git & Cloud Sync | Non-mutating `git show`/`git diff` (`..` vs `...`), template `main` lock, parent-unignored `.gitignore` exceptions, worktree-safe `info/exclude` isolation (`/skills-lock.json` included), deliverable scoping | [SKILL.md](./skills/git-branch-hygiene/SKILL.md) |
| `plan-first-debugger` | Audit & Debugging | Plan-only obedience (0 edits), 6-axis review, runtime vs disk preservation (`outputs/`), electrical safety hard-stop, 4-phase root-cause debugging | [SKILL.md](./skills/plan-first-debugger/SKILL.md) |
| `academic-report-and-paper-writer` | Writing & Peer Review | Fast vs Deep (4-stage) reporting, conditional reverse interview & outline gate, pre-draft Fact-Lock + sim/real split, skill routing/precedence, Windows export checks | [SKILL.md](./skills/academic-report-and-paper-writer/SKILL.md) |
| `humanizer` | Prose & Editing | 26-pattern AI-tell audit, scope/condition/verification-level lock, voice matching, prose-only File mode, prompt-injection guard | [SKILL.md](./skills/humanizer/SKILL.md) |
| `world-explorer-mental-models` | Macro Exploration | Macro overview scope guard, 6-lens matrix, strict `[Fact]` / `[Inference]` / `[Forecast]` split with falsifiers, two-sided Steelmanning, safe Mermaid | [SKILL.md](./skills/world-explorer-mental-models/SKILL.md) |
| `token-budget-guard` | Context & PowerShell 5.1 | 4-point first-pass log triage, targeted build-summary reads, minimal skill activation, Windows pre-flight & Bash-to-PS/Python rules, tight-quota obedience | [SKILL.md](./skills/token-budget-guard/SKILL.md) |
| `folder-scaffold-organizer` | Project Scaffolding | Preview-first 4-stack layouts, repo-safe `tests/`/`docs/` defaults, worktree-safe `info/exclude` isolation (`/skills-lock.json` included), root `run.do` parity, `AGENTS.md` + `PROJECT_STATE.md` templates | [SKILL.md](./skills/folder-scaffold-organizer/SKILL.md) |
| `skill-architect` | Meta-Skill | 3-tier disclosure, CSO triggers, 5-layer scope separation, contrastive pair evals (`evals/`), per-folder study packs without leaking PII | [SKILL.md](./skills/skill-architect/SKILL.md) |
| `technical-writing` | Mindrally | Technical guides and developer documentation | [SKILL.md](./skills/technical-writing/SKILL.md) |
| `analytics-data-analysis` | Mindrally | Exploration, data checks and visualizations | [SKILL.md](./skills/analytics-data-analysis/SKILL.md) |
| `internal-comms` | Anthropic | Team updates and progress reports | [SKILL.md](./skills/internal-comms/SKILL.md) |
| `pdf` | Anthropic | Read, produce and process PDFs | [SKILL.md](./skills/pdf/SKILL.md) |
| `docx` | Anthropic | Edit Word documents | [SKILL.md](./skills/docx/SKILL.md) |
| `pptx` | Anthropic | Create and edit presentations | [SKILL.md](./skills/pptx/SKILL.md) |
| `xlsx` | Anthropic | Process and format spreadsheets | [SKILL.md](./skills/xlsx/SKILL.md) |

---

## 2. Project Presets (`use-skills.ps1`)

| Preset | Included Skills | Ideal Workspace |
| :--- | :--- | :--- |
| **`bootstrap`** | `folder-scaffold-organizer`, `token-budget-guard`, `git-branch-hygiene` | New projects, tidying messy root folders, setting up `AGENTS.md` + Git baseline |
| **`fpga-ai`** | `rtl-systemverilog-mentor`, `sim-to-real-edge-ai`, `scientific-dl-experiment-rigor`, `exam-and-lab-strategist`, `token-budget-guard` | FPGA accelerators, quantized PyTorch-to-RTL, VLSI/AI hardware lab portfolios |
| **`dl`** | `scientific-dl-experiment-rigor`, `paper-dissector-reproducer`, `sota-radar-researcher`, `git-branch-hygiene`, `token-budget-guard` | PyTorch Vision, LLM post-training, Generative AI, Kaggle/Colab pipelines |
| **`embedded`** | `embedded-bringup`, `sim-to-real-edge-ai`, `plan-first-debugger`, `academic-report-and-paper-writer`, `git-branch-hygiene`, `token-budget-guard` | Arduino/ESP32/STM32 hardware bring-up, display/audio/SPI/I2S, RL Sim-to-Real robotics |
| **`research`** | `paper-dissector-reproducer`, `sota-radar-researcher`, `academic-report-and-paper-writer`, `humanizer` | Paper dissection, literature surveys, reproduction, manuscript drafting, prose polishing |
| **`study`** | `first-principles-tutor`, `exam-and-lab-strategist` | Coursework mastery, Packet Tracer & IELTS prep, 800-page textbook triage, A+ exams & oral vivas |
| **`explore`** | `world-explorer-mental-models`, `sota-radar-researcher`, `first-principles-tutor` | Interdisciplinary macro topics, mental models, sourced mind maps |
| **`meta`** | `skill-architect`, `folder-scaffold-organizer`, `token-budget-guard`, `plan-first-debugger`, `git-branch-hygiene` | Skill maintenance, repo scaffolding, token efficiency, codebase auditing |
| **`office`** | `pdf`, `docx`, `pptx`, `xlsx` | Office documents and PDFs |
| **`report`** | `technical-writing`, `academic-report-and-paper-writer`, `internal-comms`, `docx`, `pdf` | Technical reports and team updates |
| **`analytics`** | `analytics-data-analysis`, `xlsx`, `pptx` | Data analysis and presentation |
| **`all`** | All **23 skills** | Full global or workspace installation |

---

The library contains **23 skills** (`16` first-party managed + `7` verified third-party kept unmodified) stored in **`skills/` as the Single Source of Truth**. In this repository workspace, Antigravity activates skills directly from `skills/` via [`.agents/skills.json`](./.agents/skills.json) with **zero duplicate copies** in `.agents/skills/` (note: Antigravity's workspace scanner skips NTFS Junctions under `.agents/skills/`, so `.agents/skills.json` is the verified deduplicated mechanism). Select a targeted preset for each external target project instead of loading all 23 skills by default.

---

## 3. Skill Routing & Conflict Precedence

| Task Domain | Primary Skill | Supporting Skill(s) |
| :--- | :--- | :--- |
| **Academic / Lab / Capstone Reports & Papers** | `academic-report-and-paper-writer` | Domain skill (`rtl-systemverilog-mentor`, `embedded-bringup`, `sim-to-real-edge-ai`, `scientific-dl-experiment-rigor`, `exam-and-lab-strategist`), `humanizer`, `technical-writing` (architecture prose), `docx`/`pdf`/`pptx`/`xlsx` |
| **Developer Tutorials, API & Architecture Docs** | `technical-writing` | `academic-report-and-paper-writer` (verified logs), `humanizer` |
| **Weekly 3P Updates & Internal Comms** | `internal-comms` | `humanizer`, `academic-report-and-paper-writer` *(never overwrite append-only `WORKLOG.md`)* |
| **Tabular EDA & Statistical Charts** | `analytics-data-analysis` | `xlsx`, `pptx` |
| **AI / ML / DL / RL Experiments** | `scientific-dl-experiment-rigor` | `analytics-data-analysis`, `academic-report-and-paper-writer`, `paper-dissector-reproducer` |
| **Prose Editing & AI-Tell Cleanup** | `humanizer` | Pairs with `academic-report-and-paper-writer` or `technical-writing` without changing facts/units |
| **Physical Office File Mechanics (`.docx`/`.pdf`/`.pptx`/`.xlsx`)** | `docx`, `pdf`, `pptx`, `xlsx` | `token-budget-guard` (Windows pre-flight, PowerShell/Python conversion, disk/render verification) |

**Conflict Precedence Hierarchy:** `Explicit User Request > Active Rubric & Template > Verified Project Ground Truth > Primary Skill > Supporting / Third-Party Defaults`. Full matrix and Windows PowerShell 5.1 export rules live in [skill-routing-and-windows-export.md](./skills/academic-report-and-paper-writer/references/skill-routing-and-windows-export.md).

## 4. Quick Start (Windows PowerShell 5.1 vs. PowerShell 7+)

Run commands from the library root directory. For external workspaces, Antigravity discovers skills from `<workspace>\.agents\skills\` (or `.agents\skills.json`) and globally from `%USERPROFILE%\.gemini\config\skills\`. Inside this library workspace itself, `skills\` remains the single source of truth and duplicate copy installs into `.agents\skills\` are blocked by `use-skills.ps1`:

### Windows PowerShell 5.1 (`powershell.exe`)
```powershell
# List all 23 skills and 12 presets
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -List

# Preview installation safely without writing files (-Preview or -WhatIf)
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset embedded -Target "<Path\To\Project>" -Preview

# Install a preset into a project workspace (same-volume SHA-256 staged copy + automatic Git Local Isolation in info/exclude)
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset fpga-ai -Target "<Path\To\FpgaProject>"
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset dl -Target "<Path\To\DlProject>"

# Opt out of automatic .git/info/exclude isolation when installing into a Git workspace
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Preset study -Target "<Path\To\Project>" -SkipGitExclude

# Install specific skills only
powershell -NoProfile -ExecutionPolicy Bypass -File .\use-skills.ps1 -Skills first-principles-tutor,embedded-bringup -Target "<Path\To\Project>"

# Offline installer for the 7 external skills (populates skills\ only and updates .agents\skills.json without duplicating files)
python .\Cai_7_skill_Antigravity.py --check
```

### PowerShell 7+ (`pwsh`)
```powershell
pwsh -NoProfile -File ./use-skills.ps1 -List
pwsh -NoProfile -File ./use-skills.ps1 -Preset embedded -Target "<Path/To/Project>" -Preview
```

---

## 5. Companion Files
- [use-skills.ps1](./use-skills.ps1) — Cross-compatible Windows PowerShell 5.1 / PowerShell 7+ installer supporting `-Preset`, `-Skills`, `-Target`, `-Global`, `-Link`, `-Force`, `-SkipGitExclude`, `-Preview` (`-WhatIf`), `-List` (quote-stripped summaries), source/destination validation, `ShouldProcess`, same-volume SHA-256 staged copies, automatic rollback on `-Force` overwrite failure, and worktree-safe Git Local Isolation (`git rev-parse --git-path info/exclude` appending `/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, `/use-skills.ps1`, verified via `git check-ignore` + `git status`).
- [DISTILLED_INSIGHTS.md](./DISTILLED_INSIGHTS.md) — Engineering rationale documenting the workflow lessons and multi-skill routing patterns distilled into this 23-skill V4.1 library (`16` managed + `7` verified third-party).
#   n e w v e r s i o n  
 #   n e w v e r s i o n  
 