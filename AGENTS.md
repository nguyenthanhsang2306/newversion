<!-- personal-ai-skills-library:language-policy:start -->
# Language Policy

- Use concise technical English for internal skill instructions, references, checklists, and workflows.
- Respond to the user in natural Vietnamese by default, regardless of internal skill language.
- Preserve standard English technical terms, identifiers, API names, commands, file paths, equations, and code.
- Honor explicit user language requests and required deliverable languages (papers, abstracts, reports, docs, or code in English when requested or required); add concise Vietnamese notes only when helpful.
- Understand Vietnamese (with/without diacritics, common abbreviations), English, and mixed EN-VI prompts.
- Do not duplicate the full answer in both languages unless explicitly requested.
<!-- personal-ai-skills-library:language-policy:end -->

<!-- personal-ai-skills-library:skill-routing:start -->
## Skill Routing & Negative Triggers

Use this table when choosing between overlapping skills (follow explicit user requests first):

| Cluster | Primary Skill | Use When | Do NOT Use — Route Instead When |
|---|---|---|---|
| **Skill Authoring vs Domain KB** | `skill-architect` | Authoring/auditing library `SKILL.md`, YAML triggers, presets, or discovery evals | Building a project-local `.domain-kb/` or generating domain skills from workspace/external sources -> `domain-skill-builder` |
| **Skill Authoring vs Domain KB** | `domain-skill-builder` | Indexing workspace courses/papers/repos/datasheets into `.domain-kb/` with citations & 3-way updates | Auditing central library manifests/presets or designing standalone skill eval suites -> `skill-architect` |
| **Documents & Writing** | `academic-report-and-paper-writer` | Drafting/auditing Vietnamese or English lab, thesis, capstone, or engineering reports (`.docx`/`.pdf`/`.md`) | Writing `.tex`/BibTeX/TikZ conference or journal papers -> `latex-paper-workflow`; pure developer tutorials -> `technical-writing` |
| **Documents & Writing** | `latex-paper-workflow` | Writing/formatting `.tex`, BibTeX/BibLaTeX, TikZ/PGFPlots, or Overleaf conference/journal papers | Word `.docx`/course reports -> `academic-report-and-paper-writer`; refereeing/rebuttal reasoning -> `academic-peer-review`; developer tutorials -> `technical-writing` |
| **Documents & Writing** | `technical-writing` | Writing developer tutorials, SDK/API guides, and practical implementation docs | Academic thesis/lab reports with rubrics -> `academic-report-and-paper-writer`; `.tex`/BibTeX papers -> `latex-paper-workflow` |
| **Research, DL & Repro** | `scientific-research-methodology` | Formulating hypotheses/estimands, hunting counterexamples, rival explanations, or ablation/power plans | Writing PyTorch training/CL metric loops -> `scientific-dl-experiment-rigor`; dissecting a published paper -> `paper-dissector-reproducer` |
| **Research, DL & Repro** | `scientific-dl-experiment-rigor` | Coding/auditing PyTorch/DL/CL experiments, BWT/FWT/forgetting, leakage, multi-seed stats, or VRAM dry-runs | Pre-code hypothesis/estimand design -> `scientific-research-methodology`; dissecting paper equations -> `paper-dissector-reproducer`; active crash triage -> `plan-first-debugger` |
| **Research, DL & Repro** | `paper-dissector-reproducer` | Dissecting a published paper equation-by-equation, mapping notation, or auditing missing repo/appendix hyperparameters | Upstream hypothesis critique -> `scientific-research-methodology`; training/seed/VRAM checks -> `scientific-dl-experiment-rigor`; PRISMA search -> `sota-radar-researcher` |
| **Android & Device Ops** | `android-adb-device-ops` | USB ADB automation, 4-tier package disable/restore with WAL rollback safety, AVD emulator or authorized Frida workflows | Bare-metal MCU/RTOS bring-up -> `embedded-bringup` / `esp32-firmware` / `stm32-firmware`; TinyML/MuJoCo sim-to-real -> `sim-to-real-edge-ai`; generic codebase debugging -> `plan-first-debugger` |
<!-- personal-ai-skills-library:skill-routing:end -->
