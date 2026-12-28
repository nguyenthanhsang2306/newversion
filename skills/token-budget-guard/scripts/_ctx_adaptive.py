"""Adaptive context planner (DIRECT/TARGETED/MULTI_SOURCE/DEEP), heading-aware reads, failure-first log summaries, and hash-invalidated context cache (<25 KB, stdlib)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _ctx_ledger import _is_reparse_or_link as _is_reparse_point  # noqa: E402
from _ctx_redaction import (  # noqa: E402
    DEFAULT_PATH_MODE,
    _ctx_hook,
    _sanitize_display_path,
    redact_secrets,
)

CONTEXT_MODES: tuple[str, ...] = ("DIRECT", "TARGETED", "MULTI_SOURCE", "DEEP")

_CRITICAL_LINE_RE = re.compile(
    r"(?:ERROR|FATAL|CRITICAL|FAIL(?:ED)?|Traceback|Exception|AssertionError|WARNING|"
    r"SAFETY_OVERRIDE_REQUIRED|SAFETY_STATE_UNVERIFIED|WNS|TNS|\b\d+(?:\.\d+)?\s*(?:uA|mA|A|mV|V|MHz|kHz|Hz|ms|us|ns)\b|"
    r"File \".*?\", line \d+|:[0-9]+:(?:[0-9]+:)?\s*(?:error|warning)|=\s*[^=\n]+)",
    re.I,
)
_FORMULA_OR_SIG_RE = re.compile(
    r"(?:^\s*(?:def|class|fn|async\s+def|module|static\s+|void\s+|int\s+|uint\w+_t\s+)\b|\$\$.*?\$\$|\\[a-zA-Z]+\{)",
)


def plan_context_mode(
    prompt: str,
    *,
    num_files: int = 1,
    total_bytes: int = 0,
    cross_document: bool = False,
    full_research: bool = False,
) -> dict[str, Any]:
    """Automatically select DIRECT/TARGETED/MULTI_SOURCE/DEEP without requiring user mode flags."""
    p_low = (prompt or "").lower()
    is_deep = bool(
        full_research
        or num_files >= 8
        or total_bytes >= 120000
        or re.search(r"\b(?:systematic\s+review|prisma|deep\s+research|entire\s+repo|full\s+audit|architecture\s+overhaul)\b", p_low)
    )
    if is_deep:
        mode = "DEEP"
        reason = "complex_research_or_large_codebase"
    elif cross_document or num_files >= 3 or total_bytes >= 30000:
        mode = "MULTI_SOURCE"
        reason = "cross_document_or_multi_file_debugging"
    elif num_files == 1 and total_bytes < 2500 and len(prompt) < 160 and not re.search(
        r"\b(?:debug|traceback|error|fail|crash|fix|bug|exercise|derive|verify|solve|prove|log|uart|dma)\b",
        p_low,
    ):
        mode = "DIRECT"
        reason = "short_question_minimal_context"
    else:
        mode = "TARGETED"
        reason = "single_exercise_or_focused_snippet"

    return {
        "schema_version": "1.0.0",
        "context_mode": mode,
        "reason": reason,
        "load_full_references": mode == "DEEP",
        "prefer_heading_aware_read": mode in ("TARGETED", "MULTI_SOURCE"),
        "prefer_failure_first_log": mode in ("TARGETED", "MULTI_SOURCE", "DEEP"),
        "preserve_guarantees": [
            "errors",
            "warnings",
            "numeric_values_and_units",
            "formulas",
            "api_signatures",
            "file_locations",
            "safety_evidence",
            "test_failures",
        ],
    }


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _check_safe_file(path: Path) -> Path:
    abs_p = Path(os.path.abspath(str(path)))
    cur = Path(abs_p.anchor) if abs_p.anchor else Path("/")
    rel = abs_p.relative_to(cur) if abs_p != cur else Path()
    for seg in rel.parts:
        cur = cur / seg
        if os.path.lexists(cur) and _is_reparse_point(cur):
            raise ValueError(f"Symlink/ReparsePoint refused: {cur}")
    if not abs_p.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    return abs_p


def read_headings_selective(
    file_path: Path,
    *,
    query: str = "",
    max_lines: int = 80,
    cache_path: Path | None = None,
    redaction_mode: str = "strict",
    path_mode: str = DEFAULT_PATH_MODE,
    env_hash: str = "",
) -> dict[str, Any]:
    """Selectively read only matching Markdown/text sections while suppressing repeated reads via hash validation."""
    safe_p = _check_safe_file(file_path)
    src_sha = _file_sha256(safe_p)
    cache_key = hashlib.sha256(f"{safe_p}:{src_sha}:{query}:{max_lines}:{redaction_mode}:{env_hash}".encode("utf-8")).hexdigest()[:24]

    if cache_path is not None and os.path.lexists(cache_path) and not _is_reparse_point(cache_path) and cache_path.is_file():
        try:
            cache_obj = json.loads(cache_path.read_text(encoding="utf-8"))
            ent = (cache_obj.get("entries") or {}).get(cache_key) if isinstance(cache_obj, dict) else None
            if (
                isinstance(ent, dict)
                and ent.get("source_sha256") == src_sha
                and ent.get("env_hash") == env_hash
                and isinstance(ent.get("sections"), list)
            ):
                return {
                    "file": _sanitize_display_path(safe_p, path_mode=path_mode),
                    "source_sha256": src_sha,
                    "cache_hit": True,
                    "duplicate_suppressed": True,
                    "total_sections": ent["total_sections"],
                    "returned_sections": len(ent["sections"]),
                    "sections": ent["sections"],
                }
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    raw = safe_p.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    sections: list[dict[str, Any]] = []
    cur_title = "(preamble)"
    cur_start = 1
    buf: list[str] = []
    for idx, ln in enumerate(lines, 1):
        if re.match(r"^#{1,6}\s+", ln):
            if buf or cur_title != "(preamble)":
                sections.append({"heading": cur_title, "start_line": cur_start, "end_line": idx - 1, "text": "\n".join(buf)})
            cur_title = ln.lstrip("#").strip()
            cur_start = idx
            buf = [ln]
        else:
            buf.append(ln)
    if buf or not sections:
        sections.append({"heading": cur_title, "start_line": cur_start, "end_line": len(lines), "text": "\n".join(buf)})

    q_toks = {t for t in re.findall(r"[a-z0-9_.-]+", (query or "").lower()) if len(t) >= 2}
    scored: list[tuple[int, dict[str, Any]]] = []
    for sec in sections:
        hay = (sec["heading"] + "\n" + sec["text"]).lower()
        hits = sum(2 if t in sec["heading"].lower() else 1 for t in q_toks if t in hay)
        has_safety = "SAFETY" in sec["text"] or "WARNING" in sec["text"] or _FORMULA_OR_SIG_RE.search(sec["text"])
        if not q_toks or hits > 0 or has_safety:
            scored.append((hits + (1 if has_safety else 0), sec))

    scored.sort(key=lambda it: (-it[0], it[1]["start_line"]))
    chosen: list[dict[str, Any]] = []
    used_lines = 0
    seen_hashes: set[str] = set()
    for _, sec in scored:
        sec_norm = " ".join(sec["text"].split())
        sh = hashlib.sha256(sec_norm.encode("utf-8")).hexdigest()[:16]
        if sh in seen_hashes:
            continue
        seen_hashes.add(sh)
        sec_lines = sec["text"].splitlines()
        if chosen and used_lines + len(sec_lines) > max_lines:
            continue
        red_txt, _ = _ctx_hook("redact_secrets", redact_secrets)("\n".join(sec_lines[:max_lines]), redaction_mode=redaction_mode)
        chosen.append({
            "heading": sec["heading"],
            "start_line": sec["start_line"],
            "end_line": sec["end_line"],
            "content": red_txt,
        })
        used_lines += len(sec_lines)

    res = {
        "file": _sanitize_display_path(safe_p, path_mode=path_mode),
        "source_sha256": src_sha,
        "cache_hit": False,
        "duplicate_suppressed": True,
        "total_sections": len(sections),
        "returned_sections": len(chosen),
        "sections": chosen,
    }
    if cache_path is not None:
        cp_abs = Path(os.path.abspath(str(cache_path)))
        cur_c = Path(cp_abs.anchor) if cp_abs.anchor else Path("/")
        for seg in cp_abs.relative_to(cur_c).parts:
            cur_c = cur_c / seg
            if os.path.lexists(cur_c) and _is_reparse_point(cur_c):
                raise ValueError(f"Symlink/ReparsePoint refused in cache path: {cur_c}")
        if cp_abs.exists() and getattr(os.lstat(cp_abs), "st_nlink", 1) > 1:
            raise ValueError(f"Hardlink refused in cache path: {cp_abs}")
        if cp_abs.suffix.lower() != ".json":
            raise ValueError(f"Cache file must use .json extension: {cp_abs.name}")
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        existing: dict[str, Any] = {}
        if cache_path.is_file():
            try:
                loaded = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("entries"), dict):
                    existing = {k: v for k, v in loaded["entries"].items() if isinstance(v, dict) and v.get("env_hash") == env_hash}
            except (OSError, json.JSONDecodeError):
                existing = {}
        existing[cache_key] = {
            "source_sha256": src_sha,
            "env_hash": env_hash,
            "total_sections": len(sections),
            "sections": chosen,
        }
        payload = (json.dumps({"schema_version": "1.0.0", "entries": existing}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        fd, tmp = tempfile.mkstemp(prefix=".hc_", suffix=".tmp", dir=str(cache_path.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
            os.replace(tmp, cache_path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    return res


def extract_failure_first_summary(
    log_path: Path,
    *,
    max_lines: int = 60,
    redaction_mode: str = "strict",
    path_mode: str = DEFAULT_PATH_MODE,
) -> dict[str, Any]:
    """Failure-first selective log extractor retaining errors, warnings, units, formulas, signatures, and locations."""
    safe_p = _check_safe_file(log_path)
    lines = safe_p.read_text(encoding="utf-8", errors="replace").splitlines()
    critical: list[str] = []
    seen_norm: set[str] = set()
    for idx, ln in enumerate(lines, 1):
        if _CRITICAL_LINE_RE.search(ln) or _FORMULA_OR_SIG_RE.search(ln):
            norm = " ".join(ln.split())
            if norm in seen_norm:
                continue
            seen_norm.add(norm)
            red_ln, _ = _ctx_hook("redact_secrets", redact_secrets)(ln, redaction_mode=redaction_mode)
            critical.append(f"L{idx}: {red_ln}")
            if len(critical) >= max_lines:
                break

    if not critical and lines:
        tail = lines[-min(15, len(lines)):]
        critical = [_ctx_hook("redact_secrets", redact_secrets)(ln, redaction_mode=redaction_mode)[0] for ln in tail]

    raw_bytes = sum(len(l.encode("utf-8")) for l in lines) + len(lines)
    comp_txt = "\n".join(critical)
    comp_bytes = len(comp_txt.encode("utf-8"))
    return {
        "schema_version": "1.0.0",
        "file": _sanitize_display_path(safe_p, path_mode=path_mode),
        "raw_lines": len(lines),
        "kept_lines": len(critical),
        "raw_bytes": raw_bytes,
        "compact_bytes": comp_bytes,
        "byte_reduction_pct": round(100.0 * (1.0 - comp_bytes / max(1, raw_bytes)), 2),
        "content": comp_txt,
    }
