# External SOTA Skill Patterns, 5-Layer Scope & Contrastive Eval Reference (V5)

Synthesized under MIT/Apache-2.0 from `obra/superpowers` (`writing-skills`), `anthropics/skills` (`skill-creator`), `K-Dense-AI/scientific-agent-skills`, `vercel-labs/skills`, and V5 dual-agent architecture.

## 1. Repository Pattern Matrix

| Source Pattern | Core Mechanism Adopted in V5 | Where Applied | Discarded Anti-Pattern |
|---|---|---|---|
| **`anthropics/skills`** | 3-tier Progressive Disclosure (`Tier-1/2/3`); third-person `What + When + Not for` trigger syntax | All 33 skills | Claude-locked `.claude/` roots (use portable `.agents/skills/`) |
| **`obra/superpowers`** | Iron Laws + explicit negative boundaries; 4-phase root-cause debug + 3-fix stop rule; fresh verification gate | Engineering, Debug, Git, ML | Heavy multi-worktree ceremony on solo tasks |
| **`vercel-labs/skills`** | Lockfile/manifest checksum accountability (`installed-skills.json`), controlled presets | `use-skills.ps1` + manifests | Unconditional upstream auto-install scripts |
| **`K-Dense` & `Orchestra`** | Rival-explanation hypotheses, PRISMA screening logs, HTTP-200 API traps, ARA evidence capture, confidential intake gates | Research, Review, Citation, Viz, LaTeX | OpenRouter paid raster APIs; biomedical SaaS hooks; polyform/GPL mixes |
| **`Mindrally` & Embedded** | Framework/silicon-specific checklists (OpenCV BGR/RGB, STM32 `.ioc`/`USER CODE`, ESP32-S3 partitions) | CV, ESP32, STM32, Math | Generic *"write clean code"* filler |

## 2. Five-Layer Architecture & V5 3-State Ledger Split
1. **Shared Directives:** `AGENTS.md` | **2. Project State:** `PROJECT_STATE.md` | **3. Portable Skills:** `skills/<name>/` | **4. Study Mastery:** `progress.md` | **5. Offline Evals:** `evals/`.
- Keep master catalog (`skills-manifest.json`), upstream SHAs (`upstream-lock.json`), and local project ownership (`.agents/installed-skills.json`) strictly separate.
- Any modification to vendored third-party code (`soffice.py`) must switch status to `PATCHED`, update recursive SHA-256, and ship unified diff + passing regression test.

## 3. Blind Dual-Agent Discovery & Contrastive Evaluation Gate
- Measure **Natural Discovery** (unprompted selection from installed `.agents/skills/` descriptions ONLY—no manual catalog prompt!) separately on Codex CLI and Antigravity.
- Test four slices: **Positive Match**, **Negative Non-Trigger Restraint**, **Confusable Sibling Disambiguation** (`paper vs report`, `math teach vs verify`, `ESP32 vs STM32`), and **Opposite-Intent Contrastive** (`exact answer vs quiz`).
- Gate target: `>= 95%` primary selection, `<= 5%` false activation, `0` critical/safety regressions, exact `k/n` + CI reported candidly.
