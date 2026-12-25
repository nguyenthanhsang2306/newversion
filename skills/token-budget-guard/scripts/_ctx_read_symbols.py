"""Incremental read_guard and AST/structural symbol extraction for context_opt."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _ctx_ledger as _led  # noqa: E402
import _ctx_redaction as _red  # noqa: E402

STRUCTURAL_PATTERNS = (
    ("function", re.compile(r"^\s*(?:static\s+|inline\s+|extern\s+|export\s+(?:default\s+)?)?(?:async\s+)?(?:function|fn|func|sub)\s+([A-Za-z_$][A-Za-z0-9_$]*)")),
    ("class_or_struct", re.compile(r"^\s*(?:export\s+)?(?:class|struct|interface|enum|module|entity)\s+([A-Za-z_][A-Za-z0-9_]*)")),
    ("c_function", re.compile(r"^\s*(?:[A-Za-z_][A-Za-z0-9_*<>\s]*?\s+)([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{?\s*$")),
    ("ps_function", re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_-]*)", re.I)),
    ("heading", re.compile(r"^(#{1,3}\s+.+)$")),
)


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
    path_mode: str = _red.DEFAULT_PATH_MODE,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Keep only hashes on disk. Redacts secrets consistently in JSON and compact unless redact=False."""
    do_redact, mode, effective_policy = _led._resolve_redaction_policy(redact, redaction_mode)
    pm = _red._validate_path_mode(path_mode)
    resolved = file_path.resolve()
    norm = _led.normalize_path(resolved)
    display_file = _red._sanitize_display_path(resolved, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
    ledger = {}
    if ledger_path and ledger_path.exists():
        if ledger_path.is_dir():
            raise ValueError("Ledger path is a directory.")
        if resolved.samefile(ledger_path):
            raise ValueError("Choose a ledger path distinct from the source.")
        ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig"))
    legacy = _led._snapshot_count(ledger)
    if not legacy:
        _led._validate_ledger_dict(ledger)
    files = ledger.get("files") if isinstance(ledger, dict) and not legacy else None
    if not isinstance(files, dict):
        files = {}
    prev = files.get(norm)
    if not isinstance(prev, dict):
        prev = None

    data = resolved.read_bytes()
    digest = _led.sha256_bytes(data)
    rows = data.splitlines(keepends=True)
    total = len(rows)
    result: dict[str, Any] = {
        "file": display_file,
        "sha256": digest,
        "total_lines": total,
        "redaction_mode": effective_policy,
    }
    if legacy:
        display_ledger = _red._sanitize_display_path(ledger_path, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
        result.update(legacy_snapshot_detected=True, legacy_ledger_path=display_ledger,
                      legacy_snapshot_entries=legacy, legacy_remediation=_led.LEGACY_REMEDIATION)
        warning = _red._ctx_hook("redact_secrets", _red.redact_secrets)(f"Warning: {display_ledger}: {_led.LEGACY_REMEDIATION}", redaction_mode=mode)[0]
        print(warning, file=sys.stderr)

    if prev and prev.get("sha256") == digest and not raw and start is None and end is None:
        safe_stub_name = _red._ctx_hook("redact_secrets", _red.redact_secrets)(resolved.name, redaction_mode=mode)[0]
        stub = f"[UNCHANGED sha256={digest[:12]} lines={total} file={safe_stub_name}] (pass --raw or --start/--end to inspect)"
        return dict(result, status="UNCHANGED_STUB",
                    saved_chars_est=max(0, len(data.decode("utf-8", errors="replace")) - len(stub)), content=stub)

    display_rows = None
    if do_redact:
        raw_text_lines = [_red._strip_eol(r.decode("utf-8", errors="replace")) for r in rows]
        masked_text, _ = _red._ctx_hook("redact_secrets", _red.redact_secrets)("\n".join(raw_text_lines), redaction_mode=mode)
        masked_lines = [_red._strip_eol(ln) for ln in _red._split_lines_keepends(masked_text)]
        if len(masked_lines) < total:
            masked_lines.extend([_red.AMBIGUOUS_REDACTED] * (total - len(masked_lines)))
        elif len(masked_lines) > total:
            masked_lines = masked_lines[:total]
        display_rows = [ln.encode("utf-8") for ln in masked_lines]
    blocks = [
        {"start": i + 1, "end": min(total, i + _led.BLOCK_SIZE),
         "sha256": _led.sha256_bytes(b"".join(rows[i:i + _led.BLOCK_SIZE]))}
        for i in range(0, total, _led.BLOCK_SIZE)
    ]
    lo = min(total + 1, max(1, start or 1))
    limit = max(1, max_lines)
    hi = min(total, end if end is not None else (total if raw else lo + limit - 1))
    ranges = [[lo, hi]]
    if not raw and prev and prev.get("sha256") != digest:
        delta, reliable = _led._delta_ranges(prev, blocks, total)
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
        content = _led._refetch(resolved, rows, ranges, display_rows)
        result.update(status="DELTA_CHANGED", diff_mode=diff_mode, refetched_from_source=True,
                      previous_total_lines=prev.get("total_lines") if type(prev.get("total_lines")) is int else None)
    else:
        selected = (display_rows if display_rows is not None else rows)[lo - 1:max(0, hi)]
        if display_rows is None:
            selected = [row.rstrip(b"\r\n") for row in selected]
        content = _led._number_rows(selected, lo)
        if not raw and total > hi and end is None:
            content += f"\n... [{total - hi} more lines; use --start {hi + 1} --end {min(total, hi + limit)} or symbols]"
        result["status"] = "RAW_BYPASS" if raw else "FIRST_READ"

    if ledger_path and not legacy:
        safe_files = {
            k: v for k, v in files.items()
            if Path(k).is_absolute() and (_led._valid_entry(v) or _led._valid_minimal_v1_file_entry(v))
        }
        safe_files[norm] = {"sha256": digest, "total_lines": total, "bytes": len(data),
                            "block_size": _led.BLOCK_SIZE, "block_hashes": blocks}
        out_ledger: dict[str, Any] = {
            "schema_version": 2 if all(_led._valid_entry(v) for v in safe_files.values()) else 1,
            "files": safe_files,
        }
        if isinstance(ledger.get("repo_root"), str) and isinstance(ledger.get("repo_files"), dict):
            out_ledger["repo_root"] = ledger["repo_root"]
            out_ledger["repo_files"] = ledger["repo_files"]
        _led._save_json(ledger_path, out_ledger)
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
                    path_mode: str = _red.DEFAULT_PATH_MODE,
                    base_dir: Path | None = None) -> dict[str, Any]:
    """Extract compact symbol index or exact source span for a single symbol."""
    do_redact, mode, effective_policy = _led._resolve_redaction_policy(redact, redaction_mode)
    pm = _red._validate_path_mode(path_mode)
    resolved = file_path.resolve()
    display_file = _red._sanitize_display_path(resolved, path_mode=pm, redaction_mode=mode, base_dir=base_dir)
    text = resolved.read_text(encoding="utf-8", errors="replace")
    orig_lines = [_red._strip_eol(ln) for ln in _red._split_lines_keepends(text)]
    if do_redact:
        masked_text = _red._ctx_hook("redact_secrets", _red.redact_secrets)(text, redaction_mode=mode)[0]
        lines = [_red._strip_eol(ln) for ln in _red._split_lines_keepends(masked_text)]
        if len(lines) < len(orig_lines):
            lines.extend([_red.AMBIGUOUS_REDACTED] * (len(orig_lines) - len(lines)))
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
                if orig_ln != mask_ln and leaf not in mask_ln:
                    continue
                filtered.append(s)
            syms = filtered
    if not syms:
        syms = _extract_structural_symbols(masked_text if do_redact else text)

    if symbol_name:
        matches = [s for s in syms if s["name"] == symbol_name or s["name"].endswith(f".{symbol_name}")]
        if not matches:
            avail = [_red._ctx_hook("redact_secrets", _red.redact_secrets)(s["name"], redaction_mode=mode)[0] if do_redact else s["name"] for s in syms[:30]]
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
            target["name"] = _red._ctx_hook("redact_secrets", _red.redact_secrets)(target["name"], redaction_mode=mode)[0]
        snippet = _led._format_slice(lines, lo, hi)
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
        dict(s, name=_red._ctx_hook("redact_secrets", _red.redact_secrets)(s["name"], redaction_mode=mode)[0]) if do_redact else dict(s)
        for s in syms
    ]
    outline_lines = [f"{s['kind']} {s['name']} [L{s['start_line']}-L{s['end_line']}]" for s in out_syms]
    outline_txt = "\n".join(outline_lines)
    if do_redact:
        outline_txt = _red._ctx_hook("redact_secrets", _red.redact_secrets)(outline_txt, redaction_mode=mode)[0]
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
