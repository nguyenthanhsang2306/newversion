# V5 Stack Directory Blueprints, Preset Mapping & Templates

Upgraded for V5 canonical presets (`machine-learning`, `continual-learning`, `esp32`, `stm32`, `fpga`, `ai-hardware`, `research`, `paper-writing`, `report-writing`, `academic-study`) with full legacy V4.1 alias compatibility.

## 1. PyTorch / Deep Learning / Continual Learning (`-Preset machine-learning` / `continual-learning`; legacy `dl`)

- **Environment Policy (`uv`-first + Cloud Sync):** Prefer `uv` with `pyproject.toml` (`requires-python = ">=3.11"`, `ruff`, `pytest`) for fast local setup, and export runtime deps via `uv export --no-hashes --no-dev -o requirements.txt` so Kaggle/Colab notebooks install cleanly via `pip`. Preserve existing template `main.py`, `inference.py`, and `src/*.py` untouched.
- **Existing Multi-Branch `main` Guardrail:** If the repository already has a template `main` baseline, **do not** rename `main.py`, `inference.py`, or `src/*.py` (and never add a competing `infer.py`). Fork a clean branch from `main` and add only missing non-breaking folders (`docs/papers/`, `notebooks/`, `tests/`, `pyproject.toml`, `AGENTS.md`).
- **Pure Python Package Opt-In:** Only switch `src/*.py` to nested `src/<package_name>/` (`uv init --package`) when building a distributable Python SDK/CLI library rather than a DL training repo.

```text
<project-root>/
├── .agents/skills/          # [Local-only: .git/info/exclude] Managed by V5 use-skills.ps1 (.agents/installed-skills.json)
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

### Working `.gitignore` Nested Checkpoint Exception
Unignore every parent directory above an allowlisted checkpoint, and place weight wildcards *above* the exception:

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

---

## 2. ESP32 & STM32 Firmware (`-Preset esp32` / `stm32` / `edge-ai`; legacy `embedded`)

Maintain **one** canonical firmware tree per MCU board (`firmware/main_mcu/`) — switch controllers via config headers or Git branches instead of cloning `Project_v1`, `Project_v2` folders side by side:
- **Arduino IDE/CLI:** `<sketch_name>/<sketch_name>.ino` matching directory name.
- **ESP-IDF:** root `CMakeLists.txt`, `main/CMakeLists.txt`, pinned `main/idf_component.yml`, secret-free `sdkconfig.defaults`.
- **STM32CubeMX / STM32CubeIDE:** preserve internal `.ioc`, `.cproject` relative paths, and `/* USER CODE BEGIN/END */` blocks intact.

```text
<project-root>/
├── .agents/skills/          # [Local-only: .git/info/exclude] Managed by V5 use-skills.ps1
├── firmware/
│   ├── main_mcu/            # Canonical STM32CubeIDE / ESP-IDF / PlatformIO project (.ioc kept intact)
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

## 3. FPGA / SystemVerilog & AI-on-FPGA (`-Preset fpga` / `ai-hardware`; legacy `fpga-ai`)

**5-Path Simulator Alignment Rule (Synchronized with `rtl-systemverilog-mentor`):** Anchor `<project-root>/run.do` so relative paths across `(1) pwd`, `(2) vlog rtl/*.sv testbench/*_tb.sv`, `(3) $readmemh("tests/...", ...)`, `(4) -l results/sim.log`, and `(5) results/` match cleanly. For existing repos using `tb/` or `sim/run.do`, keep their directory layout and verify all 5 coupled relative paths before running or editing `*.qsf` / `run.do`.

```text
<project-root>/
├── .agents/skills/          # [Local-only: .git/info/exclude] Managed by V5 use-skills.ps1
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

## 4. Academic Research, Papers & Study (`-Preset research` / `paper-writing` / `report-writing` / `academic-study`; legacy `study`)

```text
<project-root>/
├── .agents/skills/          # [Local-only: .git/info/exclude] Managed by V5 use-skills.ps1
├── sources/                 # Read-only textbooks, scanned PDFs, cited papers
├── notes/                   # Reading notes, outlines, mindmaps/
├── figures/                 # Diagrams, exported charts, screenshots
├── manuscript/              # Active Markdown/LaTeX or working .docx/.pptx draft
├── deliverables/            # Clean versioned exports ready for submission
├── progress.md              # [For study tracks] Topic mastery & evidence-gated weak-spot log
└── AGENTS.md
```

---

## 5. V5 Safe Git Local Isolation & Minimal Templates

V5 `use-skills.ps1` isolates **only** `/.agents/`, `/.agents-tx/`, and `/.domain-kb/` inside local `<git-dir>/info/exclude` (never touching `.gitignore`, skipping duplicates, and blocking unsafe parent/shared writes unless `-AllowParentGitExclude` / `-AllowSharedGitExclude` is set). If the user explicitly wants additional workspace-local docs (`AGENTS.md`, `PROJECT_STATE.md`, `progress.md`, `skills-lock.json`) excluded locally during scaffolding:
1. Run `git ls-files -- AGENTS.md PROJECT_STATE.md progress.md skills-lock.json` first — **warn immediately if any are tracked** (ignore rules never hide already-tracked files!).
2. Append only missing, explicitly approved paths without BOM to `git rev-parse --git-path info/exclude`, then verify via `git check-ignore -v` and `git status --short`.

### Minimal `AGENTS.md` Template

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
Record project-specific truths strictly in that project's `PROJECT_STATE.md` (only update when authorized; **never** store passwords, SSH keys, API tokens, student IDs, or private datasets):
`Topic | Active Decision | Replaces What | Source & Timestamp | Verified Scope | Re-Verify When`
*(If current code state and target goal differ, log both explicitly rather than assuming code already reflects the decision.)*
