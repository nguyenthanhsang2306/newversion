# Windows PowerShell 5.1 Context & Token Efficiency Playbook (V5 RC3)

Operational patterns for Windows PowerShell 5.1, `scripts/context_opt.py` (`--format compact|json`), and lossless verification.

## 1. PowerShell 5.1 Patterns That Prevent Retry Bloat

- **Top-Level Directory Exclusion Before Recursion:**
  ```powershell
  $skip = @('.git', '.venv', '__pycache__', 'node_modules', 'outputs', 'db', 'incremental_db', 'build', 'Debug', 'Release')
  Get-ChildItem -LiteralPath . -Directory | Where-Object { $skip -notcontains $_.Name }
  ```
- **Safe Command Chaining & Inline Python:**
  - Use `; if ($LASTEXITCODE -eq 0) { ... }` instead of bash `&&`/`||`.
  - Use `@' ... '@ | python -B -` here-strings instead of `python -c "..."` to avoid PS5.1 double-quote stripping.
- **Batch independent read-only checks into 1 command** so the agent avoids paying a full context replay for each separate tool call.
- **In-Memory Filtering vs Redacted Temp Offload:**
  - Read-only quick triage (never use `-First 40` as a final verification gate since diagnostics can appear later in the log—scan the whole file with `Select-String` or `compress-log --format compact`):
    `Select-String -Path test.log -Pattern "FAIL|ERROR|Warning|exit code|Summary" -Context 1,2`
  - Write-authorized long logs:
    ```powershell
    $raw = Join-Path $env:TEMP ("run_" + [guid]::NewGuid().ToString('N') + ".log")
    python -B ./scripts/context_opt.py compress-log --file build.log --profile gcc --exit-code $LASTEXITCODE --raw-out $raw --format compact
    ```

## 2. Pure-Stdlib Helper CLI (`scripts/context_opt.py`)

Run with `python -B` so zero `__pycache__` directories enter skills or project folders. Pass `--format compact` for agent reading (omit for JSON machine callers):

```powershell
# 0. Optional mode recommendation (do not spawn extra process for obvious small tasks)
python -B ./scripts/context_opt.py recommend --file src/trainer.py --task symbols --format compact

# 1. AST / structural symbol table and exact function extraction
python -B ./scripts/context_opt.py symbols --file src/trainer.py --format compact
python -B ./scripts/context_opt.py symbols --file src/trainer.py --symbol train_epoch --max-lines 100 --format compact

# 2. Hash-only v2 duplicate-read guard and block-delta reading (Turn >= 2)
python -B ./scripts/context_opt.py read-guard --file src/trainer.py --ledger "$env:TEMP\rg.json" --format compact
python -B ./scripts/context_opt.py read-guard --file src/trainer.py --raw --format compact  # numbered full source

# 3. Log compression keeping 100% exit codes, errors, warnings, tracebacks, DOI/BibTeX
python -B ./scripts/context_opt.py compress-log --file sim.log --profile modelsim --exit-code $LASTEXITCODE --format compact
python -B ./scripts/context_opt.py compress-log --file sim.log --full --format compact  # only when full log needed

# 4. Incremental SHA-256 repository scan (skips vendor/build dirs + self ledger)
python -B ./scripts/context_opt.py repo-delta --root . --ledger "$env:TEMP\repo_delta.json" --format compact

# 5. Compact agent handoff packet
python -B ./scripts/context_opt.py handoff-pack --input handoff.json --format compact
```

## 3. Targeted Stack Reads vs High-Burn Exclusions

| Stack | Never Dump Verbatim | Targeted Reads / Quiet Flags |
|---|---|---|
| **PyTorch / ML** | `*.pt`, `*.safetensors`, raw CSV data, full `wandb/` | `configs/*.yaml`, `metrics.csv` (`-Tail 25`), `pytest -q --tb=short` |
| **ESP32 / STM32** | `build/`, `Debug/`, `*.elf`, `*.bin`, full `.map` | `*.ioc`, `sdkconfig.defaults`, `compress-log --profile gcc --format compact` |
| **FPGA / HDL** | `db/`, `work/`, `*.wlf`, `*.vcd`, `*.sof` | `*.qsf`, `*.sta.summary`, `compress-log --profile modelsim --format compact` |
| **LaTeX / Docs / PDFs** | Raw DOCX XML, base64 blobs, full textbooks | Mode `RAW`: preserve equations, derivations, DOIs, BibTeX verbatim |
