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
import json
import os
import re  # noqa: F401
import sys
import tempfile  # noqa: F401
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _ctx_adaptive import (  # noqa: E402
    CONTEXT_MODES,
    extract_failure_first_summary,
    plan_context_mode,
    read_headings_selective,
)
from _ctx_ledger import (  # noqa: E402
    ALLOWED_LEDGER_KEYS,
    BLOCK_SIZE,
    LEGACY_REMEDIATION,
    _delta_ranges,
    _format_slice,
    _is_reparse_or_link,
    _load_json,
    _number_rows,
    _refetch,
    _resolve_redaction_policy,
    _save_json,
    _snapshot_count,
    _valid_entry,
    _valid_minimal_v1_file_entry,
    _valid_rel_repo_path,
    _valid_repo_file_entry,
    _validate_ledger_dict,
    normalize_path,
    sha256_bytes,
)
from _ctx_log_repo_handoff import (  # noqa: E402
    CLUTTER_FILES,
    CLUTTERED_REPO_FILES,
    DEFAULT_EXCLUDES,
    GCC_NOISE_RE,
    GENERIC_NOISE_RE,
    LOG_BYTES,
    LOG_LINES,
    MODELSIM_NOISE_RE,
    PYTEST_NOISE_RE,
    READ_LINES,
    REPO_FILES,
    SYMBOL_BYTES,
    SYMBOL_LINES,
    TASKS,
    _is_noise_line,
    _protected_lines,
    _redact_fields,
    _repo_sizes,
    compress_log,
    handoff_pack,
    recommend_mode,
    repo_delta,
)
from _ctx_read_symbols import (  # noqa: E402
    STRUCTURAL_PATTERNS,
    _extract_python_symbols,
    _extract_structural_symbols,
    inspect_symbols,
    read_guard,
)
from _ctx_redaction import (  # noqa: E402
    AMBIGUOUS_REDACTED,
    ANSI_RE,
    BIB_START_RE,
    CRITICAL_SIGNAL_RE,
    DEFAULT_PATH_MODE,
    DEFAULT_REDACTION_MODE,
    ERROR_RE,
    EXIT_RE,
    NEW_ASSIGNMENT_LINE_RE,
    PATH_MODES,
    PEM_SECRET_PATTERN,
    QUOTED_SECRET_START_RE,
    REDACTION_MODES,
    SAFE_DIAG_CLASS_RE,
    SAFE_ESPIDF_PREFIX_RE,
    SAFE_EXIT_TOKEN_RE,
    SAFE_TRACE_BOILERPLATE,
    SCIENTIFIC_KEEP_RE,
    SECRET_ASSIGNMENT,
    SECRET_NON_PEM_PATTERNS,
    SECRET_POST_PATTERNS,
    SECRET_PRE_PATTERNS,
    SECRET_REDACT_PATTERNS,
    TEX_DELIMITER_RE,
    TRACE_END_RE,
    TRACE_START_RE,
    WARNING_RE,
    _format_display_path,
    _bind_facade,
    _ctx_hook,
    _has_trailing_unescaped_backslash,
    _is_diagnostic_or_scientific_line,
    _is_drive_relative_str,
    _is_posix_abs_str,
    _is_unc_str,
    _is_windows_abs_str,
    _line_end_and_next,
    _mask_ambiguous_line,
    _mask_credentials,
    _redact_quoted_assignments,
    _sanitize_display_path,
    _split_lines_keepends,
    _strip_eol,
    _unescaped_quote_positions,
    _validate_path_mode,
    _validate_redaction_mode,
    redact_secrets,
)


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

    if cmd == "plan-context":
        return f"CONTEXT_MODE={res['context_mode']} ({res['reason']}) headings={res['prefer_heading_aware_read']} failure_first={res['prefer_failure_first_log']}"
    if cmd == "read-headings":
        hdr = f"HEADINGS {res['file']} cache_hit={res['cache_hit']} sections={res['returned_sections']}/{res['total_sections']} status={res.get('evidence_status', 'COMPLETE')}"
        bodies = "\n".join(f"## {s['heading']} (L{s['start_line']}-L{s['end_line']})\n{s['content']}" for s in res["sections"])
        return hdr + ("\n" + bodies if bodies else "")
    if cmd == "failure-first":
        return f"FAILURE_FIRST {res['file']} lines={res['raw_lines']}->{res['kept_lines']} bytes={res['raw_bytes']}->{res['compact_bytes']} (-{res['byte_reduction_pct']}%) status={res.get('evidence_status', 'COMPLETE')}\n{res['content']}"

    return (f"{res['mode']} use_context_opt={str(res['use_context_opt']).lower()} "
            f"bytes={res['estimated_direct_bytes']}->{res['estimated_mode_bytes']} "
            f"{res['reason']} ({res['threshold_basis']})")


def main(argv: list[str] | None = None) -> int:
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

    p_plan = sub.add_parser("plan-context", allow_abbrev=False)
    p_plan.add_argument("--prompt", required=True)
    p_plan.add_argument("--num-files", type=int, default=1)
    p_plan.add_argument("--total-bytes", type=int, default=0)
    p_plan.add_argument("--cross-document", action="store_true")
    p_plan.add_argument("--full-research", action="store_true")

    p_hd = sub.add_parser("read-headings", allow_abbrev=False)
    p_hd.add_argument("--file", required=True, type=Path)
    p_hd.add_argument("--query", default="")
    p_hd.add_argument("--max-lines", type=int, default=80)
    p_hd.add_argument("--cache", type=Path, default=None)
    p_hd.add_argument("--env-hash", default="")

    p_ff = sub.add_parser("failure-first", allow_abbrev=False)
    p_ff.add_argument("--file", required=True, type=Path)
    p_ff.add_argument("--max-lines", type=int, default=60)

    for command in (p_rg, p_sym, p_log, p_rd, p_rec, p_plan, p_hd, p_ff):
        command.add_argument("--format", choices=["json", "compact"], default="json")
    for command in (p_rg, p_sym):
        command.add_argument(
            "--raw-source",
            action="store_true",
            help="Explicit opt-in: return unredacted local source (cannot be combined with --redaction-mode). "
                 "Do NOT send raw-source output to untrusted agents or shared logs.",
        )
    for command in (p_rg, p_sym, p_log, p_hp, p_hd, p_ff):
        command.add_argument(
            "--redaction-mode",
            choices=REDACTION_MODES,
            default=None,
            help="Redaction policy applied to both JSON and compact output. "
                 "strict (default): fail-closed [REDACTED_AMBIGUOUS_CONTENT] after unclosed quotes; "
                 "diagnostic (opt-in): keep diagnostic/assignment continuations readable.",
        )
    for command in (p_rg, p_sym, p_log, p_rd, p_hp, p_hd, p_ff):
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
    elif args.cmd == "plan-context":
        res = plan_context_mode(args.prompt, num_files=args.num_files, total_bytes=args.total_bytes,
                                cross_document=args.cross_document, full_research=args.full_research)
    elif args.cmd == "read-headings":
        res = read_headings_selective(args.file, query=args.query, max_lines=args.max_lines,
                                      cache_path=args.cache, redaction_mode=redaction_mode,
                                      path_mode=path_mode, env_hash=args.env_hash)
    elif args.cmd == "failure-first":
        res = extract_failure_first_summary(args.file, max_lines=args.max_lines,
                                            redaction_mode=redaction_mode, path_mode=path_mode)
    else:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        print(handoff_pack(data, out_format=args.format, redaction_mode=redaction_mode, path_mode=path_mode))
        return 0
    if compact:
        rendered = _compact(args.cmd, res, getattr(args, "profile", "auto"))
        if effective_redact:
            rendered = _ctx_hook("redact_secrets", redact_secrets)(rendered, redaction_mode=redaction_mode)[0]
        if args.cmd == "compress-log" and args.full:
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write(rendered.encode("utf-8"))
            else:
                sys.stdout.write(rendered)
        else:
            print(rendered)
    else:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


_FACADE_NS = globals()
for _exp_name in (
    "_sanitize_display_path",
    "read_guard",
    "inspect_symbols",
    "compress_log",
    "repo_delta",
    "handoff_pack",
    "recommend_mode",
    "plan_context_mode",
    "read_headings_selective",
    "extract_failure_first_summary",
    "main",
):
    _FACADE_NS[_exp_name] = _bind_facade(_FACADE_NS[_exp_name], _FACADE_NS)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"context_opt: {type(exc).__name__}. Check input, output paths and permissions.", file=sys.stderr)
        raise SystemExit(1) from None
