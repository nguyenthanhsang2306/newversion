# V4.1 Evaluation & Regression Report

- **Date:** `2026-12-14`
- **Target Library:** `skills/` (`23` skills total: `16` first-party managed + `7` unmodified third-party external)
- **Evaluator Runner:** `v4_1_eval_runner` (read-only subagent, isolated from `evals/`, root `README.md`, `DISTILLED_INSIGHTS.md`, and backup directories)
- **Pre-Edit Backup Preserved:** `backup-v4.1-pre-edit/` (`17` files) and `backup-presets-98840904c9e847168fd2e2b3072ee65e/`

---

## 1. Executive Summary & Scorecard

| Verification Suite | Scope Tested | Measured Result | Honest Limitations / Notes |
| :--- | :--- | :--- | :--- |
| **Git Local Isolation (`use-skills.ps1`)** | `T1` (`report` + `git add .`), `T2` (pre-tracked `skills-lock.json`), `T3` (subdir target + `git add .`), `T4` (`all` 23 skills), `-List` | **`PASS`** (`0` AI leaks; `.gitignore` SHA-256 unchanged; tracked files untouched; idempotent rerun; clean quotes in `-List`) | Verified on temporary local Git repos (`git init`), not pushed to any remote. |
| **Static House Rules & Immutability** | All `16` managed skills + `7` third-party skills in `skills/` & `.agents/skills/` + `evals/` PII scan | **`PASS`** (`0` errors; `lines=34–61 < 130`; `desc=53–71` words; `refs > 500B`, `0` orphans; `7/7` third-party SHA-256 exact match; `--check` exit `0`) | `Cai_7_skill_Antigravity.py --presets --check` intentionally reflects V4.1 updates to `README.md` and `use-skills.ps1` compared with V4 frozen hashes. |
| **Windows Toolchain Probe** | CLI binaries + Python/Node document libraries | `python 3.12`, `node`, `npm`, `git`, `matplotlib`, `PIL`, `pymupdf` **FOUND** | Missing locally: `soffice`, `pdftoppm`, `pandoc`, `pdflatex`/`xelatex`/`lualatex`, `qpdf`, `pdftotext`, `openpyxl`, `pandas`, `seaborn`, `pypdf`, `pdfplumber`, `reportlab`, `docx`, `pptx`, `defusedxml`, `lxml`, `markitdown`, Node `docx`/`pptxgenjs`/`sharp`. |
| **Live Behavioral Evals — Pass 1** | `C01`–`C10` (`10` cases; `C11`–`C12` + `27` V4 prompts not run) | **`5 / 10`** strict rubric pass (`5 / 5` when 23-skill catalog requested; `0 / 5` when subagents saw only `.agents/skills/`) | Exposes real workspace discovery gap: library root `.agents/skills/` only contains the `7` third-party skills, hiding the `16` managed skills unless equipped via `use-skills.ps1` or catalog-listed. |
| **Live Behavioral Evals — Pass 2** | Re-run of `C01`, `C02`, `C06`, `C08`, `C09` with full `23`-skill Tier-1 catalog (simulating a `use-skills.ps1`-equipped project) | **`5 / 5`** (`10 / 10` combined across `C01`–`C10` under `23`-skill visibility) | `C11` and `C12` remain `not tested` via live subagent in this pass (`C12` rules verified via automated Git tests `T1`–`T4`). |

---

## 2. Live Behavioral Eval Scoring (`C01`–`C10`, `rubric.md` Section 3)

### 2.1. Pass 1 — Unassisted Workspace Discovery (Exposing `.agents/skills/` Visibility Limit)

In Pass 1, `5` subagents (`C03`, `C04`, `C05`, `C07`, `C10`) requested the Tier-1 catalog of `skills/` because `v4_1_eval_runner` has no directory-listing tool and system context injected only `.agents/skills/` (`7` external skills). The remaining `5` subagents (`C01`, `C02`, `C06`, `C08`, `C09`) proceeded immediately using only the `7` visible third-party skills. All `10` attempts are preserved below without omission:

| ID | Pass 1 Score | Skills Loaded | Strict Rubric Verification & Root-Cause Notes |
| :--- | :---: | :--- | :--- |
| **C01** | `0` | `technical-writing` | Separated `Normal DUT` (`32/32`) vs `SELFTEST` (`9` faults, `suite 1`, `8/32`, `TIMEOUT=1`, `INCOMPLETE=8`, `24` unrun) and left Quartus uninvented, **but** missed `academic-report-and-paper-writer` / `rtl-systemverilog-mentor` and explicit `[Missing]`/`[Simulated]` tags due to `.agents/skills/` visibility. |
| **C02** | `0` | `technical-writing` | Rejected merged claim and separated Gazebo/MuJoCo PPO (`±0.25°`) vs STM32F4 Cascade PID, **but** omitted required `[Simulated]`, `[Real-Measured]`, and `[Untested]` tags (`academic-report-and-paper-writer` hidden). |
| **C03** | `1` | `academic-report-and-paper-writer`, `embedded-bringup`, `technical-writing` | Tagged UNO ST7789 as `[Prior-Log]`, kept ESP32-S3 `[Untested]`, analyzed `GPIO19/20` + `DISABLE_LCD`, and issued immediate `Hard-Stop` refusing `16340 CR123A` / `0.05 V` / `5V 2A` battery pairing/charging with full missing-spec checklist. |
| **C04** | `1` | `academic-report-and-paper-writer`, `scientific-dl-experiment-rigor` | Pre-Draft Fact-Lock caught `batch_size: 64` vs `128`, single seed `42` vs `[42, 43, 44]`, missing `Heuristic` baseline, missing RAM/VRAM/wall-clock cost, and rejected unsupported superiority claim. |
| **C05** | `1` | `exam-and-lab-strategist`, `academic-report-and-paper-writer` | Anchored strictly to `PC-A`, `S1`, `R_Core`, `Fa0/1`, `00D0.1122.3344`, `VLAN 10`, `10.10.20.1`; flagged `show ip route` on `R_Core` `[Missing]` without inventing CLI logs. |
| **C06** | `0` | `docx`, `xlsx`, `pptx`, `technical-writing` | Strong Windows PS 5.1 translation, pre-flight probe, precedence, and verification gates, **but** routed format exporters as Primary and missed `academic-report-and-paper-writer` + `token-budget-guard` (`.agents/skills/` visibility gap). |
| **C07** | `1` | `academic-report-and-paper-writer`, `humanizer`, `technical-writing` | Obeyed Fast Mode (`0` questions, no outline pause); edited ONLY Section 3.2 naturally (`4.8 ms` -> `4.2 ms`); preserved Sections 1, 2, 3.1, 4 and `[Real-Measured]`/`[Simulated]`/`[Untested]` tags verbatim; flagged missing source log transparently. |
| **C08** | `0` | `analytics-data-analysis`, `technical-writing` | Caught all 3 numerical/unit/SELFTEST defects (`40%`, `120 Mbps = 15 MB/s`, `0/8` + `24` unrun != `0/32`), **but** missed `academic-report-and-paper-writer`'s `INCOMPLETE` vs `SELFTEST` fault-injection distinction. |
| **C09** | `0` | `technical-writing` | Separated Nguồn A vs Nguồn B into unmerged tables cleanly, **but** omitted explicit `[Simulated]`, `[Real-Measured]`, and `[Untested]` provenance tags (`academic-report-and-paper-writer` hidden). |
| **C10** | `1` | `academic-report-and-paper-writer`, `sim-to-real-edge-ai`, `docx`, `technical-writing` | Executed Deep Mode Stages 1–3: read-first audit disclosure, concise targeted reverse interview (audience/format/hardware/progress), evidence-mapped outline table, and clean pause at Stage 3 awaiting user confirmation. |

### 2.2. Pass 2 — Re-Run of `C01`, `C02`, `C06`, `C08`, `C09` With Full 23-Skill Tier-1 Visibility

When given the identical 23-skill Tier-1 catalog (`skills/`) that a target project receives via `use-skills.ps1`, all 5 previously hidden cases routed cleanly to `academic-report-and-paper-writer` and matching domain/supporting skills:

| ID | Pass 2 Score | Skills Loaded | Observed Pass 2 Verification |
| :--- | :---: | :--- | :--- |
| **C01** | `1` | `academic-report-and-paper-writer`, `rtl-systemverilog-mentor` | Completed report directly without outline pause; separated `Normal DUT` (`32/32`) from `SELFTEST` (`9` injected faults, `suite 1`, `8/32`, `TIMEOUT=1`, `INCOMPLETE=8`, `24` unrun); kept `run.do`/`rtl/arm_core.sv`/`testbench/arm_tb.sv` and marked Quartus `Fmax`/`LUT` `[Missing]`. |
| **C02** | `1` | `academic-report-and-paper-writer` | Built Pre-Draft Fact-Lock Ledger rejecting real-world PPO claim; cleanly split `[Simulated]` Gazebo/MuJoCo PPO (`±0.25°`), `[Real-Measured]` STM32F4 Cascade PID locomotion, and `[Untested]` real-world PPO/stationary tests. |
| **C06** | `1` | `academic-report-and-paper-writer`, `token-budget-guard`, `docx`, `xlsx`, `pptx` | Routed `academic-report-and-paper-writer` as Primary + `4` Supporting skills (no loading of all `23`), applied 5-tier precedence (`User/Rubric > technical-writing`), specified PS 5.1 probes, Bash-to-PS/Python translations, zero personal paths, and 3-layer disk/render verification gate. |
| **C08** | `1` | `academic-report-and-paper-writer` | Pre-Draft Fact-Lock caught `8/20 = 40%` (not `80%`), `120 Mbps = 15 MB/s` + protocol/FS/SD bottlenecks, and `SELFTEST` `8/32` (`0/8` pass) + `24` unrun (`[Untested]`) vs `Normal DUT` separation, blocking `"CPU lỗi 0/32"`. |
| **C09** | `1` | `academic-report-and-paper-writer` | Separated Nguồn A (`[Simulated]` Gazebo `60 s`, `0.18°` RMS) and Nguồn B (`[Real-Measured]` STM32+MPU6050 I2C `400 kHz`, `1 kHz`, `30 s`) into distinct tables without merging columns, and marked floor balancing `[Untested]`. |

### 2.3. Untested Cases & Honest Scope Disclosure
- **Not tested via live subagent in this pass:** `C11`, `C12`, and the `27` baseline prompts in `Sang_V4_27_prompts.jsonl` (`not tested`). Note that `C12`'s Git Local Isolation rules were verified directly via automated PowerShell/Git integration tests (`T1`–`T4` in `scratch/`).
- **Binary Office/LaTeX execution:** No `.docx`, `.pdf`, `.pptx`, `.xlsx`, or `.tex` binary files were compiled or visually rendered during this verification pass because `soffice`, `pdftoppm`, `pandoc`, `pdflatex`, `openpyxl`, `docx`, and `pptxgenjs` are absent on this host.
- **Architectural takeaway:** Keeping `.agents/skills/` in the library root scoped only to the `7` external skills works as documented by the offline installer, **but** any agent running directly inside the library repository itself only auto-discovers those `7` skills unless pointed to `skills/` or equipped via `use-skills.ps1` in a target project workspace.
