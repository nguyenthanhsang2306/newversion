# Evidence, PLAN.md and safe recovery

## Read-only protocol

Respect the user's exact scope. For strict inspection use existing sources,
logs and read-only comparisons. Avoid builds, tests with side effects,
checkouts, instrumentation and cleanup. Honor short output limits such as
two lines even when the full template would be useful.

```markdown
# Audit and action plan
## Scope
- Inspected files, revisions, environment, peer components and unread scope
- Preserve gains, seeds, hashes, outputs, pin assignments and local edits
## Evidence
- Source or log, line range, trigger and observed consequence
- Disk artifacts with times and integrity status
- Live status and last verified execution stage
- Hypothesis, competing explanation and distinguishing observation
## Tasks
- [ ] P0 Blocking defect | exact path | smallest change | command and expected result
- [ ] P1 Stability or performance | dependency | test and expected result
- [ ] P2 Optional cleanup | bounded scope | behavior to preserve
```

## Six-axis review

| Priority | Evidence to seek |
|---|---|
| Bug | Empty and boundary inputs, rounding, wrong result, crash, inconsistent call sites including consumers outside the diff |
| Risk | Lost writes, unhandled partial state, missing rollback, leaked credentials or absent validation at trust boundaries |
| Scale | Declared workload, concurrency races, cross-process state, repeated queries, quadratic cost and unbounded growth |
| Missing Test | Specific risky branch, parser, state transition or regression without a test that fails on the defect |
| Speed | Measured or traceable hot-path overhead against a stated latency or throughput budget |
| Lean | Dead flags, duplicate implementations, speculative abstractions and mixed responsibilities with concrete maintenance impact |

Search tests, fixtures, configuration, dynamic references and all callers
before declaring anything unused. Prefer an existing helper or standard
library when it covers the case. Respect documented shortcuts until evidence
shows their upgrade threshold has been crossed. Skip style preferences.

Number findings within nonempty severity groups. Include location, what
happens, failing case, smallest fix and impact if skipped. Finish with
verdict, supported savings where relevant and what was not checked.

## Root-cause notebook

```text
Run ID / revision / environment / exit / first error / tail / saved state
Working baseline | first divergent input or boundary | affected callers
Hypothesis | prediction | one controlled probe | actual | inference
Fix attempt number | regression before/after | remaining risk
```

- Interrupted training example — a worker exited while the last complete
  checkpoint remains on disk. Compare checkpoint metadata, final log event,
  process exit, available space and resume config. Preserve successful seeds
  and partial files. A missing final summary cannot diagnose a dead GPU.
- Display example — S3 USB disappears after LCD init. Inspect GPIO19/20
  ownership and independent UART0 evidence. Compare an authorized
  `DISABLE_LCD` run with rail capture for 3.3 V sag only after the electrical
  gate. Distinguish console loss from reset before proposing edits.
- Multi-component example — compare the sender's encoded length, receiver's
  parsed length and last known-good frame. Change just one input. Record
  the first boundary violating the contract without logging private content.

If a fix fails, preserve the exact failure and reassess phase one. After
three failed software fixes document each attempted change and disconfirming
evidence, shared state or coupling, suspect assumptions, design alternatives
and a decision needed before resuming. Never convert electrical uncertainty
into a software retry loop.

## Fresh verification checklist

1. Identify the command and observable that would prove each claim.
2. Run the complete applicable command on the final revision in scope.
3. Read exit, full output, actual test count, failures, skips and changed paths.
4. Compare with the original failure and baseline. A build alone leaves
   behavior open. Zero collected tests cannot establish success.
5. Report the command, environment, evidence and omissions. If blocked,
   state the last observed fact and the next safe check.

## Windows cleanup

Inventory first. Classify items before proposing or performing cleanup.

1. Within authorized cleanup, candidates include stale temp files, unused
   build caches, regenerable `slprj` and `*.slxc` files, package caches and
   obsolete crash dumps after evidence retention. Verify autosaves are
   redundant. Use documented maintenance tools for system-managed caches.
   Skip locked items and report free space before and after.
2. Ask item by item for Downloads, AppData, chat stores, personal files and
   parallel CLI or IDE installs. Explain contents, loss and recovery. Verify
   which executable each tool uses before changing an installation.
3. Protect OS files, sources, data, experiment outputs and checkpoints.
   Never delete them as cleanup. Preserve configs and approved rollback
   copies before any separately authorized registry, firewall or service work.

Resolve literal paths with `Get-Item -LiteralPath` and `Resolve-Path -LiteralPath`.
Verify full path boundaries and reject reparse points, parent escapes,
unexpected roots and ambiguous wildcard matches. Preview exact candidates.
Use native PowerShell end to end. Never send enumerated paths to another
shell for deletion. Preserve backups outside the source tree in an approved
location. If no safe destination is available, defer the mutation.

V4.1 review practice incorporates DietrichGebert/ponytail. Debugging and
fresh verification concepts also draw on REPO-01 systematic-debugging and
verification-before-completion (MIT).
