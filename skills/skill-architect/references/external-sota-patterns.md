# External SOTA Skill Patterns, 5-Layer Scope & Contrastive Eval Reference

Reference catalog distilled from leading open-source agent skill repositories plus V4 scope-separation and contrastive evaluation gates.

## 1. Repository Pattern Matrix

| Repository | Core Mechanisms to Adopt | Best Applied To | What to Discard |
| :--- | :--- | :--- | :--- |
| **`anthropics/skills`** (`skill-creator`) | 3-tier progressive disclosure; third-person `What + When + When NOT` frontmatter; imperative quick-start blocks | **All skills** | Claude-specific `.claude/skills/` paths (use `.agents/skills/`) |
| **`obra/superpowers`** | **Iron Laws** + **Red Flags**; 4-phase `systematic-debugging` + 3-strike stop rule; 5-step `verification-before-completion`; 2–5 min task plans | **Engineering, Git, Debugging, DL, Edge/RTL** | Heavy multi-worktree ceremony on solo student repos |
| **`K-Dense-AI/scientific-agent-skills`** | `hypothesis-generation` (**rival explanations** & discriminating predictions); `literature-review` (search coverage & citation checks); `peer-review` (confounder audit) | **Papers, SOTA Lookup, Experiments, Writing** | Domain-locked biomedical APIs when working in AI/EE |
| **`sickn33/agentic-awesome-skills`** & **`google/skills`** | Context-Conscious Optimization (CSO) to avoid false triggers; repo-driven stack selection (`compose_stack`); strict sandbox/dry-run gates | **Skill library curation & stack selection** | Unvetted duplicate community skills |
| **`Mindrally/skills`** | Framework-specific conventions (PyTorch, STM32, Analytics) | **Domain checklists** | Generic filler (*"write clean code"*) |
| **`blader/humanizer`** | Tiered 26-pattern AI-tell catalog (structural before lexical); 4-step rewrite + fact-preservation audit; prose-only file mode; prompt-injection guard | **Prose editing, Reports, READMEs, PRs & Emails** | Monolithic 500-line `SKILL.md` (split into `references/`); rigid anti-academic rules (keep *"Table X compares..."*, literal technical terms) |
| **`DietrichGebert/ponytail`** | 6-rung minimalist coding ladder (reuse -> stdlib -> dep -> min code); 6-axis on-call review (`Bug->Risk->Scale->Test->Speed->Lean`); *"No case, no finding"*; grep-all-callers fix; `shortcut:` debt tags | **Workspace `AGENTS.md`, Code Review, Audits & Debugging** | Always-on standalone skill competing with domain triggers; Claude-Code-only Band/Board UI; duplicate review/audit/gain/help skill sprawl |

---

## 2. Five-Layer Scope Separation Matrix

Keep facts, rules, and tests in their proper layer before modifying any global skill:

| Layer | Location | Belongs Here | Never Put Here |
| :--- | :--- | :--- | :--- |
| **1. Shared Rules** | `AGENTS.md` | Prompt language, honesty, deliverable-first priority, coding ladder | Project-specific pinouts or branch secrets |
| **2. Project State** | `<repo>/PROJECT_STATE.md` | Active hardware/model decisions, replaced baselines, verified scope | Global skill rules; unverified assumptions |
| **3. Portable Skills** | `skills/<name>/` (`SKILL.md` + `references/`) | Reusable workflows, domain checks, safety stops | PII, student IDs, credentials, raw chat logs |
| **4. Course Mastery** | `<study>/progress.md` | Demonstrated skills, evidence-gated errors + re-test prompts | Mere clarification questions logged as weak spots |
| **5. Skill Evals** | `evals/` (outside `skills/`) | Anonymized contrastive prompts, external grading rubrics, A/B scores | Live answers inside `SKILL.md` context |

**Workspace Git Local Isolation:** Equipping a Git repo or worktree via `use-skills.ps1` automatically appends `/.agent/`, `/.agents/`, `/AGENTS.md`, `/PROJECT_STATE.md`, `/progress.md`, `/skills-lock.json`, and `/use-skills.ps1` to `git rev-parse --git-path info/exclude` (preserving custom lines, skipping duplicates, warning on tracked files without untracking, leaving `.gitignore` and `src/`/`tests/`/`docs/`/`README.md` untouched, and verifying via `git check-ignore` + `git status`; opt out via `-SkipGitExclude`).

**Third-Party Skill Coordination Pattern:** Keep verified third-party skills (`technical-writing`, `analytics-data-analysis`, `internal-comms`, `docx`, `pdf`, `pptx`, `xlsx`) unmodified on disk for hash-verified updates; encode task routing, conflict precedence, and Windows PowerShell 5.1 adaptation in first-party managed skills and references instead of duplicating skill folders.

---

## 3. Four-Slice Evaluation & Spec vs. House Rules Gate

1. **Required Eval Slices (`evals/`):**
   - **Positive Trigger Match:** Domain prompts load the intended skill reliably.
   - **Negative Non-Trigger Restraint:** Unrelated prompts (e.g., PPO math or ARM RTL testbench) do **not** trigger `embedded-bringup` merely because a workspace mentions `"robot"`.
   - **Contrastive Opposite-Intent Pairs:** Paired prompts sharing identical domain terminology but opposite deliverables (e.g., *exact hex copy answer* vs. *conceptual 4-bit explanation* vs. *1-question withheld quiz*; *read-only audit keeping TB/Git tree intact* vs. *scoped single-section rewrite*).
   - **A/B Baseline Comparison:** Run identical prompts **with vs. without** the skill under the same model, tool access, and external grading rubric; never ship a revision with safety violations, unsolicited repo mutations, fabricated logs, or vacuous `PASS` claims.
2. **Open Agent Skills Spec vs. House Library Rules:** Separate open-spec requirements (`SKILL.md` YAML `name` matching folder, valid `description`, resolvable `./references/...`) from house library conventions (`45–95` word descriptions, `< 130`-line bodies, `> 500`-byte reference files).

---

## 4. The 5-Step Verification Gate & CSO Checklist

1. **Verify Changes Fresh:** `IDENTIFY` command -> `RUN` fresh -> `READ` full exit/errors -> `VERIFY` literal pass -> `ONLY THEN` report.
2. **CSO Trigger Audit (`SKILL.md` frontmatter `description`):**
   - [ ] Third-person (`Use when...`, never `I` or `You`), states **what** it does upfront.
   - [ ] Concrete trigger contexts + explicit `Do NOT use for...` negative boundary.
   - [ ] Compact **45–95 words** with low pairwise overlap across sibling skills.
