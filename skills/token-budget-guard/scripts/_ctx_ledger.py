"""Ledger validation, atomic JSON I/O, and block-hash refetch helpers for context_opt."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _ctx_redaction as _red  # noqa: E402

ALLOWED_LEDGER_KEYS = frozenset({"schema_version", "files", "repo_root", "repo_files"})
BLOCK_SIZE = 16
LEGACY_REMEDIATION = (
    "Legacy ledger contains plaintext snapshot_lines and was left untouched. "
    "Inspect/remove manually or pass a new --ledger path."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_path(raw: str | Path) -> str:
    p = Path(raw).resolve()
    return os.path.normcase(str(p))


def _load_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_json(path: Path | None, data: dict[str, Any]) -> None:
    if not path:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False)
    try:
        with tmp:
            json.dump(data, tmp, indent=2)
            tmp.write("\n")
        os.replace(tmp.name, path)
    except BaseException:
        Path(tmp.name).unlink(missing_ok=True)
        raise


def _format_slice(lines: list[str], start: int, end: int) -> str:
    lo = max(1, start)
    hi = min(len(lines), end)
    if lo > hi:
        return ""
    return "\n".join(f"{idx}: {lines[idx - 1]}" for idx in range(lo, hi + 1))


def _is_reparse_or_link(path: Path) -> bool:
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    rep_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    if attrs & rep_flag:
        return True
    return bool(getattr(os.path, "isjunction", lambda _p: False)(path))


def _valid_minimal_v1_file_entry(entry: Any) -> bool:
    if not isinstance(entry, dict) or "sha256" not in entry or not set(entry) <= {"sha256", "bytes", "total_lines"}:
        return False
    if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
        return False
    for opt_key in ("bytes", "total_lines"):
        if opt_key in entry and (type(entry[opt_key]) is not int or entry[opt_key] < 0):
            return False
    return True


def _valid_repo_file_entry(entry: Any) -> bool:
    if not isinstance(entry, dict) or set(entry) != {"sha256", "bytes"}:
        return False
    return (
        isinstance(entry["sha256"], str)
        and bool(re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]))
        and type(entry["bytes"]) is int
        and entry["bytes"] >= 0
    )


def _valid_rel_repo_path(rel: Any) -> bool:
    if not isinstance(rel, str) or not rel or any(ch in rel for ch in ("\x00", "\n", "\r")):
        return False
    if (
        _red._is_windows_abs_str(rel)
        or _red._is_posix_abs_str(rel)
        or _red._is_unc_str(rel)
        or _red._is_drive_relative_str(rel)
    ):
        return False
    if rel.startswith(("/", "\\")):
        return False
    p_posix = PurePosixPath(rel.replace("\\", "/"))
    p_win = PureWindowsPath(rel)
    return (
        not p_posix.is_absolute()
        and not p_win.is_absolute()
        and ".." not in p_posix.parts
        and ".." not in p_win.parts
    )


def _validate_ledger_dict(ledger: Any) -> dict[str, Any]:
    """Accept only empty objects or recognized context_opt ledger schemas."""
    if not isinstance(ledger, dict):
        raise ValueError("Refusing to overwrite non-ledger JSON file.")
    extra = set(ledger) - ALLOWED_LEDGER_KEYS
    if extra:
        raise ValueError(f"Refusing to overwrite non-ledger JSON file (unexpected keys: {sorted(extra)[:5]}).")
    if "schema_version" in ledger and (type(ledger["schema_version"]) is not int or ledger["schema_version"] not in (1, 2)):
        raise ValueError("Unsupported ledger schema_version; refusing to overwrite.")
    if "repo_root" in ledger:
        rr = ledger["repo_root"]
        if not isinstance(rr, str) or not rr or not Path(rr).is_absolute():
            raise ValueError("Invalid ledger 'repo_root' field; refusing to overwrite.")
    if "files" in ledger:
        if not isinstance(ledger["files"], dict):
            raise ValueError("Invalid ledger 'files' field; refusing to overwrite.")
        is_v2 = ledger.get("schema_version") == 2
        for k, v in ledger["files"].items():
            if not isinstance(k, str) or not k or not Path(k).is_absolute():
                raise ValueError("Invalid ledger 'files' entry; refusing to overwrite.")
            valid_val = _valid_entry(v) if is_v2 else (_valid_entry(v) or _valid_minimal_v1_file_entry(v))
            if not valid_val:
                raise ValueError("Invalid ledger 'files' entry; refusing to overwrite.")
    if "repo_files" in ledger:
        if not isinstance(ledger["repo_files"], dict):
            raise ValueError("Invalid ledger 'repo_files' field; refusing to overwrite.")
        for k, v in ledger["repo_files"].items():
            if not _valid_rel_repo_path(k) or not _valid_repo_file_entry(v):
                raise ValueError("Invalid ledger 'repo_files' entry; refusing to overwrite.")
    return ledger


def _snapshot_count(value: Any) -> int:
    if isinstance(value, dict):
        return int("snapshot_lines" in value) + sum(
            _snapshot_count(v) for k, v in value.items() if k != "snapshot_lines"
        )
    if isinstance(value, list):
        return sum(map(_snapshot_count, value))
    return 0


def _valid_entry(entry: Any) -> bool:
    """Only carry forward the exact hash-only schema, never arbitrary cached fields."""
    if not isinstance(entry, dict) or set(entry) != {"sha256", "bytes", "total_lines", "block_size", "block_hashes"}:
        return False
    if any(type(entry[k]) is not int or entry[k] < 0 for k in ("total_lines", "bytes", "block_size")):
        return False
    if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
        return False
    blocks, total = entry["block_hashes"], entry["total_lines"]
    if entry["block_size"] != BLOCK_SIZE or not isinstance(blocks, list) or len(blocks) != (total + BLOCK_SIZE - 1) // BLOCK_SIZE:
        return False
    return all(
        isinstance(b, dict) and set(b) == {"start", "end", "sha256"}
        and type(b["start"]) is int and type(b["end"]) is int
        and b["start"] == i * BLOCK_SIZE + 1 and b["end"] == min(total, (i + 1) * BLOCK_SIZE)
        and isinstance(b["sha256"], str) and bool(re.fullmatch(r"[0-9a-f]{64}", b["sha256"]))
        for i, b in enumerate(blocks)
    )


def _delta_ranges(prev: dict[str, Any], blocks: list[dict[str, Any]], total: int) -> tuple[list[list[int]], bool]:
    """Compare fixed positions. A missing old tail maps to context at the new EOF."""
    if not _valid_entry(prev):
        return [], False
    old = prev["block_hashes"]
    count = max(len(old), len(blocks))
    changed = [
        i for i in range(count)
        if i >= len(old) or i >= len(blocks) or old[i]["sha256"] != blocks[i]["sha256"]
    ]
    ranges: list[list[int]] = []
    for i in changed:
        lo = max(1, min(total, i * BLOCK_SIZE) - 1)
        hi = min(total, (i + 1) * BLOCK_SIZE + 2)
        if ranges and lo <= ranges[-1][1] + 1:
            ranges[-1][1] = hi
        else:
            ranges.append([lo, hi])
    return ranges, len(changed) <= 0.6 * count


def _number_rows(rows: list[bytes], start: int) -> str:
    return "\n".join(
        f"{i}: {row.decode('utf-8', errors='replace')}" for i, row in enumerate(rows, start)
    )


def _refetch(source: Path, rows: list[bytes], ranges: list[list[int]],
             display_rows: list[bytes] | None = None) -> str:
    """Read selected byte spans and check that they still match the hashed source."""
    offsets = [0]
    for row in rows:
        offsets.append(offsets[-1] + len(row))
    snippets = []
    with source.open("rb") as stream:
        for lo, hi in ranges:
            if hi < lo:
                continue
            stream.seek(offsets[lo - 1])
            data = stream.read(offsets[hi] - offsets[lo - 1])
            if data != b"".join(rows[lo - 1:hi]):
                raise OSError("Source changed during refetch. Retry read-guard.")
            selected = data.splitlines() if display_rows is None else display_rows[lo - 1:hi]
            snippets.append(_number_rows(selected, lo))
    return "\n...\n".join(snippets)


def _resolve_redaction_policy(redact: Any, redaction_mode: str | None) -> tuple[bool, str, str]:
    if type(redact) is not bool:
        raise ValueError("redact must be a bool (True or False).")
    if not redact and redaction_mode is not None:
        raise ValueError("Cannot combine redact=False with an explicit redaction_mode.")
    effective_mode = _red._validate_redaction_mode(
        redaction_mode if redaction_mode is not None else _red.DEFAULT_REDACTION_MODE
    )
    return redact, effective_mode, (effective_mode if redact else "raw_source")
