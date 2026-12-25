"""Single Source of Truth synchronizer for shared Office scripts (docx, pptx, xlsx).

Maintains byte-for-byte parity between tools/office_common/ and
skills/{docx,pptx,xlsx}/scripts/office/ while preserving each skill's standalone
copyability.

Safety rules:
- Refuses symlinks/reparse points (including broken links and ancestors) BEFORE
  calling .resolve() across all modes (--check, --apply --dry-run, --apply).
- Refuses __pycache__ and .pyc files.
- Never deletes unexpected/unmanaged files in a target directory.
- Never modifies any file outside skills/<skill>/scripts/office/.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMON_DIR = ROOT / "tools" / "office_common"
OFFICE_SKILLS = ("docx", "pptx", "xlsx")


def _lexical_abs(path: Path) -> Path:
    return Path(os.path.abspath(os.fspath(path)))


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    if os.path.lexists(path):
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            return True
        attrs = getattr(st, "st_file_attributes", 0)
        return bool(attrs & 0x0400)
    return False


def _walk_fail(exc: OSError) -> None:
    raise exc


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _assert_no_reparse_ancestors(stop_root: Path | None, target: Path) -> None:
    cur = _lexical_abs(target)
    stop_abs = _lexical_abs(stop_root) if stop_root is not None else None
    while True:
        if cur.parent != cur and _is_reparse_point(cur):
            raise RuntimeError(f"Reparse point refused along path: {cur}")
        if (stop_abs is not None and cur == stop_abs) or cur.parent == cur:
            break
        cur = cur.parent


def collect_tree(base: Path) -> dict[str, str]:
    """Return {posix_rel_path: sha256} while rejecting reparse points and caches."""
    base_abs = _lexical_abs(base)
    _assert_no_reparse_ancestors(None, base_abs)
    if not os.path.lexists(base_abs) or not base_abs.is_dir():
        raise RuntimeError(f"Missing directory: {base_abs}")
    result: dict[str, str] = {}
    for cur_root, dirnames, filenames in os.walk(base_abs, topdown=True, followlinks=False, onerror=_walk_fail):
        wr = Path(cur_root)
        kept: list[str] = []
        for d in sorted(dirnames):
            dp = wr / d
            if _is_reparse_point(dp):
                raise RuntimeError(f"Reparse point refused: {dp}")
            if d.lower() in ("__pycache__", ".git"):
                raise RuntimeError(f"Forbidden directory refused: {dp}")
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            fp = wr / fn
            if _is_reparse_point(fp):
                raise RuntimeError(f"Reparse point refused: {fp}")
            if fn.lower().endswith(".pyc") or fn.lower() == ".git":
                raise RuntimeError(f"Forbidden file refused: {fp}")
            result[fp.relative_to(base_abs).as_posix()] = sha256_file(fp)
    return result


def _atomic_copy_bytes(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.", suffix=".tmp", dir=str(dst.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(src.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dst)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def sync_office(
    *,
    apply: bool = False,
    dry_run: bool = False,
    skills: tuple[str, ...] = OFFICE_SKILLS,
    common_dir: Path = COMMON_DIR,
    skills_root: Path | None = None,
) -> tuple[int, list[str]]:
    common_abs = _lexical_abs(common_dir)
    _assert_no_reparse_ancestors(None, common_abs)
    if skills_root is None:
        skills_abs = _lexical_abs(common_abs.parents[1] / "skills")
    else:
        skills_abs = _lexical_abs(skills_root)
    _assert_no_reparse_ancestors(None, skills_abs)

    src_map = collect_tree(common_abs)
    if not src_map:
        return 1, [f"SSOT directory is empty: {common_abs}"]

    messages: list[str] = []
    has_issues = False
    plan_copies: list[tuple[Path, Path, str]] = []
    skills_resolved = skills_abs.resolve()
    target_abs_map: dict[str, Path] = {}
    target_resolved_map: dict[str, Path] = {}

    for sk in skills:
        if sk not in OFFICE_SKILLS:
            return 1, [f"Unsupported Office skill: {sk!r}"]
        target_abs = _lexical_abs(skills_abs / sk / "scripts" / "office")
        _assert_no_reparse_ancestors(skills_abs, target_abs)
        target_resolved = target_abs.resolve()
        if not target_resolved.is_relative_to(skills_resolved):
            raise RuntimeError(f"Path escape refused: {target_abs}")
        target_abs_map[sk] = target_abs
        target_resolved_map[sk] = target_resolved

        dst_map = collect_tree(target_abs) if os.path.lexists(target_abs) else {}
        src_keys = set(src_map)
        dst_keys = set(dst_map)

        extra = sorted(dst_keys - src_keys)
        missing = sorted(src_keys - dst_keys)
        drifted = sorted(k for k in (src_keys & dst_keys) if src_map[k] != dst_map[k])

        if extra:
            has_issues = True
            for rel in extra:
                messages.append(f"REFUSE [{sk}] unexpected unmanaged file (not deleted): scripts/office/{rel}")
        for rel in missing:
            has_issues = True
            messages.append(f"MISSING [{sk}] scripts/office/{rel}")
            plan_copies.append((common_abs / rel, target_abs / rel, f"{sk}:scripts/office/{rel}"))
        for rel in drifted:
            has_issues = True
            messages.append(f"DRIFT [{sk}] scripts/office/{rel}")
            plan_copies.append((common_abs / rel, target_abs / rel, f"{sk}:scripts/office/{rel}"))

        if not extra and not missing and not drifted:
            messages.append(f"MATCH [{sk}] {len(src_map)}/{len(src_map)} files match tools/office_common")

    if not apply:
        return (1 if has_issues else 0), messages

    # Safety: refuse --apply if any unexpected unmanaged file exists anywhere in targets.
    if any(m.startswith("REFUSE ") for m in messages):
        messages.append("ABORTED: unexpected unmanaged files present; resolve manually before --apply.")
        return 1, messages

    if dry_run:
        messages.append(f"DRY-RUN: would sync {len(plan_copies)} file(s).")
        return 0, messages

    for src_f, dst_f, label in plan_copies:
        sk = label.split(":", 1)[0]
        _assert_no_reparse_ancestors(skills_abs, dst_f.parent)
        resolved_target = dst_f.resolve()
        if not resolved_target.is_relative_to(target_resolved_map[sk]):
            raise RuntimeError(f"Path escape refused: {dst_f}")
        _atomic_copy_bytes(src_f, dst_f)
        messages.append(f"SYNCED {label}")

    # Verify parity after apply
    for sk in skills:
        dst_map = collect_tree(target_abs_map[sk])
        if dst_map != src_map:
            messages.append(f"POST-APPLY MISMATCH for {sk}")
            return 1, messages
    return 0, messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check or synchronize tools/office_common across docx, pptx, xlsx.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Read-only parity check (default).")
    mode.add_argument("--apply", action="store_true", help="Copy canonical managed files to Office skills.")
    parser.add_argument("--dry-run", action="store_true", help="With --apply, preview writes without modifying disk.")
    parser.add_argument("--skills", default=",".join(OFFICE_SKILLS), help="Comma-separated Office skills subset.")
    parser.add_argument("--common-dir", type=Path, default=COMMON_DIR, help="Path to tools/office_common.")
    parser.add_argument("--skills-root", type=Path, default=None, help="Override skills root directory.")
    args = parser.parse_args(argv)

    selected = tuple(s.strip() for s in args.skills.split(",") if s.strip())
    rc, msgs = sync_office(
        apply=bool(args.apply),
        dry_run=bool(args.dry_run),
        skills=selected,
        common_dir=_lexical_abs(args.common_dir),
        skills_root=_lexical_abs(args.skills_root) if args.skills_root else None,
    )
    for m in msgs:
        print(m, file=sys.stderr if (rc != 0 and m.startswith(("REFUSE", "ABORTED", "POST-APPLY"))) else sys.stdout)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
