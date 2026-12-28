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
from typing import Any

_PROFILE_REL = Path(".agents-local") / "learner-profile.json"
_PII_OR_SECRET_RE = re.compile(
    r"(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|"
    + r"C:" + r"[\\/]Users[\\/]|"
    + r"/" + r"home/[^/\s]+|password\s*[:=]|api[_-]?key\s*[:=])",
    re.I,
)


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
    cur = root_abs
    for seg in _PROFILE_REL.parts:
        cur = cur / seg
        if os.path.lexists(cur) and _is_reparse(cur):
            raise ValueError(f"Symlink/ReparsePoint refused: {cur}")
    if not allow_missing and not cur.exists():
        raise FileNotFoundError(f"Opt-in learner profile not initialized: {cur}")
    if cur.exists():
        if not cur.is_file() or _is_reparse(cur):
            raise ValueError(f"Unsafe profile target: {cur}")
        if getattr(os.lstat(cur), "st_nlink", 1) > 1:
            raise ValueError(f"Hardlink refused for learner profile: {cur}")
    return cur


def _git_info_exclude_check(project_root: Path, *, allow_unexcluded: bool = False) -> None:
    if not (project_root / ".git").exists():
        return
    cp = subprocess.run(
        ["git", "-C", str(project_root), "check-ignore", "-q", ".agents-local/learner-profile.json"],
        capture_output=True,
        check=False,
    )
    if cp.returncode == 0 or allow_unexcluded:
        return
    raise RuntimeError(
        "GIT_PRIVACY_BLOCKED: exclude '.agents-local/' in .git/info/exclude before writing learner profile."
    )


def _assert_no_pii_or_secrets(obj: Any) -> None:
    raw = json.dumps(obj, ensure_ascii=False)
    m = _PII_OR_SECRET_RE.search(raw)
    if m:
        raise ValueError(f"Refusing PII/secret/personal path in learner profile: {m.group(0)[:24]}...")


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
    prof = inspect_profile(project_root)
    if prof is None or not prof.get("opt_in", False):
        raise RuntimeError("OPT_IN_REQUIRED: initialize learner profile with init_profile() first.")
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
        raise ValueError(f"Unsupported event_type: {event_type}")

    prof["last_verified_practice"] = {"topic": topic_clean, "event_type": event_type, "utc": _utc_now()}
    prof["updated_utc"] = _utc_now()
    _atomic_write_json(p, prof)
    return prof


def update_preferences(
    project_root: Path,
    *,
    preferred_language: str | None = None,
    default_depth: str | None = None,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    prof = inspect_profile(project_root)
    if prof is None:
        raise FileNotFoundError("Opt-in profile does not exist")
    _git_info_exclude_check(project_root, allow_unexcluded=allow_unexcluded)
    p = _safe_profile_path(project_root, allow_missing=False)
    if preferred_language:
        prof["learning_preferences"]["preferred_language"] = preferred_language
    if default_depth:
        prof["learning_preferences"]["default_depth"] = default_depth
    prof["updated_utc"] = _utc_now()
    _assert_no_pii_or_secrets(prof)
    _atomic_write_json(p, prof)
    return prof


def reset_profile(project_root: Path, *, allow_unexcluded: bool = False) -> dict[str, Any]:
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
    for name in ("init", "inspect", "reset", "delete", "record"):
        sp = sub.add_parser(name)
        sp.add_argument("--project-root", type=Path, required=True)
        if name in ("init", "reset", "record"):
            sp.add_argument("--allow-unexcluded", action="store_true")
        if name == "init":
            sp.add_argument("--force", action="store_true")
        if name == "record":
            sp.add_argument("--topic", required=True)
            sp.add_argument("--event", required=True, choices=("verified_mastery", "demonstrated_error", "clarifying_question"))
            sp.add_argument("--mistake", default="")
            sp.add_argument("--prereq", default="")
    args = parser.parse_args(argv)
    if args.cmd == "init":
        out = init_profile(args.project_root, force=args.force, allow_unexcluded=args.allow_unexcluded)
    elif args.cmd == "inspect":
        out = inspect_profile(args.project_root)
    elif args.cmd == "reset":
        out = reset_profile(args.project_root, allow_unexcluded=args.allow_unexcluded)
    elif args.cmd == "delete":
        out = {"deleted": delete_profile(args.project_root)}
    else:
        out = record_learning_event(
            args.project_root, topic=args.topic, event_type=args.event,
            mistake_tag=args.mistake, prereq_gap=args.prereq, allow_unexcluded=args.allow_unexcluded,
        )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
