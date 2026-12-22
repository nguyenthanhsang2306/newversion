# 4-Stack Directory Blueprints & Reorganization Rules

Synthesized from `kenming/project-scaffold-skill`, `SpecterOps/skills` (`scaffold-python`), `yulonghe97/ystack` (`scaffold`), and `DietrichGebert/ponytail` (minimalist `AGENTS.md` discipline), tailored for hybrid local + cloud GPU research, MCU robotics, FPGA RTL, and academic workspaces.

## 1. PyTorch / Deep Learning & Generative AI (`-Preset dl`)

### Unified Hybrid Blueprint (`uv` Local Rigor + Cloud/Template-`main` Ergonomics)
Combines modern local tooling (`uv`, `pyproject.toml`, `ruff`, `pytest`, `tests/`, `docs/papers/`) with zero-friction research modules and Kaggle/Colab compatibility (`configs/default.yaml`, flat `src/*.py`, single `main.py` & `inference.py`, and synced `requirements.txt`):

- **Environment Policy (`uv`-first + Cloud Sync):** Prefer `uv` with `pyproject.toml` (`requires-python = ">=3.11"`, `ruff`, `pytest`) for fast local setup, and export runtime deps via `uv export --no-hashes --no-dev -o requirements.txt` so Kaggle/Colab notebooks install cleanly via `pip`. If `uv` is absent locally, notify the user and ask before falling back to `python -m venv .venv` + `requirements.txt`.
- **Existing Multi-Branch `main` Guardrail:** If the repository already has a template `main` baseline, **do not** rename `main.py`, `inference.py`, or `src/*.py` (and never add a competing `infer.py`). Fork a clean branch from `main` and add only missing non-breaking folders (`docs/papers/`, `notebooks/`, `tests/`, `pyproject.toml`, `AGENTS.md`).
- **Pure Python Package Opt-In:** Only switch `src/*.py` to nested `src/<package_name>/` (`uv init --package`) when building a distributable Python SDK/CLI library rather than a DL training repo.

```text
<project-root>/
├── .agents/skills/          # [Local-only: .git/info/exclude] Workspace skills via use-skills.ps1 (-Preset dl)
├── configs/
│   └── default.yaml         # [Git] Baseline & ablation experiment YAML configs
├── docs/
│   └── papers/              # [Git by default; .git/info/exclude ONLY if locked skeleton main] arXiv PDFs, notation maps
├── notebooks/               # [Git by default; .git/info/exclude ONLY if locked skeleton main] Kaggle/Colab launchers
├── src/
│   ├── __init__.py          # [Git]
│   ├── dataset.py           # [Git] Dataset & GPU-friendly transform pipeline
│   ├── models.py            # [Git] Network architectures / wrappers
│   ├── engine.py            # [Git] Train / validation loop logic
│   ├── sanity_check.py      # [Git] Overfit-1-batch & loss/gradient sanity checks
│   ├── utils.py             # [Git] Deterministic seeding, logging, checkpoint helpers
│   └── visualize.py         # [Git] Loss curves & prediction plots
├── tests/                   # [Git by default; .git/info/exclude ONLY if locked skeleton main] Fast pytest unit tests
├── data/                    # [Local-only: .gitignore] Raw & processed datasets
├── outputs/                 # [Local-only: .gitignore] Checkpoints, CSV metrics, plots
├── .venv/                   # [Local-only: .gitignore] Local uv virtual environment
├── main.py                  # [Git] Single canonical train / evaluation CLI entrypoint
├── inference.py             # [Git] Single canonical inference entrypoint (no duplicate infer.py)
├── requirements.txt         # [Git] Cloud runtime deps (sync via uv export --no-hashes --no-dev)
├── README.md                # [Git] Project documentation
├── .gitignore               # [Git] Clean public ignores (cache, data, outputs, weights)
├── pyproject.toml           # [Git by default; .git/info/exclude ONLY if locked skeleton main]
├── uv.lock                  # [Local-only or Git per project] Local lockfile
├── PROJECT_STATE.md         # [Local-only or per-repo] Active project decisions (never secrets/PII)
└── AGENTS.md                # [Local-only: .git/info/exclude] Local agent rules
```

### Standard `.gitignore` + Opt-In Dual-View Exclusion
1. **Working `.gitignore` with Nested Checkpoint Exception:** Unignore every parent directory above an allowlisted checkpoint, and place weight wildcards *above* the exception:
   ```gitignore
   __pycache__/
   *.pyc
   .venv/
   .idea/
   .vscode/
   data/
   wandb/
   *.pt
   *.pth
   *.ckpt
   *.safetensors
   *.bak

   # Allowlist a compact reference checkpoint inside ignored outputs/
   outputs/*
   !outputs/checkpoints/
   outputs/checkpoints/*
   !outputs/checkpoints/best_policy.npz
   ```
2. **Worktree-Safe Local Isolation in `info/exclude` (`Windows PowerShell 5.1 / 7`):** `use-skills.ps1` runs this automatically on `-Target` Git workspaces (opt out with `-SkipGitExclude`). Never overwrite existing exclude entries, touch `.gitignore`, auto-untrack `git ls-files` items, or hide `src/`, `tests/`, `docs/`, or `README.md`:
   ```powershell
   $exRel = (git rev-parse --git-path info/exclude).Trim()
   $excludePath = if ([System.IO.Path]::IsPathRooted($exRel)) { $exRel } else { Join-Path (Get-Location).Path $exRel }
   New-Item -ItemType Directory -Path (Split-Path $excludePath) -Force | Out-Null
   $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
   $cur = if (Test-Path -LiteralPath $excludePath) { [System.IO.File]::ReadAllText($excludePath, $utf8NoBom) } else { "" }
   $have = ($cur -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith("#") })
   $rules = @('/.agent/', '/.agents/', '/AGENTS.md', '/PROJECT_STATE.md', '/progress.md', '/skills-lock.json', '/use-skills.ps1') |
       Where-Object { $have -notcontains $_ }
   if ($rules) {
       $sep = if ($cur -and -not $cur.EndsWith("`n")) { "`n" } else { "" }
       [System.IO.File]::WriteAllText($excludePath, $cur + $sep + ($rules -join "`n") + "`n", $utf8NoBom)
   }
   git ls-files -- .agent .agents AGENTS.md PROJECT_STATE.md progress.md skills-lock.json use-skills.ps1  # Warn only if non-empty
   git check-ignore -v -- .agent/ .agents/ AGENTS.md PROJECT_STATE.md progress.md skills-lock.json use-skills.ps1
   git status --porcelain=v1 --untracked-files=all
   ```
3. **Optional Template `main` Pre-Push Hook (When Locking `main`):**
   ```powershell
   $hook = @(
     '#!/bin/sh'
     'while read local_ref local_sha remote_ref remote_sha; do'
     '  if [ "$remote_ref" = "refs/heads/main" ] && [ "${ALLOW_MAIN_PUSH:-0}" != "1" ]; then'
     '    echo "Blocked: push to template main. Use git checkout -b exp/<topic> or ALLOW_MAIN_PUSH=1."'
     '    exit 1'
     '  fi'
     'done'
   ) -join "`n"
   [System.IO.File]::WriteAllText((Join-Path (Get-Location).Path ".git\hooks\pre-push"), "$hook`n")
   ```

---

## 2. STM32 / ESP32 & Sim-to-Real Robotics (`-Preset embedded`)

**Anti-Sprawl & Firmware Structure Rule:** Maintain **one** canonical firmware tree per MCU board (switch PID vs. RL controllers via config headers or Git branches instead of cloning `Project_v1`, `Project_PID`, `Project_RL` folders side by side) and keep framework project layouts distinct:
- **Arduino IDE/CLI:** `<sketch_name>/<sketch_name>.ino` (directory name must match the `.ino` filename).
- **ESP-IDF:** root `CMakeLists.txt`, `main/CMakeLists.txt`, `main/idf_component.yml` (pin component/IDF versions and log commit SHAs), and secret-stripped `sdkconfig.defaults`.
- **STM32CubeIDE:** preserve internal `.ioc` and `.cproject` relative paths intact.

```text
<project-root>/
├── .agents/skills/
├── firmware/
│   ├── main_mcu/            # Canonical STM32CubeIDE / PlatformIO project (.ioc kept intact)
│   └── companion_esp32/     # Optional Wi-Fi / telemetry companion node firmware
├── sim_and_tuning/          # Python/MATLAB RL envs, serial GUI panel, verify_export.py
├── hardware/                # Pinout tables, wiring diagrams, schematics, datasheets
├── docs/
│   ├── WORKLOG.md           # Append-only chronological hardware & tuning log
│   └── reports/             # Weekly/final .docx, .pptx, .pdf deliverables
├── PROJECT_STATE.md         # Current hardware/firmware decisions & verified state
├── .gitignore               # Ignore Debug/, Release/, .pio/, *.elf, *.bin, .report_review_tmp/
└── AGENTS.md
```

---

## 3. FPGA / SystemVerilog & AI-on-FPGA (`-Preset fpga-ai`)

**Simulator 5-Path Alignment Rule (Synchronized with `rtl-systemverilog-mentor`):** Keep `run.do` at `<project-root>/run.do` (invoked from `<project-root>`) so relative paths across `(1) CWD`, `(2) vlog rtl/*.sv testbench/*_tb.sv`, `(3) $readmemh("tests/...", ...)`, `(4) -l results/sim.log`, and `(5) results/` match cleanly. For existing repos using `tb/` or `sim/run.do`, **keep their directory layout** and verify all 5 coupled relative paths from the actual launch `pwd` before running or editing `*.qsf` / `run.do`.

```text
<project-root>/
├── .agents/skills/
├── rtl/                     # Synthesizable .sv modules & packages (*_pkg.sv)
├── testbench/               # Self-checking testbenches (*_tb.sv) [or keep existing tb/]
├── tests/                   # Golden .hex / .mem stimulus & quantized weight vectors
├── quartus/                 # .qpf, .qsf, .sdc (gitignore db/, incremental_db/, output_files/, *.qws)
├── scripts/                 # Python fixed-point Qm.n export & bit-exact parity scripts
├── results/                 # [gitignored] Simulation logs (results/sim.log) & .wlf/.vcd waveforms
├── docs/                    # Datapath diagrams, timing/resource tables, reports/
├── run.do                   # Root ModelSim/Questa batch & GUI simulation script
├── .gitignore               # Ignore work/, transcript, *.wlf, results/, db/, incremental_db/, output_files/
└── AGENTS.md
```

---

## 4. Academic Report, Capstone & Study Workspace (`-Preset research` / `study`)

```text
<project-root>/
├── .agents/skills/
├── sources/                 # Read-only textbooks, scanned PDFs, cited papers
├── notes/                   # Reading notes, outlines, mindmaps/
├── figures/                 # Diagrams, exported charts, screenshots
├── manuscript/              # Active Markdown/LaTeX or working .docx/.pptx draft
├── deliverables/            # Clean versioned exports ready for submission
├── progress.md              # [For study tracks] Topic mastery & evidence-gated weak-spot log
└── AGENTS.md
```

---

## 5. Minimal `AGENTS.md` & `PROJECT_STATE.md` Templates

```markdown
# Workspace Agent Rules

## Core Discipline
1. **Deliverable-First Obedience:** Match the requested output format and scope immediately (direct answer, scoped section edit, read-only audit, or 1-question practice turn) without overriding current instructions with legacy style habits.
2. **Read Scope Before Editing:** Inspect touched files, callers, tests, fixtures, and configs first; protect working baseline parameters and existing structure.
3. **Smallest Complete Change (6-Rung Ladder — stop at the first rung that holds):**
   - (1) *Needs to exist?* Skip unrequested features, options, and wrappers.
   - (2) *Already in codebase?* Reuse existing helpers, components, or patterns.
   - (3) *Stdlib or native platform?* Prefer built-ins over custom implementations.
   - (4) *Installed dependency?* Never add a new dependency for a few lines.
   - (5) *Clear one-liner?* Use it if immediately readable.
   - (6) *Minimum working code:* Deletion beats addition; grep all callers before fixing a shared function.
4. **Never Cut:** Trust-boundary validation, data-loss error handling, security, electrical/hardware safety, or explicit user requirements.
5. **Verify & Track Shortcuts:** Leave one focused test/assert for non-trivial logic; mark deliberate limits `shortcut: <limit>, <when to upgrade>`; end replies stating any unchecked scope.

## Key Paths & Commands
- Stack: <PyTorch-Hybrid-DL | STM32/ESP32 | FPGA-SV | Academic>
- Verify command: `<pytest -q / python -m src.sanity_check | vsim -c -do run.do | build command>`
- Protected / Read-only paths: `<template main baseline | sources/ | *.ioc>`
```

### Per-Project `PROJECT_STATE.md` One-Line Decision Format
Record project-specific truths strictly in that project's `PROJECT_STATE.md` (only update when authorized; **never** store credentials, student IDs, private tokens, or raw chat logs):
`Topic | Active Decision | Replaces What | Source & Timestamp | Verified Scope | Re-Verify When`
*(If current code state and target goal differ, log both explicitly rather than assuming code already reflects the decision.)*
