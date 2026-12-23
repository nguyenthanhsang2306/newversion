---
name: git-branch-hygiene
description: "Use when managing Git branches, worktrees, read-only branch diffs, repo syncing (Kaggle/Colab/GitHub), or preventing accidental commits/merges. Not for debugging failing tests."
license: MIT-Custom
---

# Git branch hygiene

## Read-only by default

Identify the repository root, current branch or detached HEAD, upstream,
base, target and worktree paths. For inspection leave files, index, refs
and network unchanged. Use separate commands. Never chain status with
checkout or pull. Avoid `&&` in PowerShell 5.1.

```text
git --no-optional-locks status --porcelain=v1 --branch --untracked-files=all
git branch -a
git worktree list --porcelain
git diff --cached --name-status
git show main:README.md
git diff main topic
git diff main...topic
```

Replace example refs with verified names. Read every status line. Exit 0
can describe a dirty tree. Distinguish staged, unstaged and untracked files.
Two tips compare snapshots. Three dots compare the merge base to topic.
If refs are absent or stale, state the local limit before any requested sync.

## Protect branches and user files

- Never auto-commit, push or merge. Require explicit user direction for
  each action and confirm exact source, destination and scope.
- Keep template `main` locked. Only an explicitly requested shared scaffold
  upgrade belongs there. Keep experiments and outputs on their own branches.
- A deliverables question requires a list. Never delete, move, archive,
  stage, stash, switch or pull just to answer it.
- Preserve untracked, ignored and never-committed work. Avoid broad staging.
  Stop on divergence, unexpected dirt or uncertain ownership.

## Worktrees and ignores

Check for existing isolation before creating anything. For an authorized
in-repo worktree verify the parent is excluded by the intended `.gitignore`
using `git check-ignore -v` before creation. Stop if ineffective.
Verify base SHA, unused branch and destination. Run baseline tests in
the isolated checkout before edits. Preserve failures for comparison.

Use [branch and cloud recipes](references/multi-branch-and-cloud-sync.md)
for worktree checks, the unignore ladder, opt-in `info/exclude`, sibling
file recovery and safe Kaggle/Colab reruns. Never hide core project files
or auto-untrack a file to satisfy an ignore rule.

## Completion and integration

1. Recheck branch, base, working tree, staged diff and branch-only changes.
   Identify unexpected notebooks, binary weights, credentials and backups.
2. Require a passing baseline and fresh relevant tests on the exact topic
   before integration. Record commands, counts, exits and unresolved gaps.
3. Offer keeping the isolated branch, a reviewed PR or an authorized local
   integration into a permitted base. Failed or unavailable tests block
   integration. Keep the branch and worktree intact by default.
4. After authorized integration verify resulting revision, tests and status.
   Never infer remote state from a local result. Require separate permission
   before cleanup and check untracked and ignored files again.
