---
name: skill-architect
description: Use when authoring, auditing, refactoring, or evaluating Agent Skills (SKILL.md, YAML triggers, references, discovery evals) or V5 presets and installer compatibility. Not for general app scaffolding.
---

# Agent Skill Architect, Auditor & Evaluator (V5)

Design, refactor, deduplicate, and objectively evaluate modular Agent Skills compatible with both **Codex CLI (`0.179+`)** and **Antigravity** via portable `.agents/skills/` architecture.

**Sibling Boundary:**
- Bootstrapping project code directories (`src/`, `rtl/`, `firmware/`), `AGENTS.md`, or `PROJECT_STATE.md` -> `folder-scaffold-organizer`.

## Non-Negotiable Architecture & Authoring Standards

1. **Progressive Disclosure Budget:**
   - **Tier 1 (Frontmatter):** Strict `name` matching directory slug + CSO third-person `description` (`~20–85` words focused on trigger quality: **`Use when ... Not for ...`** with concrete keywords and clear negative boundary, zero workflow spoilers, staying within Tier-1 token budget).
   - **Tier 2 (`SKILL.md` body):** Target **`<= 1,300` estimated tokens** (`~5,200` chars) focused strictly on scope boundaries, workflow sequence, decision gates, verification checks, and explicit non-use exits.
   - **Tier 3 (`references/`, `scripts/`, `templates/`):** Offload domain rubrics, math tables, chip errata, and templates into clean modular files (`>= 500` bytes each, direct relative links like `` `./references/<file>.md` ``). Zero circular dependencies.
2. **Five-Layer Scope Separation:** Keep global directives (`AGENTS.md`), project truth (`PROJECT_STATE.md`), portable skills (`skills/<name>/`), study mastery (`progress.md`), and evaluation suites (`evals/`) cleanly separated—never embed credentials, PII, or live answer keys inside skills.
3. **Dual-Agent & Preset Hygiene:** Design skills cleanly for physical per-project installation via V5 4-tier presets (`primary`, `required_safety_deps`, `supporting`, `optional`); default installs `primary + required_safety_deps` only. Preserve third-party hashes or patch tracking cleanly (`MODIFIED` + `.patch`).

## Workflow

### Step 1: Decide Scope vs Semantic Duplication
Before creating a skill, inspect existing skills ([external-sota-patterns.md](./references/external-sota-patterns.md)):
- Can an existing sibling own this cleanly via a `references/` module without blurring triggers (`sota-radar` absorbing `literature-review`), OR does it solve a genuinely distinct workflow & negative boundary (`math-verification` vs `first-principles-tutor`)?
- For multi-week study/research workspaces needing curated local PDFs (`read_pdf.py`), follow Mode B Study Pack generation in [study-pack-blueprint.md](./references/study-pack-blueprint.md).

### Step 2: Author & Static-Audit (`SKILL.md` + `references/`)
- Enforce valid YAML frontmatter, matching folder slug, balanced code fences, resolvable `./references/...` paths, zero hard-coded home paths, zero dangerous autonomy (`no global install`, `no auto-push`, `no hardware flashing`), and valid 17-field `skills-manifest.json` conformance.

### Step 3: Contrastive & Blind Discovery Evaluation Gate
Never judge skill quality by word count or injected catalogs alone:
1. Build **positive**, **negative restraint**, **confusable-pair**, and **opposite-intent contrastive** prompts (`evals/`).
2. Test **blind natural discovery** cleanly (without injecting catalog tables beforehand) separately on Codex CLI and Antigravity, reporting `k/n`, Wilson CIs, false activation rate, and real token deltas cleanly.
