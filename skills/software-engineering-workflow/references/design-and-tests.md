# From a requirement to an executable slice

## Plan card

- Goal and non-goals, constraints and unresolved decisions
- Existing caller → interface → state owner → observable result
- Options, trade-offs, migration order, fallback and rollback trigger
- For each case record ID, precondition, input, observable output/error,
  files to change, dependencies, focused command and suite for regression

Example — accept a batch of 1 through 64 items. The HTTP adapter must reject
invalid counts before enqueuing. Clarify whether strings are accepted and
whether the limit applies per request or per tenant. Assume validated integers
and a per-request limit here. Keep the queue interface unchanged.

| Slice | Test and expected evidence | Implementation |
|---|---|---|
| B1 | 64 accepted, 65 rejected | change upper bound in `batch.py` |
| B2 | 0 and negative rejected, 1 accepted | enforce lower bound |
| B3 | invalid request returns 400, queue untouched | validate before enqueue |

## Boundary example for pytest

Given an existing `accepts(n)` returning `1 <= n < 64`, run B1 first.

```python
import pytest
from batch import accepts

@pytest.mark.parametrize("n, expected", [(64, True), (65, False)])
def test_upper_bound(n, expected):
    assert accepts(n) is expected
```

Expect the assertion for 64 to fail. Change the predicate to `1 <= n <= 64`.
Rerun B1, then add B2 and B3. For B3 inject a recording queue and check
both response and call count. Use function-scoped fixtures and `tmp_path`
for file outputs. Freeze time and record random seeds for reproduction.
Check that reverting the boundary change would be caught.

## Choose commands from the repository

Run from the correct root in an authorized build area. Inspect wrappers,
build hooks and dependency availability first. Adapt names to real targets.

| Stack | Focused check | Wider check and common trap |
|---|---|---|
| Python | `python -m pytest -q tests/test_batch.py -k upper_bound` | `python -m pytest -q` and configured type checks. Check collection count. |
| C | `cmake --build build --target test_batch` then `ctest --test-dir build -R batch --output-on-failure` | Run all CTest tests. Exercise signed limits, ownership and error returns under available sanitizers. |
| C++ | Build configured test target, then `ctest --test-dir build -R Queue` | Run full CTest with matching configuration. Check lifetimes, exception paths and iterator invalidation. |
| MATLAB | `matlab -batch "r=runtests('tests/TestBatch.m'); assert(numel(r)>0); assertSuccess(r)"` | Repeat for tests directory with a clean path. Verify release and toolboxes. |
| Java | `./mvnw -Dtest=BatchTest test` | `./mvnw verify` or the project's Gradle equivalent. Inspect skipped integration tests and JDK version. |
| PowerShell | `Invoke-Pester -Path ./tests/Batch.Tests.ps1 -PassThru` | Capture full Pester result, require positive count and Passed. Test supported editions, paths with spaces and native exit codes. |

Record runner, version, working directory, input fixtures, exit and actual
assertions executed. Zero matching tests cannot discharge a case.

Workflow inputs include REPO-01 TDD and writing plans (MIT) and REPO-18
clean-code and python-testing (Apache-2.0).
