#!/usr/bin/env python3
"""Pure-stdlib Windows-safe context and token optimization helper for token-budget-guard V5.

Subcommands:
  read-guard    Hash-based duplicate read detection and bounded source refetch.
  symbols       AST/structural symbol outline and single-symbol line-bounded fetch.
  compress-log  Lossless-recoverable build/test/simulation log summarization.
  repo-delta    Incremental SHA-256 repository delta excluding vendor/build dirs.
  handoff-pack  Deterministic compact agent handoff generator (JSON or Markdown).
  recommend     Choose a mode from RC3 byte break-even measurements.

Strictly read-only on target repository source files. Never mutates git state,
never drops error/warning diagnostics, and redacts secret shapes before writing
optional --raw-out sidecar files.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import ntpath
import os
import posixpath
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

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

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

EXIT_RE = re.compile(
    r"\b(?:(?:exit|return)(?:ed)?[\s_-]*(?:code|status)|(?:exit|return)ed\s+with\b|"
    r"(?:rc|(?:exit|return)(?:ed)?)(?:\s*[:=(]\s*|\s+)[+-]?\d+)", re.I,
)
# Match diagnostic suffixes too (KeyError, RuntimeWarning, CalledProcessError).
WARNING_RE = re.compile(r"warn(?:ings?|ed|s)?\b|\[(?:wrn|warn)\]|^\s*W\s*\(\d+\)\s+\S+:|cảnh\s+báo\b", re.I)
ERROR_RE = re.compile(
    r"(?:errors?|fatal|fail(?:ed|ing|ures?|s)?|exceptions?|panic(?:ked)?|assert(?:ions?|ed)?|"
    r"undefined\s+reference|segmentation\s+fault|segfault)\b|^\s*[.sxFE]*[FE][.sxFE]*\s*$|"
    r"\[(?:err|error|crit|fatal)\]|^\s*E\s*\(\d+\)\s+\S+:|\b(?:lỗi|thất\s+bại)\b", re.I,
)
CRITICAL_SIGNAL_RE = re.compile(
    r"\b(?:traceback|tb_result|summary|total:\s*\d+|\d+\s+(?:passed|skipped)|"
    r"ran\s+\d+\s+tests?|line\s+\d+)\b|:\d+:\d+", re.I,
)
TRACE_START_RE = re.compile(r"Traceback\s*\(most recent call last\)|During handling of the above exception|The above exception", re.I)
TRACE_END_RE = re.compile(r"^(?:[\w.]+\.)?[A-Z]\w*(?::|$)")
BIB_START_RE = re.compile(r"@\w+\s*\{")
TEX_DELIMITER_RE = re.compile(r"\\(?:begin|end)\{[\w*]+\}|(?<!\\)\$\$|\\[\[\]()]")
SCIENTIFIC_KEEP_RE = re.compile(
    r"\\(?:[cdt]?frac|sum|i+nt|oint|prod|sqrt|lim|math\w+)|(?<!\\)\$[^$\n]+\$|"
    r"doi\s*:\s*10\.|doi\.org/10\.|\b10\.\d{4,9}/", re.I,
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

REDACTION_MODES = ("strict", "diagnostic")
DEFAULT_REDACTION_MODE = "strict"
PATH_MODES = ("relative", "basename", "absolute")
DEFAULT_PATH_MODE = "relative"
AMBIGUOUS_REDACTED = "[REDACTED_AMBIGUOUS_CONTENT]"


def _validate_redaction_mode(mode: str) -> str:
    if mode not in REDACTION_MODES:
        raise ValueError(f"Unsupported redaction_mode: {mode!r}; expected one of {REDACTION_MODES}")
    return mode


def _validate_path_mode(mode: str) -> str:
    if mode not in PATH_MODES:
        raise ValueError(f"Unsupported path_mode: {mode!r}; expected one of {PATH_MODES}")
    return mode


def _is_windows_abs_str(raw: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:[\\/]", raw) or raw.startswith("\\\\"))


def _is_posix_abs_str(raw: str) -> bool:
    return raw.startswith("/") and not raw.startswith("//")


def _is_unc_str(raw: str) -> bool:
    return raw.startswith(("\\\\", "//"))


def _is_drive_relative_str(raw: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:(?![\\/])", raw))


def _strip_eol(line: str) -> str:
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith(("\r", "\n")):
        return line[:-1]
    return line


def _split_lines_keepends(text: str) -> list[str]:
    """Split strictly on CRLF/CR/LF so row counts align 1:1 with byte lines (no Unicode splits)."""
    if not text:
        return []
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+", text)


def _format_display_path(
    path: Path | str,
    *,
    path_mode: str = DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> str:
    """Lexically format emitted paths without resolving foreign/UNC targets or leaking usernames."""
    pm = _validate_path_mode(path_mode)
    raw = str(path)
    if not raw:
        return ""
    is_win_style = _is_windows_abs_str(raw) or _is_drive_relative_str(raw) or ("\\" in raw and not _is_posix_abs_str(raw))
    if _is_unc_str(raw):
        norm_unc = ntpath.normpath(raw.replace("/", "\\"))
        parts = [p for p in norm_unc.split("\\") if p]
        name = parts[-1] if parts else raw
        if pm == "absolute":
            return raw
        if pm == "basename":
            return name
        return f"<external>/{name}"

    if _is_drive_relative_str(raw):
        rest = raw[2:].replace("\\", "/")
        name = posixpath.basename(rest) or raw
        if pm == "absolute":
            return raw
        if pm == "basename":
            return name
        return f"<external>/{name}"

    if _is_windows_abs_str(raw):
        norm_w = ntpath.normpath(raw)
        name = ntpath.basename(norm_w) or norm_w
        if pm == "absolute":
            return raw
        if pm == "basename":
            return name
        # Relative comparison strictly on Windows hosts against base_dir without touching network.
        if os.name == "nt":
            root_w = ntpath.normpath(str(base_dir if base_dir is not None else Path.cwd()))
            try:
                if ntpath.commonpath([ntpath.normcase(norm_w), ntpath.normcase(root_w)]) == ntpath.normcase(root_w):
                    rel = ntpath.relpath(norm_w, root_w).replace("\\", "/")
                    return "." if rel == "." else rel
            except ValueError:
                pass
        return f"<external>/{name}"

    if _is_posix_abs_str(raw):
        norm_p = posixpath.normpath(raw)
        name = posixpath.basename(norm_p) or "/"
        if pm == "absolute":
            return raw
        if pm == "basename":
            return name
        if os.name != "nt":
            root_p = posixpath.normpath(str(base_dir if base_dir is not None else Path.cwd()))
            try:
                if posixpath.commonpath([norm_p, root_p]) == root_p:
                    rel = posixpath.relpath(norm_p, root_p)
                    return "." if rel == "." else rel
            except ValueError:
                pass
        return f"<external>/{name}"

    # Relative path string (may contain '..' or backslashes)
    norm_rel = posixpath.normpath(raw.replace("\\", "/"))
    if norm_rel.startswith("/"):
        name = posixpath.basename(norm_rel) or "/"
        if pm == "basename":
            return name
        if pm == "relative":
            return f"<external>/{name}"
        return norm_rel
    if pm == "basename":
        return posixpath.basename(norm_rel) or norm_rel
    if pm == "absolute":
        root = base_dir if base_dir is not None else Path.cwd()
        return os.path.normpath(os.path.join(str(root), raw))
    # relative mode: collapse '..' so parent-traversal paths never leak private parent dirs.
    if norm_rel == ".." or norm_rel.startswith("../"):
        name = posixpath.basename(norm_rel)
        return f"<external>/{name}" if name and name != ".." else "<external>"
    return norm_rel


def _sanitize_display_path(
    path: Path | str,
    *,
    path_mode: str = DEFAULT_PATH_MODE,
    redaction_mode: str = DEFAULT_REDACTION_MODE,
    base_dir: Path | None = None,
) -> str:
    """Apply path privacy mode AND credential redaction to emitted metadata paths."""
    formatted = _format_display_path(path, path_mode=path_mode, base_dir=base_dir)
    meta_mode = redaction_mode if redaction_mode in REDACTION_MODES else DEFAULT_REDACTION_MODE
    return redact_secrets(formatted, redaction_mode=meta_mode)[0]


SAFE_EXIT_TOKEN_RE = re.compile(
    r"\b(?:(?:exit|return)(?:ed)?[\s_-]*(?:code|status)\s*[:=(]?\s*[+-]?\d+|"
    r"(?:exit|return)ed\s+with\s+[+-]?\d+|"
    r"(?:rc|(?:exit|return)(?:ed)?)(?:\s*[:=(]\s*|\s+)[+-]?\d+)\b",
    re.I,
)
SAFE_ESPIDF_PREFIX_RE = re.compile(r"^\s*([EW])\s*\((\d+)\)\s+\S+:")
SAFE_DIAG_CLASS_RE = re.compile(
    r"\b(?:ERROR|FATAL|CRITICAL|WARN(?:ING)?|FAIL(?:ED|URE)?|PANIC|ASSERT(?:ION)?|"
    r"EXCEPTION|SEGFAULT|SEGMENTATION\s+FAULT|UNDEFINED\s+REFERENCE|"
    r"(?:Value|Key|Type|Runtime|Index|Attribute|Import|ModuleNotFound|OSE|IO|FileNotFound|"
    r"Permission|Timeout|Assertion|Syntax|Name|ZeroDivision|Memory|Recursion|User|"
    r"Deprecation|Future)Error|"
    r"(?:Runtime|User|Deprecation|Future|Syntax|Resource|Unicode|Bytes)Warning)\b|"
    r"\[(?:ERR|ERROR|CRIT|FATAL|WRN|WARN)\]|\b(?:Lỗi|Thất\s+bại|Cảnh\s+báo)\b",
    re.I,
)
SAFE_TRACE_BOILERPLATE = frozenset(
    {
        "Traceback (most recent call last):",
        "During handling of the above exception, another exception occurred:",
        "The above exception was the direct cause of the following exception:",
    }
)


def _mask_ambiguous_line(line: str) -> str:
    """In STRICT mode, mask ambiguous continuation content while preserving allowlisted diagnostic markers."""
    stripped = line.strip()
    if not stripped:
        return ""
    if stripped in SAFE_TRACE_BOILERPLATE:
        return stripped
    exits = [m.group(0) for m in SAFE_EXIT_TOKEN_RE.finditer(line)]
    if exits and re.sub(r"[\s:;,.()\-]+", "", SAFE_EXIT_TOKEN_RE.sub("", line)) == "":
        return stripped
    m_idf = SAFE_ESPIDF_PREFIX_RE.match(line)
    if m_idf:
        parts = [f"{m_idf.group(1)} ({m_idf.group(2)}) {AMBIGUOUS_REDACTED}:"]
        parts.extend(exits)
        return " ".join(parts)
    diags: list[str] = []
    seen_diags: set[str] = set()
    for m in SAFE_DIAG_CLASS_RE.finditer(line):
        tok = m.group(0)
        key = tok.lower()
        if key not in seen_diags:
            seen_diags.add(key)
            diags.append(tok)
    if not diags:
        if TRACE_START_RE.search(line):
            diags.append("Traceback")
        elif ERROR_RE.search(line):
            diags.append("ERROR")
        elif WARNING_RE.search(line):
            diags.append("WARNING")
    if diags or exits:
        parts = []
        if diags:
            first = diags[0]
            parts.append(first if first.startswith("[") else f"{first}:")
        parts.extend(exits)
        parts.append(AMBIGUOUS_REDACTED)
        return " ".join(parts)
    return AMBIGUOUS_REDACTED


SECRET_ASSIGNMENT = r"""((?:api[_-]?key|secret|password|token)['"]?[ \t]*[:=](?:[ \t]*(?:\r?\n[ \t]*)*))"""
PEM_SECRET_PATTERN = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S),
    "[REDACTED_PEM_KEY]",
)
SECRET_NON_PEM_PATTERNS = (
    (re.compile(r"\b(?:sk-ant-|sk-proj-|sk-)[A-Za-z0-9_-]{12,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{12,}"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"(?i)(Bearer[ \t]+)(?!\[REDACTED_)[A-Za-z0-9._~+/=-]+"), r"\1[REDACTED_BEARER]"),
)
SECRET_PRE_PATTERNS = (PEM_SECRET_PATTERN, *SECRET_NON_PEM_PATTERNS)
# Allow optional Python string prefixes (r/b/u/f/rf/rb/...) and never trust literal '[REDACTED_' prefixes.
QUOTED_SECRET_START_RE = re.compile(SECRET_ASSIGNMENT + r"""((?:[rRbBuUfF]{1,2})?)('''|"{3}|['"])""", re.I)
SECRET_POST_PATTERNS = (
    # Redact unquoted values unless exact standalone '[REDACTED_...]' marker with no trailing suffix.
    (re.compile(SECRET_ASSIGNMENT + r"""(?:\[REDACTED_[A-Z_]+\][^\s)\],}]+|(?!\[REDACTED_[A-Z_]+\](?:[\s)\],}]|$))[^'"\s)\],}]+)""", re.I), r"\1[REDACTED_SECRET]"),
)
SECRET_REDACT_PATTERNS = (*SECRET_PRE_PATTERNS, *SECRET_POST_PATTERNS)

STRUCTURAL_PATTERNS = (
    ("function", re.compile(r"^\s*(?:static\s+|inline\s+|extern\s+|export\s+(?:default\s+)?)?(?:async\s+)?(?:function|fn|func|sub)\s+([A-Za-z_$][A-Za-z0-9_$]*)")),
    ("class_or_struct", re.compile(r"^\s*(?:export\s+)?(?:class|struct|interface|enum|module|entity)\s+([A-Za-z_][A-Za-z0-9_]*)")),
    ("c_function", re.compile(r"^\s*(?:[A-Za-z_][A-Za-z0-9_*<>\s]*?\s+)([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{?\s*$")),
    ("ps_function", re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_-]*)", re.I)),
    ("heading", re.compile(r"^(#{1,3}\s+.+)$")),
)


def _is_diagnostic_or_scientific_line(line: str) -> bool:
    return bool(
        EXIT_RE.search(line)
        or ERROR_RE.search(line)
        or WARNING_RE.search(line)
        or TRACE_START_RE.search(line)
        or BIB_START_RE.search(line)
        or TEX_DELIMITER_RE.search(line)
        or SCIENTIFIC_KEEP_RE.search(line)
    )


def _unescaped_quote_positions(line: str, quote: str) -> list[int]:
    positions: list[int] = []
    qlen = len(quote)
    n = len(line)
    i = 0
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if line[i:i + qlen] == quote:
            if qlen == 1 and quote == "'" and 0 < i < n - 1:
                prev_ch, next_ch = line[i - 1], line[i + 1]
                if (prev_ch.isalnum() or prev_ch == "_") and (next_ch.isalnum() or next_ch == "_"):
                    i += 1
                    continue
            positions.append(i)
            i += qlen
            continue
        i += 1
    return positions


def _line_end_and_next(text: str, pos: int) -> tuple[int, int]:
    n = len(text)
    i = pos
    while i < n and text[i] not in ("\r", "\n"):
        i += 1
    nxt = i
    if nxt < n and text[nxt] == "\r":
        nxt += 1
        if nxt < n and text[nxt] == "\n":
            nxt += 1
    elif nxt < n and text[nxt] == "\n":
        nxt += 1
    return i, nxt


NEW_ASSIGNMENT_LINE_RE = re.compile(r"^[ \t]*[A-Za-z_][A-Za-z0-9_.-]{0,63}[ \t]*=[ \t]*[^=\s]")


def _has_trailing_unescaped_backslash(line: str) -> bool:
    bs = 0
    i = len(line) - 1
    while i >= 0 and line[i] == "\\":
        bs += 1
        i -= 1
    return (bs % 2) == 1


def _redact_quoted_assignments(text: str, *, redaction_mode: str = DEFAULT_REDACTION_MODE) -> tuple[str, int]:
    """Redact single-line, unbounded multiline, and unclosed quoted secret assignments.

    STRICT (default): unclosed continuation lines are masked with [REDACTED_AMBIGUOUS_CONTENT]
    while preserving allowlisted diagnostic classes, exit codes, and traceback boilerplate.
    DIAGNOSTIC (opt-in): unclosed continuation scanning stops before diagnostic/scientific lines
    and top-level key=value assignments so verbatim error details remain readable.
    """
    mode = _validate_redaction_mode(redaction_mode)
    out: list[str] = []
    cursor = 0
    count = 0
    n = len(text)
    while cursor < n:
        m = QUOTED_SECRET_START_RE.search(text, cursor)
        if not m:
            out.append(text[cursor:])
            break
        prefix = m.group(1) + m.group(2)
        quote = m.group(3)
        qlen = len(quote)
        out.append(text[cursor:m.start()])
        eol, next_pos = _line_end_and_next(text, m.end())
        same_line_tail = text[m.end():eol]
        same_positions = _unescaped_quote_positions(same_line_tail, quote)
        if same_positions:
            # Handle Python 3.12 nested quotes inside f-strings and adjacent literal concatenation.
            str_prefix = m.group(2).lower()
            if "f" in str_prefix and "{" in same_line_tail and len(same_positions) >= 2:
                close_rel = same_positions[-1]
            else:
                close_rel = same_positions[0]
            close_idx = m.end() + close_rel + qlen
            # Consume immediately adjacent quoted literals (e.g. r"prefix" "PRIVATE")
            adj_re = re.compile(r"""[ \t]*((?:[rRbBuUfF]{1,2})?)('''|"{3}|['"])""")
            while close_idx < eol:
                m_adj = adj_re.match(text, close_idx)
                if not m_adj:
                    break
                adj_q = m_adj.group(2)
                adj_tail = text[m_adj.end():eol]
                adj_pos = _unescaped_quote_positions(adj_tail, adj_q)
                if not adj_pos:
                    break
                close_idx = m_adj.end() + adj_pos[0] + len(adj_q)
            out.append(f"{prefix}{quote}[REDACTED_SECRET]{quote}")
            cursor = close_idx
            count += 1
            continue

        # No closing quote on the opening line: scan subsequent lines without a 4,096-char cap.
        accepted_end: int | None = None
        unclosed_end = eol
        hit_assign_boundary = False
        prev_had_trailing_bs = _has_trailing_unescaped_backslash(same_line_tail)
        scan_pos = next_pos
        while scan_pos < n:
            line_eol, line_next = _line_end_and_next(text, scan_pos)
            line_txt = text[scan_pos:line_eol]
            if _is_diagnostic_or_scientific_line(line_txt):
                break
            q_positions = _unescaped_quote_positions(line_txt, quote)
            if q_positions:
                if len(q_positions) % 2 == 1:
                    c = q_positions[0]
                    if qlen == 3:
                        accepted_end = scan_pos + c + qlen
                    else:
                        end_ok = (c + 1 == len(line_txt)) or not (line_txt[c + 1].isalnum() or line_txt[c + 1] == "_")
                        not_new_assign = not (re.search(r"[:=][ \t]*$", line_txt[:c]) and c + 1 < len(line_txt))
                        if end_ok and not_new_assign:
                            accepted_end = scan_pos + c + qlen
                    break
                if re.search(r"[:=][ \t]*$", line_txt[:q_positions[0]]):
                    break
            if not hit_assign_boundary:
                if NEW_ASSIGNMENT_LINE_RE.match(line_txt) and not prev_had_trailing_bs:
                    hit_assign_boundary = True
                else:
                    unclosed_end = line_eol
            prev_had_trailing_bs = _has_trailing_unescaped_backslash(line_txt)
            scan_pos = line_next

        if accepted_end is not None:
            # Count newlines strictly after the opening quote so newlines inside prefix are not duplicated.
            span = text[m.end():accepted_end]
            nl_keep = "".join(re.findall(r"\r\n|\r|\n", span))
            out.append(f"{prefix}{quote}[REDACTED_SECRET]{quote}{nl_keep}")
            cursor = accepted_end
        elif mode == "strict":
            out.append(f"{prefix}{quote}[REDACTED_SECRET]{text[eol:next_pos]}")
            pos = next_pos
            while pos < n:
                line_eol, line_next = _line_end_and_next(text, pos)
                out.append(_mask_ambiguous_line(text[pos:line_eol]) + text[line_eol:line_next])
                pos = line_next
            cursor = n
        else:
            span = text[m.start():unclosed_end]
            nl_keep = "".join(re.findall(r"\r\n|\r|\n", span))
            out.append(f"{prefix}{quote}[REDACTED_SECRET]{nl_keep}")
            cursor = unclosed_end
        count += 1
    return "".join(out), count


def _mask_credentials(text: str, *, redaction_mode: str = DEFAULT_REDACTION_MODE) -> tuple[str, int]:
    mode = _validate_redaction_mode(redaction_mode)
    redacted = text
    count = 0
    # 1. Mask PEM blocks first while keeping exact newline counts.
    pem_pat, pem_repl = PEM_SECRET_PATTERN
    redacted, n_pem = pem_pat.subn(lambda m: pem_repl + "".join(re.findall(r"\r\n|\r|\n", m[0])), redacted)
    count += n_pem
    # 2. Scan quoted assignments BEFORE token substitutions so prefixes like ghp_ or literal
    #    '[REDACTED_SECRET]' cannot suppress multiline / unclosed continuation masking.
    redacted, n_quoted = _redact_quoted_assignments(redacted, redaction_mode=mode)
    count += n_quoted
    # 3. Mask remaining standalone credential token shapes.
    for pat, repl in SECRET_NON_PEM_PATTERNS:
        redacted, n = pat.subn(repl, redacted)
        count += n
    # 4. Mask unquoted secret assignments.
    for pat, repl in SECRET_POST_PATTERNS:
        redacted, n = pat.subn(repl, redacted)
        count += n
    return redacted, count


def redact_secrets(text: str, *, redaction_mode: str = DEFAULT_REDACTION_MODE) -> tuple[str, int]:
    """Mask even credentials split by ANSI escapes, preserving unaffected lines."""
    mode = _validate_redaction_mode(redaction_mode)
    if not ANSI_RE.search(text):
        return _mask_credentials(text, redaction_mode=mode)
    plain = ANSI_RE.sub("", text)
    masked, count = _mask_credentials(plain, redaction_mode=mode)
    if not count:
        return text, 0
    original = _split_lines_keepends(text)
    clean = _split_lines_keepends(plain)
    safe = _split_lines_keepends(masked)
    if len(original) == len(clean) == len(safe):
        masked = "".join(src if before == after else after for src, before, after in zip(original, clean, safe))
    return masked, count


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


ALLOWED_LEDGER_KEYS = frozenset({"schema_version", "files", "repo_root", "repo_files"})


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
    if _is_windows_abs_str(rel) or _is_posix_abs_str(rel) or _is_unc_str(rel) or _is_drive_relative_str(rel):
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


BLOCK_SIZE = 16
LEGACY_REMEDIATION = (
    "Legacy ledger contains plaintext snapshot_lines and was left untouched. "
    "Inspect/remove manually or pass a new --ledger path."
)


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
    effective_mode = _validate_redaction_mode(redaction_mode if redaction_mode is not None else DEFAULT_REDACTION_MODE)
    return redact, effective_mode, (effective_mode if redact else "raw_source")


def read_guard(
    file_path: Path,
    *,
    start: int | None = None,
    end: int | None = None,
    ledger_path: Path | None = None,
    raw: bool = False,
    max_lines: int = 120,
    redact: bool = True,
    redaction_mode: str | None = None,
    path_mode: str = DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Keep only hashes on disk. Redacts secrets consistently in JSON and compact unless redact=False."""
    do_redact, mode, effective_policy = _resolve_redaction_policy(redact, redaction_mode)
    pm = _validate_path_mode(path_mode)
    resolved = file_path.resolve()
    norm = normalize_path(resolved)
    display_file = _sanitize_display_path(resolved, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
    ledger = {}
    if ledger_path and ledger_path.exists():
        if ledger_path.is_dir():
            raise ValueError("Ledger path is a directory.")
        if resolved.samefile(ledger_path):
            raise ValueError("Choose a ledger path distinct from the source.")
        # Fail closed on unreadable JSON rather than overwriting a possible legacy ledger.
        ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
    legacy = _snapshot_count(ledger)
    if not legacy:
        _validate_ledger_dict(ledger)
    files = ledger.get("files") if isinstance(ledger, dict) and not legacy else None
    if not isinstance(files, dict):
        files = {}
    prev = files.get(norm)
    if not isinstance(prev, dict):
        prev = None

    data = resolved.read_bytes()
    digest = sha256_bytes(data)
    rows = data.splitlines(keepends=True)
    total = len(rows)
    result: dict[str, Any] = {
        "file": display_file,
        "sha256": digest,
        "total_lines": total,
        "redaction_mode": effective_policy,
    }
    if legacy:
        display_ledger = _sanitize_display_path(ledger_path, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
        result.update(legacy_snapshot_detected=True, legacy_ledger_path=display_ledger,
                      legacy_snapshot_entries=legacy, legacy_remediation=LEGACY_REMEDIATION)
        # Always redact legacy warning metadata even when --raw-source is enabled for file content.
        warning = redact_secrets(f"Warning: {display_ledger}: {LEGACY_REMEDIATION}", redaction_mode=mode)[0]
        print(warning, file=sys.stderr)

    if prev and prev.get("sha256") == digest and not raw and start is None and end is None:
        safe_stub_name = redact_secrets(resolved.name, redaction_mode=mode)[0]
        stub = f"[UNCHANGED sha256={digest[:12]} lines={total} file={safe_stub_name}] (pass --raw or --start/--end to inspect)"
        return dict(result, status="UNCHANGED_STUB",
                    saved_chars_est=max(0, len(data.decode("utf-8", errors="replace")) - len(stub)), content=stub)

    # Mask before slicing so even a range inside a multiline PEM is safe.
    # Keep 1:1 row alignment with raw byte lines across CRLF/CR/LF and EOF without trailing newline.
    display_rows = None
    if do_redact:
        raw_text_lines = [_strip_eol(r.decode("utf-8", errors="replace")) for r in rows]
        masked_text, _ = redact_secrets("\n".join(raw_text_lines), redaction_mode=mode)
        masked_lines = [_strip_eol(ln) for ln in _split_lines_keepends(masked_text)]
        if len(masked_lines) < total:
            masked_lines.extend([AMBIGUOUS_REDACTED] * (total - len(masked_lines)))
        elif len(masked_lines) > total:
            masked_lines = masked_lines[:total]
        display_rows = [ln.encode("utf-8") for ln in masked_lines]
    blocks = [
        {"start": i + 1, "end": min(total, i + BLOCK_SIZE),
         "sha256": sha256_bytes(b"".join(rows[i:i + BLOCK_SIZE]))}
        for i in range(0, total, BLOCK_SIZE)
    ]
    lo = min(total + 1, max(1, start or 1))
    limit = max(1, max_lines)
    hi = min(total, end if end is not None else (total if raw else lo + limit - 1))
    ranges = [[lo, hi]]
    if not raw and prev and prev.get("sha256") != digest:
        delta, reliable = _delta_ranges(prev, blocks, total)
        # Explicit bounds always take precedence over automatic changed spans.
        if start is not None or end is not None:
            delta = []
        if delta and reliable and sum(b - a + 1 for a, b in delta) <= limit:
            ranges = delta
            diff_mode = "block_hash_refetch"
        else:
            if delta:
                lo = delta[0][0]
            ranges = [[lo, min(total, lo + limit - 1, end if end is not None else total)]]
            diff_mode = "fallback_bounded_reread"
        content = _refetch(resolved, rows, ranges, display_rows)
        result.update(status="DELTA_CHANGED", diff_mode=diff_mode, refetched_from_source=True,
                      previous_total_lines=prev.get("total_lines") if type(prev.get("total_lines")) is int else None)
    else:
        selected = (display_rows if display_rows is not None else rows)[lo - 1:max(0, hi)]
        if display_rows is None:
            selected = [row.rstrip(b"\r\n") for row in selected]
        content = _number_rows(selected, lo)
        if not raw and total > hi and end is None:
            content += f"\n... [{total - hi} more lines; use --start {hi + 1} --end {min(total, hi + limit)} or symbols]"
        result["status"] = "RAW_BYPASS" if raw else "FIRST_READ"

    if ledger_path and not legacy:
        # Preserve valid v2 entries and valid minimal v1 entries rather than discarding state.
        safe_files = {
            k: v for k, v in files.items()
            if Path(k).is_absolute() and (_valid_entry(v) or _valid_minimal_v1_file_entry(v))
        }
        safe_files[norm] = {"sha256": digest, "total_lines": total, "bytes": len(data),
                            "block_size": BLOCK_SIZE, "block_hashes": blocks}
        out_ledger: dict[str, Any] = {
            "schema_version": 2 if all(_valid_entry(v) for v in safe_files.values()) else 1,
            "files": safe_files,
        }
        if isinstance(ledger.get("repo_root"), str) and isinstance(ledger.get("repo_files"), dict):
            out_ledger["repo_root"] = ledger["repo_root"]
            out_ledger["repo_files"] = ledger["repo_files"]
        _save_json(ledger_path, out_ledger)
    result.update(returned_range=[ranges[0][0], ranges[-1][1]], returned_ranges=ranges,
                  saved_chars_est=0 if raw else max(0, len(data.decode("utf-8", errors="replace")) - len(content)),
                  content=content)
    return result


def _extract_python_symbols(text: str, *, include_decorators: bool = False) -> list[dict[str, Any]]:
    def start(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> int:
        if include_decorators and node.decorator_list:
            return min(node.lineno, node.decorator_list[0].lineno)
        return node.lineno

    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    items: list[dict[str, Any]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append({"name": node.name, "kind": "function", "start_line": start(node), "end_line": end_ln})
        elif isinstance(node, ast.ClassDef):
            end_ln = getattr(node, "end_lineno", node.lineno)
            items.append({"name": node.name, "kind": "class", "start_line": start(node), "end_line": end_ln})
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cend = getattr(child, "end_lineno", child.lineno)
                    items.append(
                        {
                            "name": f"{node.name}.{child.name}",
                            "kind": "method",
                            "start_line": start(child),
                            "end_line": cend,
                        }
                    )
    return items


def _extract_structural_symbols(text: str) -> list[dict[str, Any]]:
    lines = text.splitlines()
    raw_hits: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, 1):
        if len(line) > 260:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "/*", "*", "#include", "#define")):
            continue
        for kind, pat in STRUCTURAL_PATTERNS:
            m = pat.match(line)
            if m:
                name = m.group(1).strip()
                if kind == "c_function" and name in {"if", "for", "while", "switch", "return", "else"}:
                    continue
                raw_hits.append({"name": name, "kind": kind, "start_line": idx, "end_line": idx})
                break
    for i, sym in enumerate(raw_hits):
        next_start = raw_hits[i + 1]["start_line"] - 1 if i + 1 < len(raw_hits) else len(lines)
        sym["end_line"] = max(sym["start_line"], min(next_start, sym["start_line"] + 150))
    return raw_hits


def inspect_symbols(file_path: Path, *, symbol_name: str | None = None, max_lines: int = 120,
                    compact: bool = False, redact: bool = True,
                    redaction_mode: str | None = None,
                    path_mode: str = DEFAULT_PATH_MODE,
                    base_dir: Path | None = None) -> dict[str, Any]:
    """Extract compact symbol index or exact source span for a single symbol."""
    do_redact, mode, effective_policy = _resolve_redaction_policy(redact, redaction_mode)
    pm = _validate_path_mode(path_mode)
    resolved = file_path.resolve()
    display_file = _sanitize_display_path(resolved, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
    text = resolved.read_text(encoding="utf-8", errors="replace")
    orig_lines = [_strip_eol(ln) for ln in _split_lines_keepends(text)]
    if do_redact:
        masked_text = redact_secrets(text, redaction_mode=mode)[0]
        lines = [_strip_eol(ln) for ln in _split_lines_keepends(masked_text)]
        if len(lines) < len(orig_lines):
            lines.extend([AMBIGUOUS_REDACTED] * (len(orig_lines) - len(lines)))
    else:
        masked_text = text
        lines = orig_lines
    syms = []
    if resolved.suffix.lower() in {".py", ".pyw"}:
        syms = _extract_python_symbols(text, include_decorators=compact)
        if do_redact and syms:
            filtered: list[dict[str, Any]] = []
            for s in syms:
                ln_idx = s["start_line"] - 1
                orig_ln = orig_lines[ln_idx] if 0 <= ln_idx < len(orig_lines) else ""
                mask_ln = lines[ln_idx] if 0 <= ln_idx < len(lines) else ""
                leaf = s["name"].rsplit(".", 1)[-1]
                # Suppress AST symbol names coming from lines masked by the strict scanner.
                if orig_ln != mask_ln and leaf not in mask_ln:
                    continue
                filtered.append(s)
            syms = filtered
    if not syms:
        # Discover structural symbols (including headings) from redacted text so multiline secrets cannot leak.
        syms = _extract_structural_symbols(masked_text if do_redact else text)

    if symbol_name:
        matches = [s for s in syms if s["name"] == symbol_name or s["name"].endswith(f".{symbol_name}")]
        if not matches:
            avail = [redact_secrets(s["name"], redaction_mode=mode)[0] if do_redact else s["name"] for s in syms[:30]]
            return {
                "status": "SYMBOL_NOT_FOUND",
                "file": display_file,
                "redaction_mode": effective_policy,
                "total_lines": len(lines),
                "available_symbols": avail,
                "content": "",
            }
        target = dict(matches[0])
        lo = target["start_line"]
        hi = min(target["end_line"], lo + max_lines - 1)
        if do_redact:
            target["name"] = redact_secrets(target["name"], redaction_mode=mode)[0]
        snippet = _format_slice(lines, lo, hi)
        return {
            "status": "SYMBOL_EXTRACTED",
            "file": display_file,
            "redaction_mode": effective_policy,
            "symbol": target,
            "total_lines": len(lines),
            "saved_chars_est": max(0, len(text) - len(snippet)),
            "content": snippet,
        }

    out_syms = [
        dict(s, name=redact_secrets(s["name"], redaction_mode=mode)[0]) if do_redact else dict(s)
        for s in syms
    ]
    outline_lines = [f"{s['kind']} {s['name']} [L{s['start_line']}-L{s['end_line']}]" for s in out_syms]
    outline_txt = "\n".join(outline_lines)
    if do_redact:
        outline_txt = redact_secrets(outline_txt, redaction_mode=mode)[0]
    return {
        "status": "OUTLINE",
        "file": display_file,
        "redaction_mode": effective_policy,
        "total_lines": len(lines),
        "symbol_count": len(out_syms),
        "symbols": out_syms,
        "saved_chars_est": max(0, len(text) - len(outline_txt)),
        "content": outline_txt,
    }


def _protected_lines(lines: list[str]) -> tuple[set[int], dict[str, Any]]:
    """Classify the entire input, including head and tail, before any deduplication."""
    protected: set[int] = set()
    exits: list[int] = []
    errors = warnings = bib_depth = 0
    in_trace = False
    tex_stack: list[str] = []
    for idx, line in enumerate(lines):
        is_exit = bool(EXIT_RE.search(line))
        is_error = bool(ERROR_RE.search(line))
        is_warning = bool(WARNING_RE.search(line))
        if is_exit:
            exits.append(idx + 1)
        errors += is_error
        warnings += is_warning

        if TRACE_START_RE.search(line):
            in_trace = True
        if in_trace:
            protected.add(idx)
            if TRACE_END_RE.match(line) and not TRACE_START_RE.search(line):
                in_trace = False

        bib = BIB_START_RE.search(line)
        if bib_depth or bib:
            protected.add(idx)
            fragment = line if bib_depth else line[bib.start():]
            for brace in re.finditer(r"(?<!\\)[{}]", fragment):
                bib_depth += 1 if brace[0] == "{" else -1
                if bib_depth == 0:
                    break

        if tex_stack:
            protected.add(idx)
        for match in TEX_DELIMITER_RE.finditer(line):
            protected.add(idx)
            token = match[0]
            if tex_stack and token == tex_stack[-1]:
                tex_stack.pop()
            elif token.startswith(r"\begin"):
                tex_stack.append(token.replace(r"\begin", r"\end", 1))
            elif token in ("$$", r"\[", r"\("):
                tex_stack.append({"$$": "$$", r"\[": r"\]", r"\(": r"\)"}[token])

        if is_exit or is_error or is_warning or CRITICAL_SIGNAL_RE.search(line) or SCIENTIFIC_KEEP_RE.search(line):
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
    redaction_mode: str = DEFAULT_REDACTION_MODE,
    path_mode: str = DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Keep diagnostics and scientific blocks intact, collapsing ordinary repetition."""
    mode = _validate_redaction_mode(redaction_mode)
    pm = _validate_path_mode(path_mode)
    redacted_raw, redaction_count = redact_secrets(text, redaction_mode=mode)
    lines = ANSI_RE.sub("", redacted_raw).splitlines()
    n = len(lines)
    protected, summary = _protected_lines(lines)
    kept = protected.copy()
    seen_templates: dict[str, int] = {}
    for idx, line in enumerate(lines):
        if idx < head_lines or idx >= n - tail_lines:
            kept.add(idx)
        if idx in protected:
            if ERROR_RE.search(line) or TRACE_START_RE.search(line):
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
            if raw_out.exists() and _is_reparse_or_link(raw_out):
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
            display_raw_out = _sanitize_display_path(raw_out, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
            result.update(raw_out=display_raw_out, raw_out_sha256=sha256_bytes(payload))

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
    path_mode: str = DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Compute incremental SHA-256 repository delta excluding vendor/build directories before recursion."""
    pm = _validate_path_mode(path_mode)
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
        if _snapshot_count(parsed) > 0:
            raise ValueError(LEGACY_REMEDIATION)
        ledger = _validate_ledger_dict(parsed)

    current: dict[str, dict[str, Any]] = {}
    skipped_dirs: list[str] = []
    walk_errors: list[OSError] = []

    for walk_root, dirnames, filenames in os.walk(resolved, topdown=True, followlinks=False, onerror=walk_errors.append):
        wr = Path(walk_root)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            dp = wr / d
            if d in excludes or _is_reparse_or_link(dp):
                skipped_dirs.append(dp.relative_to(resolved).as_posix())
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            fp = wr / fn
            if fp == ledger_file or _is_reparse_or_link(fp):
                continue
            rel = fp.relative_to(resolved).as_posix()
            data = fp.read_bytes()
            current[rel] = {"sha256": sha256_bytes(data), "bytes": len(data)}

    if walk_errors:
        raise OSError(f"Incomplete repository scan ({len(walk_errors)} error(s)); ledger left untouched.")

    raw_prev = ledger.get("repo_files") if isinstance(ledger.get("repo_files"), dict) else {}
    if isinstance(ledger.get("repo_root"), str) and ledger["repo_root"] == str(resolved):
        prev = dict(raw_prev)
    else:
        prev = {}
    if ledger_file and ledger_file.is_relative_to(resolved):
        # Older versions could have tracked their own ledger.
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
    _save_json(ledger_path, out_ledger)

    return {
        "status": "REPO_DELTA",
        "root": _sanitize_display_path(resolved, path_mode=pm, base_dir=base_dir),
        "total_tracked_files": len(current),
        "skipped_dirs": [_sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in sorted(set(skipped_dirs))],
        "added": [_sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in added],
        "modified": [_sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in modified],
        "removed": [_sanitize_display_path(p, path_mode=pm, base_dir=base_dir) for p in removed],
        "unchanged_count": unchanged,
    }


def _redact_fields(value: Any, *, redaction_mode: str = DEFAULT_REDACTION_MODE) -> Any:
    mode = _validate_redaction_mode(redaction_mode)
    if isinstance(value, str):
        return redact_secrets(value, redaction_mode=mode)[0]
    if isinstance(value, list):
        return [_redact_fields(v, redaction_mode=mode) for v in value]
    if isinstance(value, dict):
        return {
            redact_secrets(k, redaction_mode=mode)[0]: "[REDACTED_SECRET]" if re.search(r"(?:password|secret|token|api[_-]?key)$", k, re.I)
            else _redact_fields(v, redaction_mode=mode)
            for k, v in value.items()
        }
    return value


def handoff_pack(payload: dict[str, Any], *, out_format: str = "md",
                 redaction_mode: str = DEFAULT_REDACTION_MODE,
                 path_mode: str = DEFAULT_PATH_MODE,
                 base_dir: Path | None = None) -> str:
    """Format a compact, verification-grounded agent handoff packet without conversational filler."""
    mode = _validate_redaction_mode(redaction_mode)
    pm = _validate_path_mode(path_mode)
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
            "path": _sanitize_display_path(str(a.get("path", "")), path_mode=pm, redaction_mode=mode, base_dir=base_dir),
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
    return redact_secrets(rendered, redaction_mode=mode)[0] if out_format == "compact" else rendered


# reports/rc3/rc3_threshold_sweep.json, recommended_thresholds: first tested
# sizes saving >=10% with all critical signals retained and 260 B CLI overhead.
# reports/rc3/rc3_live_spike_trace.json (LT-01/02/03/07) also shows extra
# tool output on single turns. These are byte proxies, not billed token counts.
SYMBOL_LINES, SYMBOL_BYTES = 50, 2330
LOG_LINES, LOG_BYTES = 50, 2293
READ_LINES = 50  # both unchanged and one-line edits, two turns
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
                    is_link = _is_reparse_or_link(excluded)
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
    """Estimate this turn using sweep samples, including CLI overhead for optimized modes.

    The 50-line samples cost 1497 B for symbols and 1808 B for a noisy log.
    The estimates are illustrative, since actual span length and noise vary.
    """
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
        # Turn 2: 325 B vs 359 B clean (9.47%) or 1544 B naive at 20+45.
        # 60 clean files: 325 B vs 1079 B (69.88%). Never infer clutter from size alone.
        count = repo_files or 0
        heavy = clutter >= CLUTTER_FILES
        basis = f"rc3_threshold_sweep.json: {REPO_FILES} files or {CLUTTERED_REPO_FILES} + {CLUTTER_FILES} excluded"
        if bytes_size is None:
            # Clean listing grows by 18 B/file (359 at 20, 1079 at 60).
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
            # Seed baseline when clutter is heavy or multi-turn usage is indicated.
            return result("COMPACT", "Use compact for the initial repo-delta baseline.",
                          667 + 18 * (count - CLUTTERED_REPO_FILES))
        return result("DIRECT", "Single-turn clean repository listing is smaller than creating an unused repo-delta baseline.")

    if (lines or 0) < min_lines and direct < min_bytes:
        return result("DIRECT", "Below the tested break-even size.")
    if task_kind == "read":
        # Turn 1 loses 11.19-21.55%. Turn 2 with one edit: 4096 - 2832 B at 50 lines.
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
        # Source threshold as proxy. rc3_offline_rca_metrics.json: handoff_md 245 B.
        basis += " (source proxy for handoff)"
        est = 245 + 260
        if explicit_bytes and est >= direct:
            return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
        return result("COMPACT", "Pack the handoff as Markdown.", est)
    est = 1497
    if explicit_bytes and est >= direct:
        return result("DIRECT", "Known input byte size is smaller than or equal to the optimized mode overhead.")
    return result("COMPACT", "Extract an outline or targeted source span.", est)


def _symbol_line(symbol: dict[str, Any]) -> str:
    return f"{symbol['kind']} {symbol['name']} L{symbol['start_line']}-{symbol['end_line']}"


def _compact(cmd: str, res: dict[str, Any], profile: str = "auto") -> str:
    """Render without JSON wrappers. Redact the entire result at the output boundary."""
    if cmd == "read-guard":
        status = res["status"]
        if status == "DELTA_CHANGED":
            status = "BLOCK_DELTA" if res["diff_mode"] == "block_hash_refetch" else "BOUNDED_REREAD"
        elif status == "FIRST_READ":
            status = "SOURCE_RANGE"
        elif status == "RAW_BYPASS":
            status = "RAW"
        spans = ",".join(f"{lo}-{hi}" for lo, hi in res.get("returned_ranges", []))
        header = f"{status} {res['file']} sha256={res['sha256'][:12]} range={spans or '-'}/{res['total_lines']}"
        if res.get("redaction_mode") == "raw_source":
            header += " raw_source=unredacted"
        elif res.get("redaction_mode") == "diagnostic":
            header += " redaction_mode=diagnostic"
        if res.get("legacy_snapshot_entries"):
            header += f" WARNING legacy_snapshot_entries={res['legacy_snapshot_entries']}"
        return header if status == "UNCHANGED_STUB" else header + "\n" + res["content"]

    if cmd == "symbols":
        suffix = ""
        if res.get("redaction_mode") == "raw_source":
            suffix = " raw_source=unredacted"
        elif res.get("redaction_mode") == "diagnostic":
            suffix = " redaction_mode=diagnostic"
        if res["status"] == "OUTLINE":
            body = "\n".join(map(_symbol_line, res["symbols"]))
            return (f"OUTLINE{suffix}\n{body}" if suffix and body else f"OUTLINE{suffix}" if suffix else body)
        if res["status"] == "SYMBOL_NOT_FOUND":
            return f"SYMBOL_NOT_FOUND{suffix} " + " ".join(res["available_symbols"])
        return _symbol_line(res["symbol"]) + suffix + "\n" + res["content"]

    if cmd == "compress-log":
        summary = res["diagnostics_summary"]
        evidence = res["evidence_status"]
        header = f"profile={profile} evidence_status={evidence}"
        if res.get("redaction_mode") == "diagnostic":
            header += " redaction_mode=diagnostic"
        if res["process_exit_code"] is not None:
            header += f" process_exit_code={res['process_exit_code']}"
        content = res["content"]
        if res["status"] == "COMPRESSED":
            # The JSON footer repeats the evidence already carried by this header.
            content = content.rpartition("\n[context_opt: compressed ")[0]
        header += (f" lines={res['raw_lines']}->{res['compressed_lines']}"
                   f" exit_code_lines={len(summary['exit_code_lines'])}"
                   f" critical={len(summary['critical_line_numbers'])} warning={summary['warning_count']}")
        if res["raw_out"]:
            header += f" raw_out={res['raw_out']}"
        if res.get("raw_out_error"):
            header += " " + res["raw_out_error"]
        if evidence == "INSUFFICIENT_EVIDENCE":
            header += " WARNING: use --full or --raw-out"
        return header + "\n" + content

    if cmd == "repo-delta":
        header = (f"REPO_DELTA tracked={res['total_tracked_files']} added={len(res['added'])}"
                  f" mod={len(res['modified'])} rem={len(res['removed'])} unch={res['unchanged_count']}"
                  f" skipped={len(res['skipped_dirs'])}")
        changes = [f"{mark} {path}" for mark, key in (("+", "added"), ("M", "modified"), ("-", "removed"))
                   for path in res[key]]
        return "\n".join([header, *changes])

    return (f"{res['mode']} use_context_opt={str(res['use_context_opt']).lower()} "
            f"bytes={res['estimated_direct_bytes']}->{res['estimated_mode_bytes']} "
            f"{res['reason']} ({res['threshold_basis']})")


def main(argv: list[str] | None = None) -> int:
    # Disable option abbreviation so e.g. 'symbols --raw' cannot silently enable --raw-source.
    parser = argparse.ArgumentParser(description="token-budget-guard V5 helper (pure stdlib)", allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rg = sub.add_parser("read-guard", allow_abbrev=False)
    p_rg.add_argument("--file", required=True, type=Path)
    p_rg.add_argument("--start", type=int, default=None)
    p_rg.add_argument("--end", type=int, default=None)
    p_rg.add_argument("--ledger", type=Path, default=None)
    p_rg.add_argument("--raw", action="store_true")
    p_rg.add_argument("--max-lines", type=int, default=120)

    p_sym = sub.add_parser("symbols", allow_abbrev=False)
    p_sym.add_argument("--file", required=True, type=Path)
    p_sym.add_argument("--symbol", default=None)
    p_sym.add_argument("--max-lines", type=int, default=120)

    p_log = sub.add_parser("compress-log", allow_abbrev=False)
    p_log.add_argument("--file", required=True, type=Path)
    p_log.add_argument("--profile", choices=["auto", "pytest", "gcc", "modelsim", "generic"], default="auto")
    p_log.add_argument("--raw-out", type=Path, default=None)
    p_log.add_argument("--full", action="store_true")
    p_log.add_argument("--exit-code", type=int, default=None, help="Actual exit code of the logged process")

    p_rd = sub.add_parser("repo-delta", allow_abbrev=False)
    p_rd.add_argument("--root", required=True, type=Path)
    p_rd.add_argument("--ledger", type=Path, default=None)

    p_hp = sub.add_parser("handoff-pack", allow_abbrev=False)
    p_hp.add_argument("--input", required=True, type=Path)
    p_hp.add_argument("--format", choices=["md", "compact", "json"], default="md")

    p_rec = sub.add_parser("recommend", allow_abbrev=False)
    p_rec.add_argument("--file", type=Path)
    p_rec.add_argument("--lines", type=int)
    p_rec.add_argument("--bytes", type=int, dest="bytes_size")
    p_rec.add_argument("--task", choices=TASKS, default="read")
    p_rec.add_argument("--repeat", type=int, default=1)
    p_rec.add_argument("--needs-verbatim", action="store_true")
    p_rec.add_argument("--has-ledger", action="store_true")
    p_rec.add_argument("--research", action="store_true")
    p_rec.add_argument("--repo-files", type=int)
    for command in (p_rg, p_sym, p_log, p_rd, p_rec):
        command.add_argument("--format", choices=["json", "compact"], default="json")
    for command in (p_rg, p_sym):
        command.add_argument(
            "--raw-source",
            action="store_true",
            help="Explicit opt-in: return unredacted local source (cannot be combined with --redaction-mode). "
                 "Do NOT send raw-source output to untrusted agents or shared logs.",
        )
    for command in (p_rg, p_sym, p_log, p_hp):
        command.add_argument(
            "--redaction-mode",
            choices=REDACTION_MODES,
            default=None,
            help="Redaction policy applied to both JSON and compact output. "
                 "strict (default): fail-closed [REDACTED_AMBIGUOUS_CONTENT] after unclosed quotes; "
                 "diagnostic (opt-in): keep diagnostic/assignment continuations readable.",
        )
    for command in (p_rg, p_sym, p_log, p_rd, p_hp):
        command.add_argument(
            "--path-mode",
            choices=PATH_MODES,
            default=DEFAULT_PATH_MODE,
            help="Output path privacy mode: relative (default; hides usernames and external dirs), "
                 "basename (filename only), or absolute (explicit full local path).",
        )

    args = parser.parse_args(argv)
    compact = args.format == "compact"
    raw_source = bool(getattr(args, "raw_source", False))
    explicit_redaction_mode = getattr(args, "redaction_mode", None)
    if raw_source and explicit_redaction_mode is not None:
        parser.error("--raw-source cannot be combined with --redaction-mode; pass --raw-source alone for explicit unredacted local source.")
    effective_redact = not raw_source
    redaction_mode = explicit_redaction_mode if explicit_redaction_mode is not None else DEFAULT_REDACTION_MODE
    path_mode = getattr(args, "path_mode", DEFAULT_PATH_MODE)
    if args.cmd == "read-guard":
        res = read_guard(args.file, start=args.start, end=args.end, ledger_path=args.ledger,
                         raw=args.raw, max_lines=args.max_lines, redact=effective_redact,
                         redaction_mode=explicit_redaction_mode, path_mode=path_mode)
    elif args.cmd == "symbols":
        res = inspect_symbols(args.file, symbol_name=args.symbol, max_lines=args.max_lines,
                              compact=compact, redact=effective_redact,
                              redaction_mode=explicit_redaction_mode, path_mode=path_mode)
    elif args.cmd == "compress-log":
        if args.raw_out and (args.file.resolve() == args.raw_out.resolve()
                             or (args.raw_out.exists() and args.file.samefile(args.raw_out))):
            parser.error("--raw-out must be distinct from the source --file")
        raw_txt = args.file.read_bytes().decode("utf-8", errors="replace")
        res = compress_log(raw_txt, profile=args.profile, raw_out=args.raw_out, full=args.full,
                           process_exit_code=args.exit_code, redaction_mode=redaction_mode,
                           path_mode=path_mode)
    elif args.cmd == "repo-delta":
        res = repo_delta(args.root, ledger_path=args.ledger, path_mode=path_mode)
    elif args.cmd == "recommend":
        res = recommend_mode(args.file, lines=args.lines, bytes_size=args.bytes_size, task_kind=args.task,
                             repeat_count=args.repeat, needs_verbatim=args.needs_verbatim,
                             has_ledger=args.has_ledger, is_research_or_math=args.research, repo_files=args.repo_files)
    else:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        print(handoff_pack(data, out_format=args.format, redaction_mode=redaction_mode, path_mode=path_mode))
        return 0
    if compact:
        rendered = _compact(args.cmd, res, getattr(args, "profile", "auto"))
        if effective_redact:
            rendered = redact_secrets(rendered, redaction_mode=redaction_mode)[0]
        if args.cmd == "compress-log" and args.full:
            # Text-mode stdout on Windows would expand CRLF to CRCRLF.
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write(rendered.encode("utf-8"))
            else:
                sys.stdout.write(rendered)
        else:
            print(rendered)
    else:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"context_opt: {type(exc).__name__}. Check input, output paths and permissions.", file=sys.stderr)
        raise SystemExit(1) from None
