---
name: folder-scaffold-organizer
description: >-
  Bootstrap clean project directory structures, lightweight AGENTS.md and
  PROJECT_STATE.md rules, and non-destructive reorganization plans for PyTorch/DL,
  STM32/ESP32 firmware, FPGA/SystemVerilog, and academic report workspaces, then
  recommend matching use-skills.ps1 presets. Use when starting a repository, adding
  a lab slice, or tidying folders. Do NOT use for Git branch merges, OS temp-disk
  cleanup, or authoring skill definitions.
---

# Folder Scaffold & Workspace Organizer

Design predictable, clutter-free project layouts across AI, Embedded, FPGA, and Academic workspaces without breaking template `main` baselines, repo-tracked `tests/`/`docs/`, or IDE/simulator paths.

> [!CAUTION]
> **The 4 Iron Laws:**
> 1. **Interactive Tree Preview First:** Display an annotated ASCII tree (plus a file-move table when tidying existing folders) and wait for user approval before creating or moving files.
> 2. **Scope-Safe Git Local Isolation:** Keep shared code, `src/`, `tests/`, `docs/`, and `README.md` tracked cleanly (never modify `.gitignore` for personal AI tools). Installing skills via `use-skills.ps1` automatically appends `/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, and `/use-skills.ps1` non-destructively to `git rev-parse --git-path info/exclude` (worktree-safe, duplicate-free, tracked-file warning without untracking, opt-out via `-SkipGitExclude`). Opt into hiding `tests/`, `docs/`, `pyproject.toml`, and `notebooks/` **only** when preserving a locked starter-skeleton `main` repo.
> 3. **Structure Over Fabricated Detail:** Create clean folders, `.gitignore`, `AGENTS.md`, and minimal purpose stubs—never invent fake experimental results, unverified decisions, or bloated boilerplate.
> 4. **IDE & Simulator Path Safety:** Check `.ioc`, `.cproject`, `.qsf`, `run.do`, and `$readmemh` relative paths before moving files; preserve existing repo conventions (`tb/` vs `testbench/`, `sim/run.do` vs root `run.do`) unless refactoring is approved.

## Operating Modes

1. **Full-Project Bootstrap:** Initialize stack directories, `.gitignore`, `README.md`, `AGENTS.md` (*deliverable-first adherence, read scope/callers first, 6-rung minimalist coding ladder, never-cut safety/calibration guardrails, 1-test rule*), and an optional `PROJECT_STATE.md` decision tracker (updated only when permitted; zero credentials/PII).
2. **Slice / Module Mode:** Add an isolated experiment config, `notebooks/`/`tests/` layer, or `labs/labXX/` module into an existing project without polluting root.
3. **Clutter Reorganization Mode:** Separate active source code, read-only references, generated build artifacts, and deliverables into a staged, non-destructive move plan (or list clean deliverables without deleting when asked for submission scope).

## 4-Stack Blueprints & `use-skills.ps1` Preset Mapping

Load [four-stack-blueprints.md](./references/four-stack-blueprints.md) for full ASCII trees, hybrid `uv` + Kaggle/Colab setup, working `.gitignore` checkpoint exceptions, and `AGENTS.md` / `PROJECT_STATE.md` templates. Always finish by recommending only the matching PowerShell 5.1/7 preset (`office`, `report`, `analytics`, or stack-specific below—never load all 23 skills by default):

| Detected Stack | Canonical Layout Pillars | Recommended `use-skills.ps1` Preset |
| :--- | :--- | :--- |
| **1. PyTorch / DL & GenAI** | `configs/`, flat `src/*.py`, `main.py`, `inference.py`, `requirements.txt`, `tests/`, `docs/papers/`, optional `notebooks/` + `uv` `pyproject.toml` | `-Preset dl` |
| **2. STM32 / ESP32 / Robotics** | `firmware/<board>/` (1 canonical tree; branches for variants), `sim_and_tuning/`, `hardware/`, `docs/reports/` | `-Preset embedded` |
| **3. FPGA / SystemVerilog** | Root `run.do` (or preserve existing `sim/run.do`), `rtl/`, `testbench/` (or existing `tb/`), `tests/`, `quartus/`, `results/`, `docs/` | `-Preset fpga-ai` |
| **4. Academic Report / Study** | `sources/` (read-only PDFs), `notes/` (`mindmaps/`), `figures/`, `manuscript/`, `deliverables/` | `-Preset research` *(or `report` / `office` / `analytics` / `study`)* |

```powershell
powershell -ExecutionPolicy Bypass -File "<skills-repo>\use-skills.ps1" -Preset <preset> -Target "<WorkspacePath>" -Preview
```

## Verification Gate

After scaffolding or reorganizing: inspect `Get-ChildItem`, check `git status --porcelain=v1 --untracked-files=all` (and `git diff --name-status main` if multi-branch), verify `.gitignore` exceptions and local AI exclude rules (`/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, `/use-skills.ps1`) with `git check-ignore`, and confirm entrypoints (`pytest -q`, `python main.py --help`, `run.do`, or `.qsf` file paths) resolve cleanly.
