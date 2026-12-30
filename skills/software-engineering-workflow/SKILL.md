---
name: software-engineering-workflow
description: "Use when implementing features with Test-Driven Development (TDD), planning software changes, refactoring, conducting code reviews, analyzing requirements, or triaging CI/PR workflows (Python/C/C++/PowerShell). Not for debugging an active runtime failure (use plan-first-debugger) or ML experiments."
license: MIT-Custom
---

# Software engineering workflow

## Choose the deliverable

- Plan only or review only means leave the checkout unchanged.
- For a feature, start with its observable contract and test it in slices.
- For refactoring, capture current behavior with characterization tests first.
- Route a live failure to `plan-first-debugger` for causal isolation.
- Route experiment design and ML metrics to `scientific-dl-experiment-rigor`.

## Clarify requirements and design

1. Inspect project instructions, callers, test fixtures, build files and CI jobs.
2. Identify the actor, trigger, result, invalid inputs and failure behavior.
3. Turn each requirement into a Given/When/Then example with a measurable oracle.
4. Record compatibility, data migration, performance limits and explicit non-goals.
5. Flag conflicting examples. Ask only about choices that would change behavior,
   data ownership or an irreversible action. Document reversible assumptions.
6. Compare the smallest viable designs against those constraints. Trace data flow
   through public interfaces, state ownership, failure recovery and rollback.
7. Map each acceptance case to files, test names, commands and expected output.
   Order work by dependencies and keep each slice independently testable.

Use [design and tests](references/design-and-tests.md) for a plan template,
a boundary test and local verification commands for six language families.

## Red-Green-Refactor

- Baseline the relevant suite with the repo's pinned environment. Record failures.
- **Red** — write one failing behavior test. Run it and read the assertion.
  Fix broken collection or setup first. If green, challenge the input or oracle.
- **Green** — implement the smallest change satisfying the contract. Run the
  focused test and nearby cases. Keep errors observable to callers.
- **Refactor** — remove duplication and clarify names while green. Rerun tests
  after each structural change. Repeat with the next example.
- Prefer deterministic real components. Fake time, network and expensive edges
  at their boundaries. Include one integration check across the real seam.
- If execution is blocked, label each unobserved step and give its proof command.
  Never reconstruct a red run from a passing implementation.

## Keep the diff reviewable

Apply YAGNI. Omit speculative flags, layers and dependencies.
Use the Rule of Three as a prompt to examine repeated behavior before extracting
a shared abstraction. Keep unrelated formatting and generated churn out.
Inspect the complete diff including config, lockfiles and caller compatibility.
Keep user edits intact. Never auto-commit, push, merge or change CI settings.

## Review and close

For a PR use [review and CI](references/review-and-ci.md).
Tie findings to file and line, trigger, impact and a regression test.
Check requirements first, then maintainability. Validate review suggestions
against the actual code before applying them within scope.

Run applicable tests, build, lint and type checks on the final revision (bounded 2-retry targeted build-test-fix trace before escalating).
Compare counts, skips, warnings and exits to baseline and verify assertions intact (never relax or delete tests to force a pass). Check the diff again.
Return acceptance cases with evidence, remaining risks, unrun checks and
the exact revision covered by local and remote results separately.
