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
import _ctx_log_repo_handoff as _lrh  # noqa: E402
import _ctx_redaction as _red  # noqa: E402

CONTEXT_MODES: tuple[str, ...] = ("DIRECT", "TARGETED", "MULTI_SOURCE", "DEEP")
_HEADING_CACHE_KIND = "token_budget_guard_heading_cache"
_CACHE_POLICY_VERSION = "5.2.1"

_FORMULA_OR_SIG_RE = re.compile(
    r"(?:^[ \t]*(?:def|class|fn|async[ \t]+def|module|static[ \t]+|void[ \t]+|int[ \t]+|float[ \t]+|double[ \t]+|uint\w+_t[ \t]+)\b|"
    r"\$\$[\s\S]*?\$\$|\\[a-zA-Z]+\{)",
    re.M,
)
_UNIT_NUM_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:uA|mA|A|mV|V|GHz|MHz|kHz|Hz|kOhm|MOhm|Ohm|ms|us|ns|s|dB|%|k\u03a9|k\u2126|\u00b5A|\u03bcA|\u00b5s|\u03bcs)\b",
    re.I,
)
_TIMING_VIOLATION_RE = re.compile(
    r"(?:timing\s+constraints?\s+(?:are\s+)?not\s+met|timing\s+(?:violation|failure|error|not\s+met)|"
    r"(?:setup|hold)\s+(?:time\s+)?violation|unconstrained\s+(?:clocks?|paths?)|"
    r"\b(?:wns|tns|whs|ths|slack)\b[^\n]{0,20}-\d+(?:\.\d+)?)",
    re.I,
)
_LINKER_BUILD_RE = re.compile(
    r"(?:(?:^|\b)(?:ld|collect2|lld|link)(?:\.exe)?\s*:|cannot\s+find\s+-l\S+|"
    r"undefined\s+(?:reference|symbol)|unresolved\s+external|multiple\s+definition|"
    r"region\s+['\"`]?\w+['\"`]?\s+overflowed|make(?:\[\d+\])?:\s*\*\*\*|ninja:\s*build\s+stopped)",
    re.I,
)
_RUNTIME_FAULT_RE = re.compile(
    r"\b(?:brownout|watchdog|task_wdt|wdt\s+(?:reset|timeout|trigger\w*)|guru\s+meditation|"
    r"hardfault|busfault|memmanage|usagefault|stack\s+overflow|heap\s+corrupt\w*|"
    r"out\s+of\s+memory|kernel\s+panic|core\s+dump\w*|backtrace)\b",
    re.I,
)
_HAZARD_WARN_RE = re.compile(
    r"(?:\b(?:danger|hazard|caution|critical\s+warning|safety_override|unsafe|overcurrent|"
    r"overvoltage|overtemperature|short\s+circuit|thermal\s+shutdown|disconnect\s+power|"
    r"do\s+not\s+connect|high\s+voltage|test_fail)\b|"
    r"c\u1ea3nh\s+b\u00e1o|canh\s+bao|nguy\s+hi\u1ec3m|nguy\s+hiem|qu\u00e1\s+d\u00f2ng|qua\s+dong|"
    r"qu\u00e1\s+\u00e1p|qua\s+ap|qu\u00e1\s+nhi\u1ec7t|qua\s+nhiet|ng\u1eaft\s+ngu\u1ed3n|ngat\s+nguon|"
    r"ch\u1eadp\s+m\u1ea1ch|chap\s+mach|nghi\u00eam\s+c\u1ea5m|l\u1ed7i\s+nghi\u00eam\s+tr\u1ecdng)",
    re.I,
)


def _is_tier1_diagnostic(ln: str) -> bool:
    return bool(
        _red.EXIT_RE.search(ln)
        or _red.ERROR_RE.search(ln)
        or _red.WARNING_RE.search(ln)
        or _red.TRACE_START_RE.search(ln)
        or _TIMING_VIOLATION_RE.search(ln)
        or _LINKER_BUILD_RE.search(ln)
        or _RUNTIME_FAULT_RE.search(ln)
        or _HAZARD_WARN_RE.search(ln)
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


def _check_safe_path(path: Path, *, must_exist: bool) -> Path:
    abs_p = Path(os.path.abspath(str(path)))
    cur = Path(abs_p.anchor) if abs_p.anchor else Path("/")
    rel = abs_p.relative_to(cur) if abs_p != cur else Path()
    for seg in rel.parts:
        cur = cur / seg
        if os.path.lexists(cur) and _is_reparse_point(cur):
            raise ValueError(f"Symlink/ReparsePoint refused: {cur}")
    if must_exist and not abs_p.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    if os.path.lexists(abs_p):
        st = os.lstat(abs_p)
        if not abs_p.is_file() or getattr(st, "st_nlink", 1) > 1:
            raise ValueError(f"Unsafe target (hardlink or non-regular file) refused: {abs_p}")
    return abs_p


def _validate_cache_destination(cache_path: Path, safe_source: Path) -> Path:
    safe_c = _check_safe_path(cache_path, must_exist=False)
    if str(safe_c).lower() == str(safe_source).lower():
        raise ValueError("CACHE_SOURCE_ALIAS_REFUSED: cache_path cannot alias source file")
    if safe_c.exists():
        try:
            if os.path.samefile(safe_c, safe_source):
                raise ValueError("CACHE_SOURCE_ALIAS_REFUSED: cache_path resolves to source file")
        except OSError:
            pass
    if safe_c.suffix.lower() != ".json":
        raise ValueError(f"CACHE_PATH_REJECTED: must use .json extension: {safe_c.name}")
    return safe_c


def _heading_entry_digest(
    cache_key: str,
    src_sha: str,
    env_hash: str,
    total_sections: int,
    sections: list[dict[str, Any]],
    *,
    truncated: bool,
    omitted_critical_count: int,
    evidence_status: str,
) -> str:
    return hashlib.sha256(
        json.dumps(
            {
                "kind": _HEADING_CACHE_KIND,
                "ver": _CACHE_POLICY_VERSION,
                "k": cache_key,
                "src": src_sha,
                "env": env_hash,
                "tot": total_sections,
                "trunc": truncated,
                "omit": omitted_critical_count,
                "ev": evidence_status,
                "sec": sections,
            },
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest().lower()


def _validate_heading_cache_entry(
    cache_key: str,
    ent: Any,
    src_sha: str,
    env_hash: str,
) -> dict[str, Any] | None:
    if not isinstance(ent, dict) or ent.get("cache_kind") != _HEADING_CACHE_KIND or ent.get("policy_version") != _CACHE_POLICY_VERSION:
        return None
    if ent.get("source_sha256") != src_sha or ent.get("env_hash") != env_hash:
        return None
    tot = ent.get("total_sections")
    secs = ent.get("sections")
    trunc = ent.get("truncated")
    omit = ent.get("omitted_critical_count")
    ev_st = ent.get("evidence_status")
    if type(tot) is not int or tot < 0 or not isinstance(secs, list):
        return None
    if not isinstance(trunc, bool) or type(omit) is not int or omit < 0:
        return None
    if ev_st not in ("COMPLETE", "INSUFFICIENT_EVIDENCE"):
        return None
    expected_ev = "INSUFFICIENT_EVIDENCE" if omit > 0 else "COMPLETE"
    if ev_st != expected_ev:
        return None
    for s in secs:
        if not isinstance(s, dict):
            return None
        if not all(k in s for k in ("heading", "start_line", "end_line", "content", "truncated")):
            return None
        if type(s["start_line"]) is not int or type(s["end_line"]) is not int or s["start_line"] > s["end_line"]:
            return None
        if not isinstance(s["heading"], str) or not isinstance(s["content"], str) or not isinstance(s["truncated"], bool):
            return None
    if ent.get("entry_sha256") != _heading_entry_digest(
        cache_key, src_sha, env_hash, tot, secs,
        truncated=trunc, omitted_critical_count=omit, evidence_status=ev_st,
    ):
        return None
    return ent


def _has_critical_content(text: str) -> bool:
    for ln in text.splitlines():
        if _is_tier1_diagnostic(ln) or "SAFETY" in ln.upper():
            return True
    return bool(_FORMULA_OR_SIG_RE.search(text) or _UNIT_NUM_RE.search(text))


def read_headings_selective(
    file_path: Path,
    *,
    query: str = "",
    max_lines: int = 80,
    cache_path: Path | None = None,
    redaction_mode: str = "strict",
    path_mode: str = _red.DEFAULT_PATH_MODE,
    env_hash: str = "",
) -> dict[str, Any]:
    """Selectively read matching Markdown/text sections from a single byte snapshot with strict redaction and ownership-checked caching."""
    rmode = _red._validate_redaction_mode(redaction_mode)
    safe_p = _check_safe_path(file_path, must_exist=True)
    safe_c = _validate_cache_destination(cache_path, safe_p) if cache_path is not None else None

    # Single-snapshot byte read: eliminates hash-vs-read TOCTOU race (R2-P1-22)
    raw_bytes = safe_p.read_bytes()
    src_sha = hashlib.sha256(raw_bytes).hexdigest().lower()
    cache_key = hashlib.sha256(
        f"{_CACHE_POLICY_VERSION}:{safe_p}:{src_sha}:{query}:{max_lines}:{rmode}:{env_hash}".encode("utf-8")
    ).hexdigest()[:24]

    if safe_c is not None and safe_c.exists():
        try:
            cache_obj = json.loads(safe_c.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise ValueError("CACHE_FOREIGN_OR_CORRUPT_REFUSED: existing cache JSON is invalid") from exc
        if not isinstance(cache_obj, dict) or cache_obj.get("cache_kind") != _HEADING_CACHE_KIND or not isinstance(cache_obj.get("entries"), dict):
            raise ValueError("CACHE_FOREIGN_FILE_REFUSED: existing JSON is not a heading cache; refusing overwrite")
        ent = _validate_heading_cache_entry(cache_key, cache_obj["entries"].get(cache_key), src_sha, env_hash)
        if ent is not None:
            return {
                "file": _red._sanitize_display_path(safe_p, path_mode=path_mode, redaction_mode=rmode),
                "source_sha256": src_sha,
                "cache_hit": True,
                "duplicate_suppressed": True,
                "total_sections": ent["total_sections"],
                "returned_sections": len(ent["sections"]),
                "truncated": bool(ent.get("truncated", False)),
                "omitted_critical_count": int(ent.get("omitted_critical_count", 0)),
                "evidence_status": str(ent.get("evidence_status", "COMPLETE")),
                "sections": ent["sections"],
            }

    # Full-stream strict redaction BEFORE heading extraction/slicing (closes multiline & heading leaks R2-P1-23)
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    red_full_text, _ = _red._ctx_hook("redact_secrets", _red.redact_secrets)(raw_text, redaction_mode=rmode)
    lines = _red._split_lines_keepends(red_full_text)
    sections: list[dict[str, Any]] = []
    cur_title = "(preamble)"
    cur_start = 1
    buf: list[str] = []
    for idx, raw_ln in enumerate(lines, 1):
        ln = _red._strip_eol(raw_ln)
        if re.match(r"^#{1,6}\s+", ln):
            if buf or cur_title != "(preamble)":
                sections.append({"heading": cur_title, "start_line": cur_start, "end_line": idx - 1, "lines": buf})
            cur_title = ln.lstrip("#").strip()
            cur_start = idx
            buf = [ln]
        else:
            buf.append(ln)
    if buf or not sections:
        sections.append({"heading": cur_title, "start_line": cur_start, "end_line": len(lines), "lines": buf})

    q_toks = {t for t in re.findall(r"[^\W_]{2,}", (query or "").lower(), flags=re.UNICODE)}
    scored: list[tuple[int, dict[str, Any]]] = []
    all_crit_sections = 0
    for sec in sections:
        body_txt = "\n".join(sec["lines"])
        hay_toks = set(re.findall(r"[^\W_]{2,}", (sec["heading"] + "\n" + body_txt).lower(), flags=re.UNICODE))
        title_toks = set(re.findall(r"[^\W_]{2,}", sec["heading"].lower(), flags=re.UNICODE))
        hits = sum(2 if t in title_toks else 1 for t in q_toks if t in hay_toks)
        has_safety = _has_critical_content(body_txt)
        if has_safety:
            all_crit_sections += 1
        if not q_toks or hits > 0 or has_safety:
            scored.append((hits + (2 if has_safety else 0), sec))

    scored.sort(key=lambda it: (-it[0], it[1]["start_line"]))
    chosen: list[dict[str, Any]] = []
    used_lines = 0
    seen_hashes: set[str] = set()
    any_truncated = False
    omitted_critical = 0

    for _, sec in scored:
        sec_lines = sec["lines"]
        body_txt = "\n".join(sec_lines)
        sec_norm = " ".join(body_txt.split())
        sh = hashlib.sha256(sec_norm.encode("utf-8")).hexdigest()[:16]
        if sh in seen_hashes:
            continue
        seen_hashes.add(sh)
        rem = max_lines - used_lines
        if rem <= 0:
            any_truncated = True
            if _has_critical_content(body_txt):
                omitted_critical += 1
            continue
        if len(sec_lines) <= rem:
            kept_idx = list(range(len(sec_lines)))
            sec_trunc = False
        else:
            # Budget smaller than section: always prioritize critical/warning/formula/signature lines inside section!
            sec_trunc = True
            any_truncated = True
            crit_pos = [
                i for i, l in enumerate(sec_lines)
                if _is_tier1_diagnostic(l)
                or "SAFETY" in l.upper() or _FORMULA_OR_SIG_RE.search(l) or _UNIT_NUM_RE.search(l)
            ]
            kept_set = {0} if rem >= 1 else set()
            for ci in crit_pos:
                if len(kept_set) < rem:
                    kept_set.add(ci)
                elif ci not in kept_set:
                    omitted_critical += 1
            for fi in range(len(sec_lines)):
                if len(kept_set) >= rem:
                    break
                kept_set.add(fi)
            kept_idx = sorted(kept_set)

        kept_text = "\n".join(sec_lines[i] for i in kept_idx)
        actual_start = sec["start_line"] + kept_idx[0] if kept_idx else sec["start_line"]
        actual_end = sec["start_line"] + kept_idx[-1] if kept_idx else sec["start_line"]
        ranges = []
        for idx_k in kept_idx:
            ln_no = sec["start_line"] + idx_k
            if ranges and ranges[-1][1] + 1 == ln_no:
                ranges[-1][1] = ln_no
            else:
                ranges.append([ln_no, ln_no])

        chosen.append({
            "heading": sec["heading"],
            "start_line": actual_start,
            "end_line": actual_end,
            "full_section_range": [sec["start_line"], sec["end_line"]],
            "returned_ranges": ranges,
            "truncated": sec_trunc,
            "section_sha256": hashlib.sha256(kept_text.encode("utf-8")).hexdigest()[:16],
            "content": kept_text,
        })
        used_lines += len(kept_idx)

    ev_status = "INSUFFICIENT_EVIDENCE" if omitted_critical > 0 else ("TRUNCATED_PARTIAL" if any_truncated else "COMPLETE")
    res = {
        "file": _red._sanitize_display_path(safe_p, path_mode=path_mode, redaction_mode=rmode),
        "source_sha256": src_sha,
        "cache_hit": False,
        "duplicate_suppressed": True,
        "total_sections": len(sections),
        "returned_sections": len(chosen),
        "truncated": any_truncated,
        "omitted_critical_count": omitted_critical,
        "evidence_status": ev_status,
        "sections": chosen,
    }
    if safe_c is not None:
        safe_c.parent.mkdir(parents=True, exist_ok=True)
        existing: dict[str, Any] = {}
        if safe_c.is_file():
            loaded = json.loads(safe_c.read_text(encoding="utf-8"))
            existing = {
                k: v for k, v in loaded["entries"].items()
                if isinstance(v, dict) and v.get("cache_kind") == _HEADING_CACHE_KIND and v.get("env_hash") == env_hash
            }
        existing[cache_key] = {
            "cache_kind": _HEADING_CACHE_KIND,
            "policy_version": _CACHE_POLICY_VERSION,
            "source_sha256": src_sha,
            "env_hash": env_hash,
            "total_sections": len(sections),
            "truncated": any_truncated,
            "omitted_critical_count": omitted_critical,
            "evidence_status": ev_status,
            "entry_sha256": _heading_entry_digest(
                cache_key, src_sha, env_hash, len(sections), chosen,
                truncated=any_truncated, omitted_critical_count=omitted_critical, evidence_status=ev_status,
            ),
            "sections": chosen,
        }
        payload = (json.dumps({"schema_version": "2.0.0", "cache_kind": _HEADING_CACHE_KIND, "entries": existing}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        fd, tmp = tempfile.mkstemp(prefix=".hc_", suffix=".tmp", dir=str(safe_c.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
            os.replace(tmp, safe_c)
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
    path_mode: str = _red.DEFAULT_PATH_MODE,
) -> dict[str, Any]:
    """Failure-first extractor reusing full-stream strict redaction and diagnostic detection over the ENTIRE file."""
    rmode = _red._validate_redaction_mode(redaction_mode)
    safe_p = _check_safe_path(log_path, must_exist=True)
    raw_bytes = safe_p.read_bytes()
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    norm_raw_bytes = len(raw_text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))

    # Run full-stream RC3 redaction BEFORE line classification/slicing (closes multiline secrets R2-P1-23)!
    red_text, red_count = _red._ctx_hook("redact_secrets", _red.redact_secrets)(raw_text, redaction_mode=rmode)
    lines = [_red._strip_eol(x) for x in _red._split_lines_keepends(red_text)]
    prot_set, _ = _lrh._protected_lines(lines)

    tier1: list[tuple[int, str]] = []
    tier2: list[tuple[int, str]] = []
    for idx, ln in enumerate(lines):
        if _is_tier1_diagnostic(ln):
            tier1.append((idx + 1, ln))
        elif idx in prot_set or _FORMULA_OR_SIG_RE.search(ln) or _UNIT_NUM_RE.search(ln):
            tier2.append((idx + 1, ln))

    all_critical = sorted({ln_no: txt for ln_no, txt in (tier1 + tier2)}.items())
    budget = max(1, max_lines)
    chosen_map: dict[int, str] = {}
    if len(lines) <= budget:
        for idx, ln in enumerate(lines):
            chosen_map[idx + 1] = ln
    else:
        # Allocate budget strictly failure-first: errors/exits/warnings NEVER starved by early noise!
        for ln_no, txt in tier1:
            if len(chosen_map) >= budget:
                break
            chosen_map[ln_no] = txt
        for ln_no, txt in tier2:
            if len(chosen_map) >= budget:
                break
            if ln_no not in chosen_map:
                chosen_map[ln_no] = txt
        if not chosen_map and lines:
            tail_start = max(1, len(lines) - min(15, budget) + 1)
            for i in range(tail_start, len(lines) + 1):
                chosen_map[i] = lines[i - 1]

    kept_line_nos = sorted(chosen_map)
    critical = [f"L{ln_no}: {chosen_map[ln_no]}" for ln_no in kept_line_nos]

    omitted_lines = max(0, len(lines) - len(kept_line_nos))
    omitted_crit = sum(1 for ln_no, _ in all_critical if ln_no not in chosen_map)
    truncated = omitted_lines > 0
    if omitted_crit > 0:
        ev_status = "INSUFFICIENT_EVIDENCE"
    elif truncated:
        ev_status = "TRUNCATED_PARTIAL"
    else:
        ev_status = "COMPLETE"

    disp_path = _red._sanitize_display_path(safe_p, path_mode=path_mode, redaction_mode=rmode)
    if truncated:
        critical.append(f"[OMITTED {omitted_lines} lines ({omitted_crit} critical) — inspect full source: {disp_path}]")

    raw_byte_len = len(raw_bytes)
    comp_txt = "\n".join(critical)
    comp_bytes = len(comp_txt.encode("utf-8"))
    return {
        "schema_version": "1.1.0",
        "file": disp_path,
        "raw_lines": len(lines),
        "kept_lines": len(kept_line_nos),
        "omitted_lines": omitted_lines,
        "truncated": truncated,
        "total_critical_lines": len(all_critical),
        "omitted_critical_count": omitted_crit,
        "evidence_status": ev_status,
        "source_pointer": {
            "file": disp_path,
            "raw_lines": len(lines),
            "kept_line_numbers": kept_line_nos,
            "read_full_source_required": truncated,
        },
        "redaction_count": red_count,
        "raw_bytes": raw_byte_len,
        "normalized_raw_bytes": norm_raw_bytes,
        "compact_bytes": comp_bytes,
        "byte_reduction_pct": round(100.0 * (1.0 - comp_bytes / max(1, raw_byte_len)), 2),
        "content": comp_txt,
    }
