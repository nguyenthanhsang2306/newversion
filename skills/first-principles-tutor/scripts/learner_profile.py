"""Opt-in project-local adaptive learner profile manager (<20 KB, pure stdlib)."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
from typing import Any

_PROFILE_REL = Path(".agents-local") / "learner-profile.json"
_WIN_USER_PAT = re.compile(r"[A-Za-z]:[/\\]Users[/\\][^/\\\s\"']+", re.I)
_POSIX_USER_PAT = re.compile(r"(?:/" + r"home|/Users)/[^/\s\"']+")
_UNC_PAT = re.compile(r"(?:\\\\|//)[A-Za-z0-9_.-]+[/\\][^/\\\s\"']+")
_EMAIL_PAT = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SECRET_PAT = re.compile(
    r"(?:sk-[A-Za-z0-9_-]{12,}|gh[pou]_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|xox[bp]-[A-Za-z0-9-]+|"
    r"-----BEGIN[ A-Z0-9_-]*PRIVATE KEY-----|(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+)",
    re.I,
)
_ALLOWED_PREF_LANGS: frozenset[str] = frozenset({"vi", "en"})
_ALLOWED_PREF_DEPTHS: frozenset[str] = frozenset({"DIRECT", "TARGETED", "STANDARD", "DEEP"})
_REQUIRED_KEYS: frozenset[str] = frozenset({
    "schema_version", "opt_in", "mastered_topics", "weak_topics",
    "recurring_demonstrated_mistakes", "prerequisite_gaps", "learning_preferences",
    "last_verified_practice", "suggested_revision_topics",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_reparse(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    if path.is_symlink():
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x0400)


def _safe_profile_path(project_root: Path, *, allow_missing: bool = False) -> Path:
    root_abs = Path(os.path.abspath(str(project_root)))
    anchor = Path(root_abs.anchor) if root_abs.anchor else Path("/")
    scan = anchor
    for seg in (root_abs.relative_to(anchor).parts if root_abs != anchor else ()):
        scan = scan / seg
        if os.path.lexists(scan) and _is_reparse(scan):
            raise ValueError("PROFILE_PATH_UNSAFE: reparse point in project_root ancestor refused")
    if root_abs.exists() and not root_abs.is_dir():
        raise ValueError("PROFILE_PATH_UNSAFE: project_root is not a directory")
    cur = root_abs
    for seg in _PROFILE_REL.parts:
        cur = cur / seg
        if os.path.lexists(cur) and _is_reparse(cur):
            raise ValueError("PROFILE_PATH_UNSAFE: reparse point in profile path refused")
    if not allow_missing and not cur.exists():
        raise FileNotFoundError("Opt-in learner profile not initialized")
    if cur.exists():
        if not cur.is_file() or _is_reparse(cur) or getattr(os.lstat(cur), "st_nlink", 1) > 1:
            raise ValueError("PROFILE_PATH_UNSAFE: hardlink or non-regular file refused")
    return cur


def _has_ancestor_dotgit(probe_dir: Path) -> bool:
    cur = probe_dir
    while True:
        if os.path.lexists(cur / ".git"):
            return True
        if cur.parent == cur:
            return False
        cur = cur.parent


def _git_info_exclude_check(project_root: Path, *, allow_unexcluded: bool = False) -> None:
    root_abs = Path(os.path.abspath(str(project_root)))
    if not root_abs.exists():
        probe_dir = root_abs.parent
        while probe_dir != probe_dir.parent and not probe_dir.exists():
            probe_dir = probe_dir.parent
    else:
        probe_dir = root_abs
    has_ancestor_git = _has_ancestor_dotgit(probe_dir)
    try:
        top_cp = subprocess.run(
            ["git", "-C", str(probe_dir), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        if has_ancestor_git:
            raise RuntimeError("GIT_PRIVACY_BLOCKED: git binary unavailable inside Git repository") from exc
        return
    if top_cp.returncode != 0:
        if has_ancestor_git or "not a git repository" not in (top_cp.stderr or "").lower():
            raise RuntimeError("GIT_PRIVACY_BLOCKED: unable to verify Git worktree state cleanly")
        return
    top = Path(os.path.realpath(top_cp.stdout.strip()))
    real_root = Path(os.path.realpath(str(root_abs)))
    rel_target = os.path.relpath(str(real_root / _PROFILE_REL), str(top)).replace("\\", "/")
    if rel_target.startswith(".."):
        return

    # NEVER allow --allow-unexcluded to override tracked or staged profile state!
    ls_cp = subprocess.run(["git", "-C", str(top), "ls-files", "-z", "--", f":(literal){rel_target}"], capture_output=True, check=False)
    diff_cp = subprocess.run(["git", "-C", str(top), "diff", "--cached", "--name-only", "-z", "--", f":(literal){rel_target}"], capture_output=True, check=False)
    if ls_cp.returncode != 0 or diff_cp.returncode != 0:
        raise RuntimeError("GIT_PRIVACY_BLOCKED: git tracked/staged check failed")
    if ls_cp.stdout.strip(b"\x00") or diff_cp.stdout.strip(b"\x00"):
        raise RuntimeError("GIT_PRIVACY_BLOCKED: learner profile path is tracked or staged in Git")

    ign_cp = subprocess.run(["git", "-C", str(top), "check-ignore", "--no-index", "-v", "--", rel_target], capture_output=True, text=True, check=False)
    if ign_cp.returncode == 0:
        out_txt = (ign_cp.stdout or "").strip()
        if "!" in out_txt.split("\t", 1)[0]:
            raise RuntimeError("GIT_PRIVACY_BLOCKED: learner profile rule negated")
        return
    if ign_cp.returncode == 1 and allow_unexcluded:
        return
    raise RuntimeError(
        "GIT_PRIVACY_BLOCKED: exclude '.agents-local/' in .git/info/exclude before writing learner profile."
    )


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _iter_strings(k)
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for it in obj:
            yield from _iter_strings(it)


def _assert_no_pii_or_secrets(obj: Any) -> None:
    for s in _iter_strings(obj):
        raw_nfkc = unicodedata.normalize("NFKC", s)
        norm = raw_nfkc.replace("\\\\", "\\")
        if _WIN_USER_PAT.search(norm) or _POSIX_USER_PAT.search(norm) or _UNC_PAT.search(raw_nfkc) or _UNC_PAT.search(norm):
            raise ValueError("PROFILE_CONTENT_BLOCKED: personal path refused (details redacted)")
        if _EMAIL_PAT.search(norm):
            raise ValueError("PROFILE_CONTENT_BLOCKED: email/PII refused (details redacted)")
        if _SECRET_PAT.search(norm):
            raise ValueError("PROFILE_CONTENT_BLOCKED: secret/credential pattern refused (details redacted)")


def _validate_profile_schema(prof: Any) -> dict[str, Any]:
    if prof is None:
        raise RuntimeError("OPT_IN_REQUIRED: initialize learner profile with init_profile() first.")
    if not isinstance(prof, dict) or not _REQUIRED_KEYS.issubset(prof.keys()):
        raise ValueError("PROFILE_SCHEMA_INVALID: malformed learner profile object")
    if prof.get("opt_in") is not True:
        raise RuntimeError("OPT_IN_REQUIRED: strict opt_in=True consent required before modifying learner profile")
    for list_k in ("mastered_topics", "weak_topics", "recurring_demonstrated_mistakes", "prerequisite_gaps", "suggested_revision_topics"):
        val = prof.get(list_k)
        if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
            raise ValueError(f"PROFILE_SCHEMA_INVALID: {list_k} must be list[str]")
    prefs = prof.get("learning_preferences")
    if not isinstance(prefs, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in prefs.items()):
        raise ValueError("PROFILE_SCHEMA_INVALID: learning_preferences must be dict[str, str]")
    _assert_no_pii_or_secrets(prof)
    return prof


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(prefix=".lp_", suffix=".tmp", dir=str(path.parent))
    tmp_p = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
        os.replace(tmp_p, path)
    finally:
        if tmp_p.exists():
            try:
                tmp_p.unlink()
            except OSError:
                pass


def _empty_profile() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "opt_in": True,
        "updated_utc": _utc_now(),
        "mastered_topics": [],
        "weak_topics": [],
        "recurring_demonstrated_mistakes": [],
        "prerequisite_gaps": [],
        "learning_preferences": {
            "preferred_language": "vi",
            "default_depth": "STANDARD",
        },
        "last_verified_practice": None,
        "suggested_revision_topics": [],
    }


def init_profile(
    project_root: Path,
    *,
    force: bool = False,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    """Create opt-in project-local profile; never overwrites an existing file unless force=True."""
    _git_info_exclude_check(project_root, allow_unexcluded=allow_unexcluded)
    p = _safe_profile_path(project_root, allow_missing=True)
    if p.exists() and not force:
        raise FileExistsError(f"Profile already exists at {p}; pass force=True to reinitialize.")
    prof = _empty_profile()
    _atomic_write_json(p, prof)
    return prof


def inspect_profile(project_root: Path) -> dict[str, Any] | None:
    p = _safe_profile_path(project_root, allow_missing=True)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def record_learning_event(
    project_root: Path,
    *,
    topic: str,
    event_type: str,
    mistake_tag: str = "",
    prereq_gap: str = "",
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    """Update learner profile only from verified attempts; clarifying questions NEVER log mistakes/weak topics."""
    _assert_no_pii_or_secrets({"topic": topic, "mistake_tag": mistake_tag, "prereq_gap": prereq_gap})
    prof = _validate_profile_schema(inspect_profile(project_root))
    _git_info_exclude_check(project_root, allow_unexcluded=allow_unexcluded)
    p = _safe_profile_path(project_root, allow_missing=False)

    if event_type == "clarifying_question":
        # Strictly protect curiosity: clarifying questions never mark weak_topics or mistakes!
        return prof

    topic_clean = topic.strip()
    if not topic_clean:
        raise ValueError("topic must be non-empty")

    if event_type == "verified_mastery":
        if topic_clean not in prof["mastered_topics"]:
            prof["mastered_topics"].append(topic_clean)
        prof["weak_topics"] = [t for t in prof["weak_topics"] if t != topic_clean]
        prof["suggested_revision_topics"] = [t for t in prof["suggested_revision_topics"] if t != topic_clean]
    elif event_type == "demonstrated_error":
        if topic_clean not in prof["weak_topics"]:
            prof["weak_topics"].append(topic_clean)
        if topic_clean not in prof["suggested_revision_topics"]:
            prof["suggested_revision_topics"].append(topic_clean)
        if mistake_tag.strip() and mistake_tag.strip() not in prof["recurring_demonstrated_mistakes"]:
            prof["recurring_demonstrated_mistakes"].append(mistake_tag.strip())
        if prereq_gap.strip() and prereq_gap.strip() not in prof["prerequisite_gaps"]:
            prof["prerequisite_gaps"].append(prereq_gap.strip())
    else:
        raise ValueError("PROFILE_EVENT_UNSUPPORTED: unsupported event_type")

    prof["last_verified_practice"] = {"topic": topic_clean, "event_type": event_type, "utc": _utc_now()}
    prof["updated_utc"] = _utc_now()
    _validate_profile_schema(prof)
    _atomic_write_json(p, prof)
    return prof


def update_preferences(
    project_root: Path,
    *,
    preferred_language: str | None = None,
    default_depth: str | None = None,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    prof = _validate_profile_schema(inspect_profile(project_root))
    _git_info_exclude_check(project_root, allow_unexcluded=allow_unexcluded)
    p = _safe_profile_path(project_root, allow_missing=False)
    if preferred_language is not None:
        if preferred_language not in _ALLOWED_PREF_LANGS:
            raise ValueError("PROFILE_PREF_INVALID: preferred_language not in allowlist")
        prof["learning_preferences"]["preferred_language"] = preferred_language
    if default_depth is not None:
        if default_depth not in _ALLOWED_PREF_DEPTHS:
            raise ValueError("PROFILE_PREF_INVALID: default_depth not in allowlist")
        prof["learning_preferences"]["default_depth"] = default_depth
    prof["updated_utc"] = _utc_now()
    _validate_profile_schema(prof)
    _atomic_write_json(p, prof)
    return prof


def reset_profile(project_root: Path, *, allow_unexcluded: bool = False) -> dict[str, Any]:
    """Reset learning progress ONLY while preserving existing opt_in consent (never re-enables opt_in=False)."""
    existing = inspect_profile(project_root)
    if existing is None or existing.get("opt_in") is not True:
        raise RuntimeError("OPT_IN_REQUIRED: reset cannot re-grant opt-in consent when opt_in is absent or false")
    return init_profile(project_root, force=True, allow_unexcluded=allow_unexcluded)


def delete_profile(project_root: Path) -> bool:
    p = _safe_profile_path(project_root, allow_missing=True)
    if not p.exists():
        return False
    p.unlink()
    try:
        p.parent.rmdir()
    except OSError:
        pass
    return True


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Opt-in project-local learner profile CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("init", "init-opt-in", "inspect", "reset", "delete", "record", "preferences"):
        sp = sub.add_parser(name)
        sp.add_argument("--project-root", type=Path, required=True)
        if name in ("init", "init-opt-in", "reset", "record", "preferences"):
            sp.add_argument("--allow-unexcluded", action="store_true")
        if name in ("init", "init-opt-in"):
            sp.add_argument("--force", action="store_true")
        if name == "record":
            sp.add_argument("--topic", required=True)
            sp.add_argument("--event", required=True, choices=("verified_mastery", "demonstrated_error", "clarifying_question"))
            sp.add_argument("--mistake", default="")
            sp.add_argument("--prereq", default="")
        if name == "preferences":
            sp.add_argument("--preferred-language", default=None)
            sp.add_argument("--default-depth", default=None)
    args = parser.parse_args(argv)
    if args.cmd in ("init", "init-opt-in"):
        out = init_profile(args.project_root, force=args.force, allow_unexcluded=args.allow_unexcluded)
    elif args.cmd == "inspect":
        out = inspect_profile(args.project_root)
    elif args.cmd == "reset":
        out = reset_profile(args.project_root, allow_unexcluded=args.allow_unexcluded)
    elif args.cmd == "delete":
        out = {"deleted": delete_profile(args.project_root)}
    elif args.cmd == "preferences":
        out = update_preferences(args.project_root, preferred_language=args.preferred_language, default_depth=args.default_depth, allow_unexcluded=args.allow_unexcluded)
    else:
        out = record_learning_event(
            args.project_root, topic=args.topic, event_type=args.event,
            mistake_tag=args.mistake, prereq_gap=args.prereq, allow_unexcluded=args.allow_unexcluded,
        )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
