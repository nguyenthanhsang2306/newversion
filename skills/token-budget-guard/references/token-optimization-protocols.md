# Token Optimization Protocols & Adaptive Mode Spec (V5 RC3)

Technical design reference for `token-budget-guard` V5.0 RC3 and `scripts/context_opt.py`.

## 1. Five Adaptive Modes & Empirical Break-Even Thresholds

Thresholds are calibrated strictly from offline deterministic sweep data (summary table below; detailed raw sweep JSON archives live in the external verification record outside standalone single-skill installs). Calibration uses compact plain-text stdout + `260 B` estimated CLI invocation overhead, `>= 10%` net byte savings vs `DIRECT` read. When actual byte size is known (`bytes_size` / file stat), `recommend_mode()` falls back to `DIRECT` whenever the estimated optimized mode bytes are `>= direct`. **Note:** byte/`chars/4` thresholds calibrate CLI overhead only and are NOT claims about live LLM billed token savings.

| Workload Type | Measured Break-Even Point | Sample Mode Bytes (incl. 260 B CLI) | Direct Baseline Note |
|---|---|---:|---|
| `symbols` outline/span | `(>= 50` lines `OR >= 2,330 B)` `AND > 1,497 B` *(when bytes known)* | `1,497 B` | `(< 50L AND < 2,330 B) OR` known bytes `<= 1,497 B` -> `DIRECT` |
| `compress-log` | `(>= 50` lines `OR >= 2,293 B)` `AND > 1,808 B` *(when bytes known)* | `1,808 B` | `(< 50L AND < 2,293 B) OR` known bytes `<= 1,808 B` -> `DIRECT` |
| `read-guard` (Turn >= 2 + ledger) | `(>= 50` lines `OR >= 2,330 B)` `AND > 1,264 B` *(when bytes known)* | `1,264 B` *(50L 1-edit)* | Turn 1 without ledger always loses `11%–22%` -> `DIRECT` |
| `repo-delta` (Turn >= 2 + ledger) | `>= 60` clean files `OR` (`>= 20` source `AND >= 45` excluded clutter) | `325 B` | Single-turn clean listing (`1,079 B` vs `1,387 B` baseline) -> `DIRECT` |
| `handoff-pack` | `(>= 50L OR >= 2,330 B) AND > 505 B` *(when bytes known)* | `505 B` *(245 B md + 260 B)* | Smaller payloads -> `DIRECT` |

| Mode | Trigger Rule (`recommend_mode`) | Helper Used? | Key Safety Invariant |
|---|---|---|---|
| **DIRECT** *(default)* | `(< 50` lines `AND < 2,330 B` source / `< 2,293 B` log`)`, known bytes `<=` mode overhead, Turn-1 `read` without ledger, small repo (`< 60` clean / `< 20` source or `< 45` clutter), or single-turn clean repo listing | No (`use_context_opt=false`) | Avoids paying CLI + tool-call replay overhead on small tasks |
| **COMPACT** | `symbols` (`>= 50`L `OR >= 2,330 B`, `AND` known bytes `> 1,497 B`), `handoff` (`>= 50`L `OR >= 2,330 B`, `AND` known bytes `> 505 B`), or multi-turn / cluttered initial `repo-delta` baseline | Yes (`--format compact`) | Strips indented JSON wrapper (`-19%` to `-76%` bytes) while keeping headers, line numbers, decorators, and secret redaction |
| **COMPRESSED** | Noisy build/test/sim logs (`>= 50`L `OR >= 2,293 B`, `AND` known bytes `> 1,808 B`) | Yes (`compress-log --format compact`) | Preserves recognized diagnostic classes (exit codes, English/Vietnamese errors & warnings, ESP-IDF `E/W (ts)`, `[ERR]`/`[WRN]`, chained tracebacks, LaTeX, DOI, BibTeX); use `--raw-out` / `--full` for complete recovery |
| **INCREMENTAL** | Repeated reads (`repeat_count >= 2` `AND` `has_ledger=True`): file (`>= 50`L `OR >= 2,330 B`, `AND` known bytes `> 1,264 B`) or repo (`>= 60` clean `OR` (`>= 20` source `AND >= 45` clutter)) | Yes (`read-guard` / `repo-delta --format compact`) | Strict nested hash-only v2 ledger validation (refuses non-ledger files, invalid nested `files`/`repo_files` entries, bool `schema_version`, relative `repo_root`, zero `snapshot_lines`); `repo-delta` validates `repo_root`, skips `.agents-tx`, and fails closed on `lstat`/`PermissionError` or walk errors without mutating ledger |
| **RAW** | `needs_verbatim=True`, `is_research_or_math=True`, or `task_kind="research"` | No (`use_context_opt=false`) | Never compresses or truncates equations, derivations, DOIs, BibTeX, or requested full explanations |

## 2. Strategy Matrix & Actual Implementation Status (RC3)

| # | Strategy | Local Mechanism (`context_opt.py` RC3) | Safety & Quality Invariant |
|---|---|---|---|
| 1 | **Hash-only block delta reading** | `read-guard` stores v2 ledger with full path, size, file SHA-256, and 16-line `block_hashes` (NO `difflib.unified_diff`, NO `snapshot_lines`); changed blocks are refetched directly from authorized source with context (bounded fallback on widespread edits) | Source untouched; `--raw` restores numbered full source; legacy `snapshot_lines` triggers warning without leaking or overwriting |
| 2 | **Hash-based duplicate read detection** | `read-guard` returns 1-line `UNCHANGED_STUB` when file SHA-256 matches and no explicit `--start`/`--end` range is requested | Explicit ranges take precedence over stub |
| 3 | **Selective context loading** | Preset default = `primary + required_safety_deps`; line bounds `<= 120` lines | Required safety dependencies are never dropped |
| 4 | **Symbol-level code retrieval** | `symbols` parses Python `ast` (preserving decorator lines in compact spans) and C/C++/HDL/PS1/MD declarations | Keeps docstrings and exact line numbers |
| 5 | **Terminal output compression** | `compress-log --format compact` strips ANSI, progress noise, and duplicate passing lines; JSON default retained for machine compat | Preserves `process_exit_code`, exit-code multiplicity, recognized English/Vietnamese warnings & errors, ESP-IDF `E/W (ts)`, `[ERR]`/`[WRN]`, chained tracebacks, and `--raw-out` samefile overwrite guard |
| 6 | **Build log filtering** | `--profile gcc` collapses repetitive `[ 12%] Building ...` object noise | Retains 100% of `error:`, `warning:`, `undefined reference`, linker failures |
| 7 | **Test output summarization** | `--profile pytest\|modelsim` collapses passing `.` / `PASSED` lines | Note: `INSUFFICIENT_EVIDENCE` means passing noise was omitted without `--raw-out`; rerun `--full` ONLY if needed evidence is missing or full verification is requested |
| 8 | **Incremental repository analysis** | `repo-delta` prunes vendor/build/git trees at top level before hashing SHA-256; validates `repo_root` against ledger and skips self-ledger inside `root` | Never runs `git reset --hard` or `git clean` |
| 9 | **Compact agent handoff** | `handoff-pack --format md\|compact\|json` emits `{task_id, status, artifacts, checks, blockers, next_action}` (`sha256` field stores 16-char prefix) | Secret fields redacted before output |
| 10 | **Context checkpointing** | Structured milestone summary + hash-only ledger | Records unverified scope honestly (`BLOCKED` / `NOT_RUN` vs `PASS`) |
| 11 | **Progressive disclosure** | Tier-1 (`SKILL.md` frontmatter `<= 240` chars) → concise Tier-2 (`SKILL.md` `<= 3.2 KB`, inline flags to prevent `--help` probes) → Tier-3 (`references/` / `scripts/`) | Prevents unnecessary `references/` or `context_opt.py` source reads |
| 12 | **Prompt cache preservation** | Static prefix rules byte-identical; batch independent tool calls into 1 command | Minimizes sequential turn replay (~15k–18k cached+uncached tokens per extra live call) |
| 13 | **Token usage monitoring** | Separates `chars/4`, `words*1.33`, `tiktoken` (when installed), and runtime JSONL (`input`, `cached`, `uncached = input - cached`, `output`) | Never double-counts `cached_input_tokens` |

## 3. Secret Redaction & `--raw-out` Safety

Before writing `--raw-out` or emitting `--format compact` output, `context_opt.py` applies **best-effort pattern masking** (NOT a formal DLP guarantee) for recognizable credential shapes: PEM private keys (including partial slices and truncated `BEGIN` without `END`), `sk-...`, `ghp_...`, `github_pat_...`, `AKIA...`, `AIza...`, `Bearer ...`, ANSI-split, unbounded multiline quoted values (single, double, and triple quotes, without a 4,096-character cap), and unclosed/closed quoted `api_key`/`secret`/`password`/`token` assignments.

**Two explicit redaction modes (`--redaction-mode strict|diagnostic`, never auto-downgraded):**
- **`strict` *(default)*:** When a quoted secret assignment is syntactically unclosed, never assume subsequent lines are safe. Replace ambiguous continuation text with `[REDACTED_AMBIGUOUS_CONTENT]` while preserving allowlisted diagnostic classes (`ERROR:`, `KeyError:`, `WARNING:`, `[ERR]`, `E (ts) [REDACTED_AMBIGUOUS_CONTENT]:`, `Lỗi:`), exit codes (`exit code: 1`, `rc=137`), and Python traceback boilerplate so error occurrence and counts remain intact.
- **`diagnostic` *(opt-in only)*:** Selected explicitly via `--redaction-mode diagnostic` (API: `redaction_mode="diagnostic"`). Redacts plain continuation lines up to EOF while stopping before subsequent diagnostic/scientific lines and top-level `key=value` assignments (unless preceded by a trailing unescaped `\`). **Security limit:** an unclosed continuation that mimics `ERROR: <plaintext>` or `key='<plaintext>'` without a recognized secret prefix may remain visible. Never switches automatically from `strict` to `diagnostic`; never stores unredacted plaintext in hash-only v2 ledgers; never sends data off-host.

**Output scope & format independence (`V5.0-RC3-Hardened`):** Redaction policy is decoupled from `--format`. BOTH `--format json` and `--format compact` apply best-effort `strict` redaction by default across `read-guard`, `symbols`, `compress-log`, `--raw-out`, and `handoff-pack`. Authorized local callers needing unredacted source from `read-guard` or `symbols` must explicitly opt in via `--raw-source` (cannot be combined with `--redaction-mode`; never supported on `compress-log`/`handoff-pack`).

**Path privacy (`--path-mode relative|basename|absolute`, default `relative`):** Emitted metadata fields (`file`, `raw_out`, `root`, `legacy_ledger_path`, `added`/`modified`/`removed`/`skipped_dirs`, `UNCHANGED_STUB`, stderr legacy warning, and `handoff-pack` artifact `path`) are formatted lexically (no network/UNC resolution) relative to `cwd` (or `<external>/<filename>` outside `cwd`) **and** redacted for credential shapes even under `--raw-source`. **Scope limit:** `--path-mode` scrubs emitted path metadata fields, NOT arbitrary absolute paths inside log message prose/tracebacks. Internal ledger v2 keys remain full normalized absolute paths so cross-project deduplication stays isolated.

**Diagnostic-dense log note:** Threshold estimates (`1,808 B` sample for 50-line `compress-log`) assume mixed passing/diagnostic noise; on a synthetic 50-line log where **all 50 lines are errors**, compact output (`2,458 B`) still beats JSON (`3,456 B`, `-28.9%`) but exceeds direct input (`2,350 B`, `+4.6%`). Prefer `DIRECT` when diagnostic density is ~100%.

**Handoff policy transparency:** When `handoff-pack` runs in `--redaction-mode diagnostic`, output explicitly marks `redaction_mode=diagnostic` in the header (Markdown/compact) or JSON payload field. CLI disables option abbreviation (`allow_abbrev=False`), requiring exact `--raw-source` spelling.

CLI rejects `--raw-out` when it resolves to, hardlinks, or is a symlink/reparse point to the input `--file` (sidecar writes use atomic temp + verify + replace). Redaction uses deterministic regex/scanner rules (best-effort) and is NOT a formal DLP guarantee.

## 4. Optional External Tools

Stand-alone binaries, plugins, hooks, and MCP servers audited from external repositories remain **not** bundled or enabled by default. See `docs/OPTIONAL_INTEGRATIONS.md` in the root library package.
