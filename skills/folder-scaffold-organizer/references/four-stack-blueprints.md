# V5 Stack Directory Blueprints, Preset Mapping & Templates

Upgraded for V5 canonical presets (`machine-learning`, `continual-learning`, `esp32`, `stm32`, `fpga`, `ai-hardware`, `research`, `paper-writing`, `report-writing`, `academic-study`) with full legacy V4.1 alias compatibility.

## 1. PyTorch / Deep Learning / Continual Learning (`-Preset machine-learning` / `continual-learning`)
- **Environment:** `uv` + `pyproject.toml` + synced `requirements.txt` (`uv export --no-hashes --no-dev`) for cloud T4 notebooks; preserve existing template `main.py` / `inference.py` / `src/*.py` untouched.
- **Canonical Tree:** `.agents/skills/` (`.agents/installed-skills.json` ownership tracked cleanly by V5 `use-skills.ps1`), `configs/`, `docs/papers/`, `notebooks/`, `src/{__init__,dataset,models,engine,sanity_check,utils,visualize}.py`, `tests/`, `data/` (gitignored), `outputs/` (gitignored), `.gitignore`, `AGENTS.md`, `PROJECT_STATE.md`.

## 2. ESP32 & STM32 Firmware (`-Preset esp32` / `stm32` / `edge-ai`)
- Maintain **one** canonical firmware tree (`firmware/main_mcu/`)—never clone `Project_v1`, `Project_v2` folders:
  - **Arduino:** `<sketch>/<sketch>.ino` matching directory name.
  - **ESP-IDF:** root `CMakeLists.txt`, `main/CMakeLists.txt`, pinned `idf_component.yml`, secret-free `sdkconfig.defaults`.
  - **STM32CubeMX:** keep `.ioc` + `.cproject` paths + `/* USER CODE BEGIN/END */` blocks intact.
- Include `hardware/` (pinouts/datasheets), `docs/WORKLOG.md` (append-only hardware log), `sim_and_tuning/`.

## 3. FPGA / SystemVerilog & AI-on-FPGA (`-Preset fpga` / `ai-hardware`)
- **5-Path Simulator Alignment:** Anchor `<root>/run.do` so `(1) pwd`, `(2) vlog rtl/*.sv testbench/*_tb.sv`, `(3) $readmemh("tests/...")`, `(4) -l results/sim.log`, and `(5) results/` agree cleanly (keep `tb/` if already used).
- Include `rtl/`, `testbench/`, `tests/` (golden `.hex`), `quartus/` (`.qpf/.qsf/.sdc`, gitignore `db/`, `incremental_db/`, `output_files/`), `scripts/`, `results/`.

## 4. Academic Research, Papers & Study (`-Preset research` / `paper-writing` / `report-writing` / `academic-study`)
- Layout: `.agents/skills/`, `sources/` (read-only PDFs), `notes/`, `figures/`, `manuscript/` (`LaTeX` or `.docx`), `deliverables/`, optional `progress.md`.

## 5. Git Local Isolation (`git rev-parse --git-path info/exclude`) & Minimal Templates
V5 `use-skills.ps1` isolates **only** `/.agents/` and `/.agents-tx/` inside local `<git-dir>/info/exclude` (never touching `.gitignore`, skipping duplicates, and blocking unsafe parent/shared writes by default). If the user explicitly wants additional workspace-local docs (`AGENTS.md`, `PROJECT_STATE.md`, `progress.md`, `skills-lock.json`) excluded locally during scaffolding:
1. Run `git ls-files -- AGENTS.md PROJECT_STATE.md progress.md` first — **warn immediately if any are tracked** (ignore rules never hide already-tracked files!).
2. Append only missing, explicitly approved paths without BOM, then verify via `git check-ignore -v` and `git status --short`.
Keep `AGENTS.md` crisp (`Deliverable-first`, `6-Rung Ladder`, `Verify & mark shortcuts`) and log project decisions cleanly in `PROJECT_STATE.md`:
`Topic | Active Decision | Replaces What | Source & Timestamp | Verified Scope | Re-Verify When`
*(Never store passwords, SSH keys, API tokens, or private datasets in repo templates.)*
