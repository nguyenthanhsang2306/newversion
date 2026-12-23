# Branch comparison, isolation and notebook sync

## Snapshot or branch history

Use local inspection from the verified repository. Substitute actual refs
and paths. For strict read-only operation disable optional index refresh
and external diff/text conversion. Do not fetch during inspection.

```text
git rev-parse --show-toplevel
git branch --show-current
git --no-optional-locks status --porcelain=v1 --branch --untracked-files=all
git diff --no-ext-diff --no-textconv --name-status
git diff --cached --no-ext-diff --no-textconv --name-status
git show main:README.md
git show topic:src/train.py
git diff --no-ext-diff --no-textconv main topic -- src
git diff --no-ext-diff --no-textconv main...topic -- src
```

`A B` or `A..B` compares committed trees. `A...B` shows the change from
their merge base to B. A single ref such as `git diff --name-status main`
compares with the working tree and omits untracked files. Report missing
history, detached HEAD or an ambiguous base. Resolve local versus remote
tracking names explicitly. Never use a switch to inspect another branch.

### Cross-branch contamination

Inventory misplaced paths against the template and sibling tips. Determine
whether the valuable content is committed, staged, modified or untracked.
Preserve a recoverable copy before any requested move. Verify destination
ownership, diff, hash and tests in an isolated checkout. Remove the source
only when separately authorized after verifying the destination. Never
assume branch switching transfers uncommitted work safely.

## Authorized worktree creation

1. Read `git worktree list --porcelain` and `git rev-parse --show-toplevel`.
   Reuse an appropriate existing isolation. Verify allowed path, project
   preference, unused destination, branch availability and base SHA.
2. For a project-local parent, check the actual ignore source and final
   pattern. With an approved shared rule `/.worktrees/` an example is

```text
git check-ignore -v -- .worktrees/
git check-ignore -v -- .worktrees/topic/probe.txt
git ls-files -- .worktrees
git rev-parse --verify main
```

Require a positive exclusion for each path from the intended .gitignore,
no tracked entries and no negation overriding the rule. If missing, propose
the smallest authorized ignore edit and recheck, or use an approved external
destination. Do not silently edit or commit ignore rules.

3. Only for an explicit creation request with the verified example refs,
   `git worktree add -b topic .worktrees/topic main` creates the new branch
   and checkout. Prefer the pinned base commit when branch movement matters.
   Inspect status from both checkouts. Never force reuse of an occupied path.
4. Inspect project setup and run its baseline suite in the new tree before
   edits. Log command, revision, environment, counts, skips and failures.
   Stop integration on a failed or missing baseline. Preserve both trees.

## Shared ignore ladder and local exclusions

Put broad extension rules before exceptions. Reopen every excluded parent
in order and re-ignore its contents before allowing a specific child.

```gitignore
__pycache__/
*.pyc
.venv/
.idea/
.vscode/
data/
wandb/
*.pt
*.pth
*.ckpt
*.safetensors
*.npz
*.bak
/outputs/*
!/outputs/checkpoints/
/outputs/checkpoints/*
!/outputs/checkpoints/best_policy.npz
```

Check the allowlisted path and a sibling separately with
`git check-ignore -v --no-index -- <path>`. Inspect the winning pattern including negations.
Verify the best policy is visible and the sibling ignored. Review size and
privacy before any requested staging. Ignore rules do not affect tracked files.

For explicitly requested personal isolation resolve the shared local file
using `git rev-parse --git-path info/exclude` even in a linked worktree.
Check `git ls-files` first. Warn on tracked entries and leave them tracked.
Append only missing, confirmed personal paths in UTF-8 without BOM. Preserve
existing lines, ensure a newline boundary and avoid duplicates.

```gitignore
/.agent/
/.agents/
/AGENTS.md
/PROJECT_STATE.md
/progress.md
/skills-lock.json
/use-skills.ps1
```

Check every path independently with `git check-ignore -v` and inspect full
porcelain status. A combined zero exit can mean only one matched. Never hide
src, tests, docs, README or other project deliverables. A skeleton main
policy applies to that branch's content. Local excludes can affect linked
trees too. Keep secrets, student IDs and chat transcripts out of commits.

## Integration and template guard

Confirm base and destination, `git branch --show-current`, `git status -s`,
`git diff --name-status main`, `git diff --cached` and the committed
three-dot comparison. Check exact refspecs, topic test results and current
base baseline before proposing integration. Never auto-commit, push, merge,
open a PR or discard a worktree. Retest the integrated tree when authorized.

An optional local pre-push guard can block the **remote** destination even
when the local branch has a different name. Use only on request, inspect
`core.hooksPath` and existing hooks first, and preserve their behavior.
Example standalone LF shell hook logic for a locked template follows.

```sh
#!/bin/sh
while read -r local_name local_oid remote_name remote_oid
do
  if [ "$remote_name" = "refs/heads/main" ]; then
    echo "Template main is locked" >&2
    exit 1
  fi
done
exit 0
```

## Kaggle and Colab

Use a single absolute directory per project and branch. Example read-only
notebook preflight for an existing checkout follows. Choose the expected
path explicitly for the platform. Never print embedded remote credentials.

```python
from pathlib import Path
import subprocess

def inspect_checkout(folder, branch, expected_url):
    root = Path(folder).resolve()
    if not root.exists():
        return "absent: clone only when requested"
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-C", str(root), *args], text=True
        ).strip()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
        return "stop: nested or wrong repository"
    if git("remote", "get-url", "origin") != expected_url:
        return "stop: unexpected origin"
    if git("branch", "--show-current") != branch:
        return "stop: unexpected branch"
    if git("status", "--porcelain=v1", "--untracked-files=all"):
        return "stop: preserve local changes"
    return git("rev-parse", "HEAD")
```

- If already inside the checkout, reuse its verified absolute root. If
  absent and sync is authorized, clone the specified branch into the exact
  empty destination once. Stop on a non-repository or wrong origin.
- For an approved update protect data and outputs, fetch the requested
  remote and compare tips. Fast-forward only when explicitly authorized
  and clean. On divergence or Kaggle `ConcurrencyViolation`, refresh the
  remote notebook version and branch state, reconcile edits, then request
  the intended publish action. Never force or retry a stale commit.
- On Colab, with approved Drive persistence, copy allowed outputs under
  project/branch/config/seed after each completed seed. Verify hashes and
  completion markers before restoring on reconnect. Skip complete seeds,
  resume partial ones from intact checkpoints and never wipe data or outputs.
  Keep private source, secrets and sensitive logs local.

Worktree and completion concepts from REPO-01 using-git-worktrees and
finishing-a-development-branch (MIT).
