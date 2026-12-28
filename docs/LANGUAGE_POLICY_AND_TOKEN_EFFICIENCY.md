# Language Policy & Token Efficiency (`V5.1.1-Hardened`)

## 1. Architecture: Single Source, Compact Always-On, On-Demand Routing

- **Language policy SSOT:** `policies/language-policy.md` (`725` bytes, `100` words, `181.25` estimated tokens via `ESTIMATED_CHARS_DIV_4`).
- **On-demand routing table SSOT:** `policies/skill-routing.md` (`5,675` bytes, `14` disambiguation rows across `4` active clusters) — **not embedded** into `AGENTS.md` so projects do not pay ~1,400+ always-on tokens on every session.
- **Library root activation (Codex CLI & Antigravity):** `AGENTS.md` (`1,524` bytes / `1,522` chars, `380.50` est. tokens — under the `1.5 KB` target; wraps `language-policy` plus compact `Operating Principles & On-Demand Routing` pointer markers).
- **Per-project activation (installed atomically by `use-skills.ps1`):**
  - Antigravity rule: `<Project>/.agents/rules/language-policy.md` (`832` bytes including YAML `description` frontmatter; deduplicated per directory scope).
  - On-demand routing reference: `<Project>/.agents/policies/skill-routing.md` (`5,675` bytes; stored outside `.agents/rules/` so it is read **only** when disambiguating overlapping skill clusters).
  - Codex CLI + Antigravity project rule: `<Project>/AGENTS.md` (`1,524` bytes) — **created only if absent**; existing unmanaged or user-modified managed `AGENTS.md` files are **never overwritten or edited, even when `-Force` is passed** (installer warns clearly so you can diff/merge manually against `.agents/rules/language-policy.md` and `.agents/policies/skill-routing.md`, while `-Force` continues to apply after backup to managed skills and `.agents/rules/` / `.agents/policies/`).
  - Opt-out flag: `-SkipLanguagePolicy`.
- **Internal skill language:** All `34` skills use concise technical English (`0` language-policy block duplication in any `SKILL.md`; `7/7` Apache-2.0 third-party skills remain byte-identical to `d0753a8`). Intentional Vietnamese trigger/template terms (`"Chỉ đáp án"`, `"Chỉ mình làm"`, `Đồ án`, `Bảng 2.1`, Vietnamese log regex) are preserved.

## 2. Token & Context Measurements (`ESTIMATED_CHARS_DIV_4`)

> **Measurement standard:** All token counts use `ESTIMATED_CHARS_DIV_4` (`len(chars) / 4.0`). `ACTUAL_BPE_TOKENIZER = NOT_AVAILABLE` (`tiktoken` is not installed on host) and `ACTUAL_LLM_BILLING = NOT_MEASURED`.

| Metric | `DB4` (`a71f307`, 34 skills) | `V5.1` (`d0753a8`, 35 skills) | `V5.1.1` Candidate (35 skills) | `V5.1.1-Hardened Final` (34 skills) |
|---|---:|---:|---:|---:|
| `AGENTS.md` (`Bytes` / `est. tok`) | `839` B / `209.75` | `4,001` B / `999.75` | `7,233` B / `1,807.75` | **`1,524` B / `380.50`** |
| `policies/language-policy.md` (`Bytes` / `est. tok`) | `725` B / `181.25` | `725` B / `181.25` | `725` B / `181.25` | `725` B / `181.25` |
| Skill YAML frontmatter (`34`/`35` skills, `est. tok`) | `3,045.00` | `3,129.25` | `3,288.25` | **`3,045.00`** |
| **Total Always-On Discovery (`est. tok`)** | **`3,436.00`** | **`4,310.25`** | **`5,277.25`** | **`3,606.75`** *(target `< 4,000`)* |
| Custom `SKILL.md` bodies (`<= 1,300` est. tok) | `pptx` exempt-3P (`6,839`) | `28/28` custom pass + `pptx` slim (`1,224.25`) | `28/28` custom pass | **`27/27` custom pass** + `pptx` slim (`1,224.25`) |
| On-demand `policies/skill-routing.md` (`Bytes`) | — | embedded in `AGENTS.md` | embedded in `AGENTS.md` | `5,675` B (`1,418.25` est. tok, *lazy-loaded only*) |

*Note: Compared to the `V5.1.1` candidate, always-on estimated tokens drop by `1,670.50` (`-31.65%`), and compared to `V5.1`, by `703.50` (`-16.32%`), while preserving full `V5.1` trigger keywords on all 7 restored skill descriptions (matching `DB4` frontmatter `3,045.00` est. tokens exactly).*

## 3. Adoption Verification Status

- **Antigravity:** `STATICALLY_VERIFIED_SPEC` — official customization spec confirms hierarchical discovery of `AGENTS.md` and `.agents/rules/*.md` (24 KB per-file cap, deduplicated by resolved path), while `.agents/policies/skill-routing.md` stays outside `.agents/rules/` for explicit on-demand reading. Headless live invocation is **`LIVE_HEADLESS_UNVERIFIED`** (no headless CLI).
- **Codex CLI:** Historical `3/3` representative read-only smoke checks on a temporary installed project verified language policy compliance (`docs/INDEPENDENT_REVIEWS.md`); live 34-skill LLM routing eval remains `NOT_RUN`.
