# Language Policy & Token Efficiency (`V5.0-RC3-Hardened`)

## 1. Architecture: Single Source, Zero Skill Duplication

- **Canonical source:** `policies/language-policy.md` (`725` bytes, `100` words, `~181.2` estimated tokens via `chars/4`).
- **Library root activation (Codex CLI & Antigravity):** `AGENTS.md` (`839` bytes, wrapped in `<!-- personal-ai-skills-library:language-policy:start/end -->` markers).
- **Per-project activation (installed atomically by `use-skills.ps1`):**
  - Antigravity rule: `<Project>/.agents/rules/language-policy.md` (`832` bytes including YAML `description` frontmatter; deduplicated per directory scope).
  - Codex CLI + Antigravity project rule: `<Project>/AGENTS.md` (`839` bytes) — **created only if absent**; existing unmanaged or user-modified `AGENTS.md` files are **never overwritten or edited**.
  - Opt-out flag: `-SkipLanguagePolicy`.
- **Internal skill language:** All `33` skills remain concise technical English (`0` contradicting English-only response directives; `7/7` Apache-2.0 third-party skills remain byte-for-byte unchanged). Intentional Vietnamese trigger/template terms (`"Chỉ đáp án"`, `"Chỉ mình làm"`, `Đồ án`, `Bảng 2.1`, Vietnamese log regex) are preserved.

## 2. Token & Context Measurements (`ESTIMATED`, `tiktoken` unavailable)

| Metric | Before Language Policy | After Language Policy | Delta |
|---|---:|---:|---:|
| Total `SKILL.md` (`33` skills, LF-normalized) | `157,845` B (`~39,461.2` est. tok) | `157,845` B (`~39,461.2` est. tok) | `0` B |
| Total YAML `description` (`33` skills) | `10,531` B (`~2,632.8` est. tok) | `10,531` B (`~2,632.8` est. tok) | `0` B |
| Duplicated language-policy blocks in skills | `0` | `0` | `0` |
| Shared `policies/language-policy.md` | — | `725` B (`~181.2` est. tok) | `+725` B once |
| Managed `AGENTS.md` | — | `839` B (`~209.8` est. tok) | `+839` B once per project |
| Antigravity `.agents/rules/language-policy.md` | — | `832` B | `+832` B once per project |

*Note: Raw `SKILL.md` bytes on disk (including CRLF where present) total `158,887` B; `0` bytes were added to any skill. No live LLM token-saving ratio is claimed for the language policy. Installing one `839` B project file avoids duplicating ~`725` B × `33` skills (~`24` KB).*

## 3. All 24 Canonical Preset Default Context Sizes (`primary + required_safety_deps`)

| Preset | Default Skills | Skills `SKILL.md` (LF B) | Est. Tokens (`chars/4`) | `+ AGENTS.md` (`839` B) Overhead |
|---|---|---:|---:|---:|
| `general` | `4` | `13,312` | `3,328.0` | `+6.30%` |
| `software-engineering` | `2` | `6,997` | `1,749.2` | `+11.99%` |
| `debugging` | `2` | `6,939` | `1,734.8` | `+12.09%` |
| `agent-skills-management` | `3` | `9,971` | `2,492.8` | `+8.41%` |
| `research` | `3` | `11,432` | `2,858.0` | `+7.34%` |
| `research-review` | `3` | `10,991` | `2,747.8` | `+7.63%` |
| `literature-review` | `3` | `11,737` | `2,934.2` | `+7.15%` |
| `paper-writing` | `3` | `12,216` | `3,054.0` | `+6.87%` |
| `paper-reproduction` | `3` | `11,585` | `2,896.2` | `+7.24%` |
| `report-writing` | `4` | `23,039` | `5,759.8` | `+3.64%` |
| `presentation` | `3` | `35,174` | `8,793.5` | `+2.39%` |
| `academic-study` | `2` | `6,705` | `1,676.2` | `+12.51%` |
| `mathematics` | `2` | `6,895` | `1,723.8` | `+12.17%` |
| `exam-preparation` | `2` | `6,376` | `1,594.0` | `+13.16%` |
| `machine-learning` | `3` | `14,763` | `3,690.8` | `+5.68%` |
| `continual-learning` | `4` | `15,647` | `3,911.8` | `+5.36%` |
| `computer-vision` | `3` | `11,404` | `2,851.0` | `+7.36%` |
| `data-analysis` | `2` | `9,922` | `2,480.5` | `+8.46%` |
| `visualization` | `2` | `6,809` | `1,702.2` | `+12.32%` |
| `esp32` | `3` | `9,957` | `2,489.2` | `+8.43%` |
| `stm32` | `3` | `10,062` | `2,515.5` | `+8.34%` |
| `fpga` | `2` | `7,258` | `1,814.5` | `+11.56%` |
| `edge-ai` | `3` | `10,025` | `2,506.2` | `+8.37%` |
| `ai-hardware` | `3` | `10,691` | `2,672.8` | `+7.85%` |

## 4. Adoption Verification Status

- **Antigravity:** `STATICALLY_VERIFIED_SPEC` — official customization spec confirms hierarchical discovery of `AGENTS.md` and `.agents/rules/*.md` (24 KB per-file cap, deduplicated by resolved path). Headless live invocation is **`LIVE_HEADLESS_UNVERIFIED`** (no headless CLI).
- **Codex CLI:** Tested with 3 representative read-only live smoke prompts on a temporary project installed by `use-skills.ps1` (see `docs/INDEPENDENT_REVIEWS.md`).
