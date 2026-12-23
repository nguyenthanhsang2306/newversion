---
name: folder-scaffold-organizer
description: Use when bootstrapping clean directory layouts, AGENTS.md/PROJECT_STATE.md templates, or reorganizing repositories. Not for writing firmware, SKILL.md, or auditing V5 installer/preset compatibility (use skill-architect).
---

# Folder Scaffold & Workspace Organizer (V5)

Bootstrap clean, non-destructive directory structures, minimal `AGENTS.md` / `PROJECT_STATE.md` templates, local `.git/info/exclude` isolation, and V5 preset mappings across **ML/DL, Embedded (ESP32/STM32), FPGA RTL, and Academic/Research** projects.

**Sibling Boundaries:**
- Authoring/auditing `.agents/skills/*/SKILL.md` or Study Pack skill packs -> `skill-architect`.
- Managing multi-branch PR/commit history -> `git-branch-hygiene`.

## The 4 Non-Negotiable Iron Laws

1. **Inspect Before Touching:** Map existing branches, configs, Makefiles/`CMakeLists.txt`, `*.ioc`, `run.do`, and relative imports **before** creating or moving any file. Keep existing template `main` entrypoints (`main.py`, `inference.py`, `src/*.py`, `*.ioc`) intact unless asked to refactor.
2. **Scoped Surgical Scaffolding:** Never move files referenced by live build/test scripts unless updating all callers and re-verifying build/sim paths end-to-end.
3. **One Canonical Implementation Tree (Zero Project-Clone Sprawl):** Switch variants/experiments via `configs/*.yaml` or Git branches—never duplicate `Project_v1`, `Project_PID`, `Project_RL` folders side by side.
4. **Local Git Isolation Outside Shared `.gitignore`:** Notice `use-skills.ps1` appends **only** `/.agents/` and `/.agents-tx/` into local `<git-dir>/info/exclude`. When bootstrapping a repo with additional personal files (`AGENTS.md`, `PROJECT_STATE.md`, `progress.md`), run `git ls-files` first (never promise `.gitignore` or `info/exclude` hides already-tracked files!), add only user-approved untracked rules, and verify via `git check-ignore -v` + `git status --short`.

## Workflow

### Step 1: Classify Project Stack & Recommended V5 Preset
Match the workspace to the canonical blueprint in [four-stack-blueprints.md](./references/four-stack-blueprints.md) and recommend installing **ONLY** the needed V5 preset (`primary` + `required_safety_deps` default) via `use-skills.ps1`:
- **PyTorch / Continual Learning / CV:** `-Preset machine-learning` (`dl`), `-Preset continual-learning`, or `-Preset computer-vision`
- **ESP32 / STM32 / Edge AI:** `-Preset esp32`, `-Preset stm32`, or `-Preset edge-ai` (`embedded`)
- **FPGA / AI Accelerator:** `-Preset fpga` or `-Preset ai-hardware` (`fpga-ai`)
- **Academic Papers / Reports / Study:** `-Preset paper-writing`, `-Preset report-writing`, `-Preset research`, `-Preset academic-study`

### Step 2: Generate Clean Scaffold, Minimal `AGENTS.md` & `PROJECT_STATE.md`
Follow the 6-Rung Minimalist Coding Ladder and templates inside [four-stack-blueprints.md](./references/four-stack-blueprints.md); verify `.git/info/exclude` with `git check-ignore -v` and `git status -s` (`no unexpected untracked/tracked drift`).
