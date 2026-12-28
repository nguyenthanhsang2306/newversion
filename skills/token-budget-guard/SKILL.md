---
name: token-budget-guard
description: Use for tight-quota summaries, noisy build/test logs, large-repo or repeated reads, or compact handoffs to cut tokens without losing errors, formulas, or checks. Prefer direct reads on small tasks. Not for editing skill metadata.
---

# Token Budget Guard — Adaptive Context Optimization (V5 RC3)

Minimize **total tokens-to-verified-result**. Every extra tool call replays context—**batch independent reads into one command** and default to `DIRECT`.

**Do NOT** read `./scripts/context_opt.py`, [protocols](./references/token-optimization-protocols.md), or [playbook](./references/powershell51-context-playbook.md) to check flags; all syntax is below.

## 1. Adaptive Mode Gate (Empirical Break-Even)

Thresholds calibrated offline in `rc3_threshold_sweep.json` (compact stdout + 260 B CLI overhead, 100% signal retention):

| Mode | When to Use | Exact Command (Zero `--help` Probing) |
|---|---|---|
| **DIRECT** *(default)* | Files/logs `< 50` lines or `< 2.3 KB`, known line/pattern, repos `< 60` clean (`< 20` cluttered) or 1st-turn clean listing | Native `Select-String`, `Get-Content -TotalCount/-Tail`, or top-level dir filter excluding `.git,.venv,__pycache__,node_modules,build,outputs,db,work` |
| **COMPACT** | Symbols/outline (`>= 50`L / `2.3 KB`) or compact handoff | `python -B .agents/skills/token-budget-guard/scripts/context_opt.py symbols --file <p> [--symbol <n>] --format compact` or `handoff-pack --input <j> --format compact` |
| **COMPRESSED** | Noisy build/test/sim logs (`>= 50`L / `2.3 KB`) | `python -B .agents/skills/token-budget-guard/scripts/context_opt.py compress-log --file <p> --profile auto\|pytest\|gcc\|modelsim\|generic --exit-code $LASTEXITCODE --format compact` |
| **INCREMENTAL** | **Repeated** reads (`turn >= 2`) w/ ledger (`>= 50`L file; `>= 60` clean or `>= 20`+clutter repo files) | `read-guard --file <p> --ledger "$env:TEMP\rg.json" [--start S --end E] --format compact` or `repo-delta --root <d> --ledger "$env:TEMP\rd.json" --format compact` |
| **RAW** | Research, LaTeX equations, DOIs/BibTeX, math derivations, explicit depth/verbatim requests | Read directly verbatim; **never** compress or truncate |

- **Auto Context Levels (`plan-context`):** `DIRECT` (short Q&A) | `TARGETED` (single bug/exercise -> `read-headings`, `failure-first`) | `MULTI_SOURCE` (cross-doc/multi-file) | `DEEP` (full research/architecture); auto-selected without requiring mode flags.
- **No extra `recommend` call** for obvious cases.
- **No blind `--full`:** `INSUFFICIENT_EVIDENCE` means noise was omitted without `--raw-out`; rerun `--full` (or `--raw-out "$env:TEMP\raw.log"`) **only** when needed evidence is missing or requested.

## 2. Non-Negotiable Quality & Privacy Gate

1. **Never skip checks:** Never omit tests, security/privacy checks, errors, warnings, or real exit codes (`$LASTEXITCODE`).
2. **Never degrade math/research:** Keep equations, derivations, DOIs, BibTeX, caveats, and detailed explanations verbatim.
3. **Privacy & PS 5.1 hygiene:** Use `;` (never `&&`/`||`). Keep v2 hash-only ledgers (zero `snapshot_lines`); never overwrite `--file` with `--raw-out`; never leak legacy snapshots. **Best-effort redaction (`strict` default) applies to BOTH JSON and compact**; `--redaction-mode diagnostic` or `--raw-source` (unredacted `read-guard`/`symbols` only, cannot combine with `--redaction-mode`) are explicit opt-ins. `--path-mode relative` (default) hides usernames/external dirs (`basename`/`absolute` opt-in). Separate `chars/4` heuristics from runtime JSONL (`input`, `cached`, `uncached = input - cached`, `output`).
