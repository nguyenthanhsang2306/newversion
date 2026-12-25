"""Log compression, incremental repo delta, handoff packing, and mode recommendation for context_opt."""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _ctx_ledger as _led  # noqa: E402
import _ctx_redaction as _red  # noqa: E402

DEFAULT_EXCLUDES = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "build",
        "dist",
        "target",
        "outputs",
        "db",
        "incremental_db",
        "work",
        "Debug",
        "Release",
        ".agents-tx",
        ".next",
    }
)

PYTEST_NOISE_RE = re.compile(
    r"^(?:\s*[\.sFxX]+\s*$|\s*\S+::\S+\s+(?:PASSED|XFAIL|SKIPPED)\b|\s*test_\S+\s+.*\b(?:PASSED|OK)\b|"
    r"\s*PASSED\s+\S+|\s*Collecting\s+|\s*Using cached\s+|\s*platform\s+\S+\s+--\s+Python)",
    re.IGNORECASE,
)
GCC_NOISE_RE = re.compile(
    r"^(?:\s*\[\s*\d+%\]\s+(?:Building|Linking|Generating)\s+|\s*(?:CC|CXX|LD|AR|AS)\s+\S+\s*$|\s*In file included from\s+)"
)
MODELSIM_NOISE_RE = re.compile(
    r"^(?:#\s*(?:Loading|Compiling|Start time:|End time:|--\s*Compiling\s+(?:module|entity)|vsim\s+))"
)
GENERIC_NOISE_RE = re.compile(
    r"^(?:\s*\.\.\.\s*ok\s*$|\s*✓\s+|\s*(?:Downloading|Fetching|Fresh|Resolving|Preparing)\s+)",
    re.IGNORECASE,
)


def _protected_lines(lines: list[str]) -> tuple[set[int], dict[str, Any]]:
    """Classify the entire input, including head and tail, before any deduplication."""
    protected: set[int] = set()
    exits: list[int] = []
    errors = warnings = bib_depth = 0
    in_trace = False
    tex_stack: list[str] = []
    for idx, line in enumerate(lines):
        is_exit = bool(_red.EXIT_RE.search(line))
        is_error = bool(_red.ERROR_RE.search(line))
        is_warning = bool(_red.WARNING_RE.search(line))
        if is_exit:
            exits.append(idx + 1)
        errors += is_error
        warnings += is_warning

        if _red.TRACE_START_RE.search(line):
            in_trace = True
        if in_trace:
            protected.add(idx)
            if _red.TRACE_END_RE.match(line) and not _red.TRACE_START_RE.search(line):
                in_trace = False

        bib = _red.BIB_START_RE.search(line)
        if bib_depth or bib:
            protected.add(idx)
            fragment = line if bib_depth else line[bib.start():]
            for brace in re.finditer(r"(?<!\\)[{}]", fragment):
                bib_depth += 1 if brace[0] == "{" else -1
                if bib_depth == 0:
                    break

        if tex_stack:
            protected.add(idx)
        for match in _red.TEX_DELIMITER_RE.finditer(line):
            protected.add(idx)
            token = match[0]
            if tex_stack and token == tex_stack[-1]:
                tex_stack.pop()
            elif token.startswith(r"\begin"):
                tex_stack.append(token.replace(r"\begin", r"\end", 1))
            elif token in ("$$", r"\[", r"\("):
                tex_stack.append({"$$": "$$", r"\[": r"\]", r"\(": r"\)"}[token])

        if (
            is_exit
            or is_error
            or is_warning
            or _red.CRITICAL_SIGNAL_RE.search(line)
            or _red.SCIENTIFIC_KEEP_RE.search(line)
        ):
            protected.add(idx)
    return protected, {
        "exit_code_lines": exits,
        "error_count": errors,
        "warning_count": warnings,
        "critical_line_numbers": [i + 1 for i in sorted(protected)],
    }


def _is_noise_line(line: str, profile: str) -> bool:
    if profile == "pytest":
        return bool(PYTEST_NOISE_RE.match(line))
    if profile == "gcc":
        return bool(GCC_NOISE_RE.match(line))
    if profile == "modelsim":
        return bool(MODELSIM_NOISE_RE.match(line))
    return bool(
        PYTEST_NOISE_RE.match(line)
        or GCC_NOISE_RE.match(line)
        or MODELSIM_NOISE_RE.match(line)
        or GENERIC_NOISE_RE.match(line)
    )


def compress_log(
    text: str,
    *,
    profile: str = "auto",
    raw_out: Path | None = None,
    full: bool = False,
    tail_lines: int = 12,
    head_lines: int = 6,
    process_exit_code: int | None = None,
    redaction_mode: str = _red.DEFAULT_REDACTION_MODE,
    path_mode: str = _red.DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Keep diagnostics and scientific blocks intact, collapsing ordinary repetition."""
    mode = _red._validate_redaction_mode(redaction_mode)
    pm = _red._validate_path_mode(path_mode)
    redacted_raw, redaction_count = _red._ctx_hook("redact_secrets", _red.redact_secrets)(text, redaction_mode=mode)
    lines = _red.ANSI_RE.sub("", redacted_raw).splitlines()
    n = len(lines)
    protected, summary = _protected_lines(lines)
    kept = protected.copy()
    seen_templates: dict[str, int] = {}
    for idx, line in enumerate(lines):
        if idx < head_lines or idx >= n - tail_lines:
            kept.add(idx)
        if idx in protected:
            if _red.ERROR_RE.search(line) or _red.TRACE_START_RE.search(line):
                kept.update(range(max(0, idx - 1), min(n, idx + 3)))
            continue
        if not line.strip() or _is_noise_line(line, profile):
            continue
        template = re.sub(r"\b\d+(?:\.\d+)?\b", "<N>", line.strip())
        seen_templates[template] = seen_templates.get(template, 0) + 1
        if seen_templates[template] <= 2:
            kept.add(idx)
    summary["template_counts"] = seen_templates

    result = {
        "status": "FULL_LOSSLESS" if full else "COMPRESSED",
        "redaction_mode": mode,
        "process_exit_code": process_exit_code,
        "diagnostics_summary": summary,
        "raw_bytes": len(text.encode("utf-8", errors="replace")),
        "raw_lines": n,
        "redactions": redaction_count,
        "raw_out": None,
    }
    if raw_out is not None:
        payload = redacted_raw.encode("utf-8")
        tmp_name: str | None = None
        try:
            if raw_out.exists() and _led._is_reparse_or_link(raw_out):
                raise OSError("Refusing symlink/reparse point raw_out destination")
            raw_out.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="wb", dir=raw_out.parent, suffix=".tmp", delete=False) as tf:
                tmp_name = tf.name
                tf.write(payload)
            if Path(tmp_name).read_bytes() != payload:
                raise OSError("Raw copy verification failed")
            os.replace(tmp_name, raw_out)
            tmp_name = None
        except OSError:
            if tmp_name:
                Path(tmp_name).unlink(missing_ok=True)
            result["raw_out_error"] = "Could not save and verify the redacted log."
        else:
            display_raw_out = _red._sanitize_display_path(raw_out, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
            result.update(raw_out=display_raw_out, raw_out_sha256=_led.sha256_bytes(payload))

    if full:
        result.update(evidence_status="FULL_LOSSLESS", content=redacted_raw, dropped_lines=0,
                      compressed_bytes=len(redacted_raw.encode("utf-8")), compressed_lines=n)
        return result

    dropped = n - len(kept)
    if result["raw_out"]:
        evidence = "COMPLETE_WITH_REDACTED_RAW"
    elif dropped:
        evidence = "INSUFFICIENT_EVIDENCE"
    else:
        evidence = "COMPLETE_NO_LINES_DROPPED"

    out_lines: list[str] = []
    cursor = 0
    for idx in sorted(kept) + [n]:
        if idx > cursor:
            out_lines.append(f"... [{idx - cursor} repetitive/passing lines omitted] ...")
        if idx < n:
            out_lines.append(lines[idx])
        cursor = idx + 1
    footer = f"[context_opt: compressed {n} -> {len(out_lines)} lines ({dropped} omitted)"
    if process_exit_code is not None:
        footer += f"; process_exit_code={process_exit_code}"
    if result["raw_out"]:
        footer += f"; redacted raw log: {result['raw_out']}"
    out_lines.append(footer + "; pass --full for redacted full log]")
    content = "\n".join(out_lines)
    result.update(evidence_status=evidence, content=content, dropped_lines=dropped,
                  compressed_bytes=len(content.encode("utf-8")), compressed_lines=len(out_lines))
    return result


def repo_delta(
    root: Path,
    *,
    ledger_path: Path | None = None,
    excludes: frozenset[str] = DEFAULT_EXCLUDES,
    path_mode: str = _red.DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Compute incremental SHA-256 repository delta excluding vendor/build directories before recursion."""
    pm = _red._validate_path_mode(path_mode)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Repository root is not an existing directory: {root}")
    resolved = root.resolve()
    ledger_file = ledger_path.resolve() if ledger_path else None

    ledger: dict[str, Any] = {}
    if ledger_path and ledger_path.exists():
        if ledger_path.is_dir():
            raise ValueError("Ledger path is a directory.")
        try:
            parsed = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Refusing to overwrite unreadable or non-JSON ledger: {ledger_path}") from exc
        if _led._snapshot_count(parsed) > 0:
            raise ValueError(_led.LEGACY_REMEDIATION)
        ledger = _led._validate_ledger_dict(parsed)

    current: dict[str, dict[str, Any]] = {}
    skipped_dirs: list[str] = []
    walk_errors: list[OSError] = []

    for walk_root, dirnames, filenames in os.walk(resolved, topdown=True, followlinks=False, onerror=walk_errors.append):
        wr = Path(walk_root)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            dp = wr / d
            if d in excludes or _led._is_reparse_or_link(dp):
                skipped_dirs.append(dp.relative_to(resolved).as_posix())
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            fp = wr / fn
            if fp == ledger_file or _led._is_reparse_or_link(fp):
                continue
            rel = fp.relative_to(resolved).as_posix()
            data = fp.read_bytes()
            current[rel] = {"sha256": _led.sha256_bytes(data), "bytes": len(data)}

    if walk_errors:
        raise OSError(f"Incomplete repository scan ({len(walk_errors)} error(s)); ledger left untouched.")

    raw_prev = ledger.get("repo_files") if isinstance(ledger.get("repo_files"), dict) else {}
    if isinstance(ledger.get("repo_root"), str) and ledger["repo_root"] == str(resolved):
        prev = dict(raw_prev)
    else:
        prev = {}
    if ledger_file and ledger_file.is_relative_to(resolved):
        prev.pop(ledger_file.relative_to(resolved).as_posix(), None)

    added = sorted(k for k in current if k not in prev)
    removed = sorted(k for k in prev if k not in current)
    modified = sorted(k for k in current if k in prev and current[k]["sha256"] != prev[k].get("sha256"))
    unchanged = len(current) - len(added) - len(modified)

    out_ledger: dict[str, Any] = {}
    out_ledger["schema_version"] = ledger.get("schema_version", 2)
    if isinstance(ledger.get("files"), dict):
        out_ledger["files"] = ledger["files"]
    out_ledger["repo_root"] = str(resolved)
    out_ledger["repo_files"] = current
    _led._save_json(ledger_path, out_ledger)

    return {
        "status": "REPO_DELTA",
        "root": _red._sanitize_display_path(resolved, path_mode=pm, base_dir=base_dir),
        "total_tracked_files": len(current),
        "skipped_dirs": [_red._sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in sorted(set(skipped_dirs))],
        "added": [_red._sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in added],
        "modified": [_red._sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in modified],
        "removed": [_red._sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in removed],
        "unchanged_count": unchanged,
    }


def _redact_fields(value: Any, *, redaction_mode: str = _red.DEFAULT_REDACTION_MODE) -> Any:
    mode = _red._validate_redaction_mode(redaction_mode)
    if isinstance(value, str):
        return _red._ctx_hook("redact_secrets", _red.redact_secrets)(value, redaction_mode=mode)[0]
    if isinstance(value, list):
        return [_redact_fields(v, redaction_mode=mode) for v in value]
    if isinstance(value, dict):
        return {
            _red._ctx_hook("redact_secrets", _red.redact_secrets)(k, redaction_mode=mode)[0]: "[REDACTED_SECRET]"
            if re.search(r"(?:password|secret|token|api[_-]?key)$", k, re.I)
            else _redact_fields(v, redaction_mode=mode)
            for k, v in value.items()
        }
    return value


def handoff_pack(payload: dict[str, Any], *, out_format: str = "md",
                 redaction_mode: str = _red.DEFAULT_REDACTION_MODE,
                 path_mode: str = _red.DEFAULT_PATH_MODE,
                 base_dir: Path | None = None) -> str:
    """Format a compact, verification-grounded agent handoff packet without conversational filler."""
    mode = _red._validate_redaction_mode(redaction_mode)
    pm = _red._validate_path_mode(path_mode)
    if not isinstance(payload, dict):
        raise ValueError("handoff-pack payload must be a JSON object.")
    raw_artifacts = payload.get("artifacts", [])
    raw_checks = payload.get("checks", [])
    raw_blockers = payload.get("blockers", [])
    if not isinstance(raw_artifacts, list) or not all(isinstance(a, dict) for a in raw_artifacts):
        raise ValueError("handoff-pack 'artifacts' must be a list of objects.")
    if not isinstance(raw_checks, list) or not all(isinstance(c, dict) for c in raw_checks):
        raise ValueError("handoff-pack 'checks' must be a list of objects.")
    if not isinstance(raw_blockers, list):
        raise ValueError("handoff-pack 'blockers' must be a list.")

    payload = _redact_fields(payload, redaction_mode=mode)
    artifacts = [
        {
            "path": _red._sanitize_display_path(str(a.get("path", "")), path_mode=pm, redaction_mode=mode, base_dir=base_dir),
            "sha256": str(a.get("sha256", ""))[:16],
        }
        for a in payload.get("artifacts", [])
    ]
    checks = [
        {
            "cmd": str(c.get("cmd", "")),
            "exit_code": c.get("exit_code"),
            "summary": str(c.get("summary", "")),
        }
        for c in payload.get("checks", [])
    ]
    compact: dict[str, Any] = {
        "task_id": payload.get("task_id", "UNSPECIFIED"),
        "status": payload.get("status", "UNKNOWN"),
        "artifacts": artifacts,
        "checks": checks,
        "blockers": payload.get("blockers", []),
        "next_action": payload.get("next_action", ""),
    }
    if mode == "diagnostic":
        compact["redaction_mode"] = "diagnostic"
    if out_format == "json":
        return json.dumps(compact, ensure_ascii=False, separators=(",", ":"))

    header = f"TASK: {compact['task_id']} | STATUS: {compact['status']}"
    if mode == "diagnostic":
        header += " | redaction_mode=diagnostic"
    lines = [
        header,
        "ARTIFACTS: " + (", ".join(f"{a['path']}#{a['sha256']}" for a in artifacts) or "none"),
        "CHECKS: " + ("; ".join(f"{c['cmd']} [exit={c['exit_code']}: {c['summary']}]" for c in checks) or "none"),
    ]
    if compact["blockers"]:
        lines.append("BLOCKERS: " + "; ".join(str(b) for b in compact["blockers"]))
    if compact["next_action"]:
        lines.append(f"NEXT: {compact['next_action']}")
    rendered = "\n".join(lines)
    return _red._ctx_hook("redact_secrets", _red.redact_secrets)(rendered, redaction_mode=mode)[0] if out_format == "compact" else rendered


SYMBOL_LINES, SYMBOL_BYTES = 50, 2330
LOG_LINES, LOG_BYTES = 50, 2293
READ_LINES = 50
REPO_FILES = 60
CLUTTERED_REPO_FILES, CLUTTER_FILES = 20, 45
TASKS = ("read", "log", "symbols", "repo", "handoff", "research")


def _repo_sizes(root: Path) -> tuple[int, int]:
    """Count filenames only. Stop sampling excluded trees once clutter is established."""
    source = clutter = 0
    for base, dirs, files in os.walk(root):
        source += len(files)
        for name in set(dirs) & DEFAULT_EXCLUDES:
            dirs.remove(name)
            excluded = Path(base) / name
            if clutter < CLUTTER_FILES:
                try:
                    is_link = _led._is_reparse_or_link(excluded)
                except OSError:
                    continue
                if not is_link:
                    for _, _, ignored in os.walk(excluded):
                        clutter += len(ignored)
                        if clutter >= CLUTTER_FILES:
                            break
    return source, clutter


def recommend_mode(file_path=None, *, lines=None, bytes_size=None, task_kind="read",
                   repeat_count=1, needs_verbatim=False, has_ledger=False,
                   is_research_or_math=False, repo_files=None) -> dict[str, Any]:
    """Estimate this turn using sweep samples, including CLI overhead for optimized modes."""
    if task_kind not in TASKS or repeat_count < 1 or any(
        n is not None and n < 0 for n in (lines, bytes_size, repo_files)
    ):
        raise ValueError("Invalid task, size or repeat count")
    clutter = 0
    if file_path is not None:
        path = Path(file_path)
        if task_kind == "repo" and path.is_dir():
            count, clutter = _repo_sizes(path)
            if repo_files is None:
                repo_files = count
        elif bytes_size is None:
            bytes_size = path.stat().st_size
            if lines is None and bytes_size < max(SYMBOL_BYTES, LOG_BYTES):
                lines = len(path.read_bytes().splitlines())

    explicit_bytes = bytes_size is not None
    min_lines, min_bytes = (LOG_LINES, LOG_BYTES) if task_kind == "log" else (SYMBOL_LINES, SYMBOL_BYTES)
    if task_kind == "read":
        min_lines = READ_LINES
    direct = bytes_size if bytes_size is not None else round((lines or 0) * min_bytes / min_lines)
    basis = f"rc3_threshold_sweep.json: {min_lines} lines or {min_bytes} B"
    if task_kind == "repo":
        count = repo_files or 0
        heavy = clutter >= CLUTTER_FILES
        basis = f"rc3_threshold_sweep.json: {REPO_FILES} files or {CLUTTERED_REPO_FILES} + {CLUTTER_FILES} excluded"
        if bytes_size is None:
            direct = max(0, 18 * count - 1) + (1544 - 359 if heavy else 0)

    def result(mode: str, reason: str, estimate: int = direct) -> dict[str, Any]:
        return {"mode": mode, "reason": reason, "threshold_basis": basis,
                "use_context_opt": mode not in ("RAW", "DIRECT"),
                "estimated_direct_bytes": direct, "estimated_mode_bytes": estimate}

    if needs_verbatim or is_research_or_math or task_kind == "research":
        return result("RAW", "Read verbatim. Never compress or truncate formulas or citations.")

    repeated = repeat_count >= 2 and has_ledger
    if task_kind == "repo":
        if count < (CLUTTERED_REPO_FILES if heavy else REPO_FILES):
            return result("DIRECT", "Below repository break-even.")
        if repeated:
            return result("INCREMENTAL", "Compare against the existing repository ledger.", 325)
        if heavy or repeat_count >= 2:
            return result("COMPACT", "Use compact for the initial repo-delta baseline.",
                          667 + 18 * (count - CLUTTERED_REPO_FILES))
        return result("DIRECT", "Single-turn clean repository listing is smaller than creating an unused repo-delta baseline.")

    if (lines or 0) < min_lines and direct < min_bytes:
        return result("DIRECT", "Below the tested break-even size.")
    if task_kind == "read":
        if repeated:
            est = 4096 - 2832
            if explicit_bytes and est >= direct:
                return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
            return result("INCREMENTAL", "Refetch changed blocks using the existing ledger.", est)
        return result("DIRECT", "A first read or a read without a ledger cannot reuse hashes.")
    if task_kind == "log":
        est = 1808
        if explicit_bytes and est >= direct:
            return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
        return result("COMPRESSED", "Keep diagnostics and collapse repeated log lines.", est)
    if task_kind == "handoff":
        basis += " (source proxy for handoff)"
        est = 245 + 260
        if explicit_bytes and est >= direct:
            return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
        return result("COMPACT", "Pack the handoff as Markdown.", est)
    est = 1497
    if explicit_bytes and est >= direct:
        return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
    return result("COMPACT", "Extract an outline or targeted source span.", est)
