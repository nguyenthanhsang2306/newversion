---
name: skill-architect
description: >-
  Author, audit, and refactor modular Agent Skills (SKILL.md + references/),
  enforce 5-layer scope separation, evaluate skills with contrastive prompt
  pairs in external evals, and build per-folder study packs. Use when creating
  or validating skills, tuning trigger metadata, equipping a repo, or setting up
  a subject study workspace. Do NOT use for general feature coding, direct
  lesson tutoring, or non-skill debugging.
---

# Skill Architect

Build lean, portable, token-efficient skills following the open `SKILL.md` standard, strict 5-layer scope separation, and contrastive behavioral evaluation.

## Mode Selection & 5-Layer Scope Hygiene

| User Goal | Selected Mode | Reference Loaded |
| :--- | :--- | :--- |
| Author/audit reusable skills, tune triggers, or run contrastive evals | **Mode A: Portable Skill & Stack Authoring** | [external-sota-patterns.md](./references/external-sota-patterns.md) |
| Set up a subject study folder with tailored sources, syllabus & PDF index | **Mode B: Per-Folder Study Pack (`study-pack`)** | [study-pack-blueprint.md](./references/study-pack-blueprint.md) |

- **5-Layer Scope Separation & Git Local Isolation:** Keep universal behavior in `AGENTS.md`, project decisions in `PROJECT_STATE.md`, portable procedures in `SKILL.md` + `references/`, evidence-gated mastery in `progress.md`, and anonymized tests in `evals/` **outside `skills/`**. Never store PII/credentials/repo quirks in global skills; when equipping Git workspaces via `use-skills.ps1` (or Mode A/B scaffolding), isolate `/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, and `/use-skills.ps1` non-destructively via `git rev-parse --git-path info/exclude` without touching `.gitignore`, untracking existing files, or hiding `src/`/`tests/`/`docs/`/`README.md`.

## 3-Tier Progressive Disclosure & Workflow

| Tier | Loaded When | Target Budget | Contents |
| :--- | :--- | :--- | :--- |
| **1. Metadata** | Always in system prompt | 45–95 words | YAML `name` + third-person `description` (`What + Use when + Do NOT use for`) |
| **2. Instructions** | Skill triggered | < 130 lines | Deliverable-first rules, mode routing, quick tables, guardrails |
| **3. Resources** | Accessed on demand | Modular files | Templates, checklists, and deep blueprints in `./references/` |

1. **Workspace Audit:** Inspect directory layout, configs (`pyproject.toml`, `configs/*.yaml`, `board_config.h`, `*.ioc`), local PDFs/notes, and active skills in `.agents/skills/` or global config.
2. **External Sourcing & Synthesis:** Consult Mode A ([external-sota-patterns.md](./references/external-sota-patterns.md)) or Mode B ([study-pack-blueprint.md](./references/study-pack-blueprint.md)). Author `skills/` in concise technical English while instructing interactive skills to match the user's prompt language.
3. **4-Slice Evaluation (`evals/`):** Test skill updates across `(1) positive trigger match`, `(2) negative non-trigger restraint` (e.g., never fire MCU bring-up on PPO math or ARM testbenches just because a repo mentions `"robot"`), `(3) contrastive opposite-intent pairs`, and `(4) A/B runs` (with vs. without skill on identical model/tools), keeping grading rubrics **outside** the tested model's context.

## Validation Checklist

- **Open Spec Rules:** Valid YAML frontmatter, `name` matches directory (`lowercase-hyphenated`), `description` clearly covers what/when/negative boundary, and `./references/...` links resolve.
- **House Library Conventions:** `description` stays `45–95` words (low sibling overlap), body `< 130` lines, reference files `> 500` bytes with zero orphans, balanced code fences, and zero secrets/PII or personal paths.
- Contrastive pairs + regression cases pass without violating deliverable intent, safety stops, or read-only constraints.
- *Mode B only:* Local PDF page maps verified via `read_pdf.py --toc`, online URLs tagged `[Online-Verified]` / `[Download Suggested]`, and root `AGENTS.md` routes cleanly.
