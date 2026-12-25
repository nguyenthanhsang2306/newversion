"""Path privacy formatting and credential redaction helpers for context_opt."""
from __future__ import annotations

from contextvars import ContextVar
import functools
import ntpath
import os
import posixpath
import re
import sys
from pathlib import Path
from typing import Any

_ACTIVE_CTX_FACADE_NS: ContextVar[dict[str, Any] | None] = ContextVar("_ctx_active_facade_ns", default=None)


def _bind_facade(fn: Any, facade_ns: dict[str, Any]) -> Any:
    @functools.wraps(fn)
    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        tok = _ACTIVE_CTX_FACADE_NS.set(facade_ns)
        try:
            return fn(*args, **kwargs)
        finally:
            _ACTIVE_CTX_FACADE_NS.reset(tok)

    return _wrapped


def _ctx_hook(name: str, default: Any) -> Any:
    ns = _ACTIVE_CTX_FACADE_NS.get()
    if ns is not None:
        return ns.get(name, default)
    mod = sys.modules.get("context_opt")
    if mod is not None and hasattr(mod, name):
        return getattr(mod, name)
    return default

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
    return _ctx_hook("redact_secrets", redact_secrets)(formatted, redaction_mode=meta_mode)[0]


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
QUOTED_SECRET_START_RE = re.compile(SECRET_ASSIGNMENT + r"""((?:[rRbBuUfF]{1,2})?)('''|"{3}|['"])""", re.I)
SECRET_POST_PATTERNS = (
    (re.compile(SECRET_ASSIGNMENT + r"""(?:\[REDACTED_[A-Z_]+\][^\s)\],}]+|(?!\[REDACTED_[A-Z_]+\](?:[\s)\],}]|$))[^'"\s)\],}]+)""", re.I), r"\1[REDACTED_SECRET]"),
)
SECRET_REDACT_PATTERNS = (*SECRET_PRE_PATTERNS, *SECRET_POST_PATTERNS)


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
    """Redact single-line, unbounded multiline, and unclosed quoted secret assignments."""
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
            str_prefix = m.group(2).lower()
            if "f" in str_prefix and "{" in same_line_tail and len(same_positions) >= 2:
                close_rel = same_positions[-1]
            else:
                close_rel = same_positions[0]
            close_idx = m.end() + close_rel + qlen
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
    pem_pat, pem_repl = PEM_SECRET_PATTERN
    redacted, n_pem = pem_pat.subn(lambda m: pem_repl + "".join(re.findall(r"\r\n|\r|\n", m[0])), redacted)
    count += n_pem
    redacted, n_quoted = _redact_quoted_assignments(redacted, redaction_mode=mode)
    count += n_quoted
    for pat, repl in SECRET_NON_PEM_PATTERNS:
        redacted, n = pat.subn(repl, redacted)
        count += n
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
