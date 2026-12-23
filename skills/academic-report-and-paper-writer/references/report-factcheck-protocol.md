# Two-Mode Smart Reporting & Ground-Truth Fact-Check Protocol (V5)

Workflow for drafting, updating, and verifying technical reports, lab documents, and thesis chapters against workspace ground truth without unnecessary interrogation or unverified numbers.

## 1. Mode Selection Gate

| Mode | Trigger Condition | Question Policy | Outline Gate | Scope Rule |
|---|---|---|---|---|
| **Fast Mode** | Single-section edit, prose polish, numeric update, work-log entry, defense Q&A | **0 questions** when facts exist in prompt/files (`1-2` max only if blocking) | **Skip** | Edit strictly requested scope; keep untouched text, formatting, numbers, units, and tags intact |
| **Deep Mode (4 Stages)** | New multi-section report, lab/capstone/thesis deliverable, or full spec | **Conditional reverse interview** (missing blocking facts only) | **Conditional pause** | Execute Stages 1-4 end-to-end |

## 2. Deep Mode — Four-Stage Execution Protocol

### Stage 1: Read-First Evidence Audit
Inspect workspace artifacts **before** asking questions or outlining:
- Template/rubric (`.docx`, `.pdf`, syllabus) and existing drafts.
- Source code (`src/`, `rtl/`, `firmware/`), configs (`configs/*.yaml`, `*.ioc`, headers), schematics/pinouts.
- Latest simulation, benchmark, and hardware test logs (`results/`, `outputs/`, `logs/`).

### Stage 2: Conditional Reverse Interview
- Never re-ask facts already answered in workspace files or the prompt.
- Ask **at most 1 concise batch** only if blocking gaps remain: target grading rubric, final hardware/branch baseline, or unstored lab measurements.

### Stage 3: Evidence-Mapped Outline & Conditional Pause Rule
Map every outline section to backing evidence paths and verification gaps (`[Real-Measured]`, `[Simulated]`, `[Prior-Log]`, `[Untested]`, `[Missing]`).
- **Pause ONLY if:** user explicitly asked to approve outline first, or a structural ambiguity affects the entire deliverable.
- **Proceed directly to Stage 4** if user requested immediate completion and evidence is complete.

### Stage 4: Pre-Draft Fact-Lock Ledger & Cross-Verification
Lock every quantitative table before prose generation. Verify:
1. **Hardware / Model Parity:** Exact board, chip, sensor, pinout, and model revision from active files.
2. **Config-to-Prose Consistency:** Learning rates, seeds, clocks, deadbands, and hyperparameters match configs verbatim.
3. **Suite Separation (`Normal DUT` vs `SELFTEST`):** Never report intentional fault-injection tests as DUT failures or collapse unrun IDs into `0/N`.
4. **Sim vs Hardware & Arithmetic Lock:** Separate `[Simulated]` vs `[Real-Measured]` columns; recompute derived percentages manually; lock units (`ms` vs `us`).
5. **Dual-Part & Export Check:** State verified facts separately from missing measurements (`[Missing: ...]`) and run the export QA gate in [skill-routing-and-windows-export.md](./skill-routing-and-windows-export.md).
