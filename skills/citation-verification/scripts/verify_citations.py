"""Offline structural citation, strict BibTeX parser, and fabrication auditor (<25 KB, pure stdlib)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_ENTRY_HEAD_RE = re.compile(r"@([A-Za-z]+)\s*([{(])")
_STRAY_AT_RE = re.compile(r"@")
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_FAKE_DOI_RE = re.compile(r"^10\.(?:0{4}|1000|9999)/(?:fake|test|placeholder|dummy|example)", re.I)
_ARXIV_ID_RE = re.compile(r"^(\d{2})(\d{2})\.(\d{4,5})(?:v\d+)?$")
_BIBTEX_META_TYPES = frozenset({"comment", "preamble", "string"})


def parse_bibtex_strict(text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Strict BibTeX parser reporting delimiter errors, unclosed quotes/entries, and duplicate fields."""
    entries: list[dict[str, Any]] = []
    parse_errors: list[dict[str, Any]] = []
    pos = 0
    n = len(text)
    in_string_outer = text.strip()
    if not in_string_outer:
        return [], []

    while pos < n:
        m = _ENTRY_HEAD_RE.search(text, pos)
        stray_m = _STRAY_AT_RE.search(text, pos)
        if stray_m and (not m or stray_m.start() < m.start()):
            before = text[pos : stray_m.start()]
            # Check outside comments whether stray '@' starts a malformed entry
            if not re.match(r"^[\s%]*$", before):
                pass
            if not m or stray_m.start() < m.start():
                ln = 1 + text[: stray_m.start()].count("\n")
                parse_errors.append({"line": ln, "error": "malformed_at_entry", "snippet": text[stray_m.start() : stray_m.start() + 32]})
                pos = stray_m.start() + 1
                continue
        if not m:
            break

        start_line = 1 + text[: m.start()].count("\n")
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        brace_start = m.end() - 1
        depth = 0
        in_quote = False
        end_idx = -1
        i = brace_start
        while i < n:
            ch = text[i]
            if ch == '"' and (i == 0 or text[i - 1] != "\\"):
                in_quote = not in_quote
            elif not in_quote:
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        end_idx = i
                        break
            i += 1

        if end_idx == -1 or depth != 0 or in_quote:
            parse_errors.append({"line": start_line, "error": "unclosed_entry_or_quote", "entry_type": etype})
            break

        pos = end_idx + 1
        if etype in _BIBTEX_META_TYPES:
            continue
        body = text[brace_start + 1 : end_idx]
        comma = body.find(",")
        if comma == -1:
            parse_errors.append({"line": start_line, "error": "malformed_entry_missing_comma", "entry_type": etype, "body": body.strip()[:60]})
            continue
        key = body[:comma].strip()
        if not key or re.search(r"\s", key):
            parse_errors.append({"line": start_line, "error": "invalid_or_empty_cite_key", "key": key})
            continue
        fields_raw = body[comma + 1 :]
        fields, dup_fields, field_errs = _parse_fields_strict(fields_raw, start_line)
        parse_errors.extend(field_errs)
        entries.append({"entry_type": etype, "cite_key": key, "fields": fields, "duplicate_fields": dup_fields})
    return entries, parse_errors


def parse_bibtex(text: str) -> list[dict[str, Any]]:
    entries, _ = parse_bibtex_strict(text)
    return entries


def _parse_fields_strict(raw: str, start_line: int) -> tuple[dict[str, str], dict[str, list[str]], list[dict[str, Any]]]:
    fields: dict[str, str] = {}
    all_values: dict[str, list[str]] = {}
    errors: list[dict[str, Any]] = []
    i = 0
    n = len(raw)
    expect_comma = False
    while i < n:
        while i < n and raw[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if expect_comma:
            if raw[i] != ",":
                errors.append({"line": start_line, "error": "missing_comma_between_fields", "near": raw[i : i + 24]})
                break
            i += 1
            while i < n and raw[i] in " \t\r\n":
                i += 1
            if i >= n:
                break
        m_fn = re.match(r"([A-Za-z][A-Za-z0-9_-]*)\s*=", raw[i:])
        if not m_fn:
            tail = raw[i:].strip()
            if tail:
                errors.append({"line": start_line, "error": "malformed_or_unassigned_field_token", "token": tail[:40]})
            break
        fname = m_fn.group(1).lower()
        j = i + m_fn.end()
        while j < n and raw[j] in " \t\r\n":
            j += 1
        if j >= n or raw[j] == ",":
            errors.append({"line": start_line, "error": "empty_field_value", "field": fname})
            break
        if raw[j] == "{":
            d = 0
            k = j
            closed = False
            while k < n:
                ch = raw[k]
                if ch == "\\" and k + 1 < n:
                    k += 2
                    continue
                if ch == "{":
                    d += 1
                elif ch == "}":
                    d -= 1
                    if d == 0:
                        closed = True
                        break
                k += 1
            if not closed:
                errors.append({"line": start_line, "error": "unclosed_field_brace", "field": fname})
                break
            val = raw[j + 1 : k].strip()
            i = k + 1
        elif raw[j] == '"':
            k = j + 1
            closed = False
            while k < n:
                if raw[k] == "\\" and k + 1 < n:
                    k += 2
                    continue
                if raw[k] == '"':
                    closed = True
                    break
                k += 1
            if not closed:
                errors.append({"line": start_line, "error": "unclosed_field_quote", "field": fname})
                break
            val = raw[j + 1 : k].strip()
            i = k + 1
        else:
            k = j
            while k < n and raw[k] not in ",\r\n":
                k += 1
            val = raw[j:k].strip()
            if not val or re.search(r"\s", val):
                errors.append({"line": start_line, "error": "malformed_bare_field_value", "field": fname, "value": val[:30]})
                break
            i = k
        expect_comma = True
        all_values.setdefault(fname, []).append(val)
        fields[fname] = val
    dup_fields = {k: vals for k, vals in all_values.items() if len(vals) > 1}
    return fields, dup_fields, errors


def _audit_doi(doi: str, issues: list[str]) -> None:
    if _FAKE_DOI_RE.search(doi) or "fake" in doi.lower() or "placeholder" in doi.lower():
        issues.append("fabricated_or_placeholder_doi")
    elif not _DOI_RE.match(doi):
        issues.append("malformed_doi")


def _audit_url(url: str, issues: list[str]) -> None:
    if any(h in url.lower() for h in ("example.com", "example.org", "example.net", "localhost")):
        issues.append("placeholder_url")


def _audit_eprint(eprint: str, current_year: int, issues: list[str]) -> None:
    m_arx = _ARXIV_ID_RE.match(eprint)
    if not m_arx:
        issues.append("malformed_arxiv_id")
        return
    yy, mm = int(m_arx.group(1)), int(m_arx.group(2))
    if mm < 1 or mm > 12 or yy < 7 or (yy == 7 and mm < 4) or yy > (current_year % 100):
        issues.append(f"implausible_arxiv_id:{eprint}")


def audit_citation_record(rec: dict[str, Any], *, current_year: int = 2026) -> dict[str, Any]:
    """Audit one citation record structurally; never claim semantic entailment without verified full-text check."""
    issues: list[str] = []
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else rec
    dup_fields = rec.get("duplicate_fields") if isinstance(rec.get("duplicate_fields"), dict) else {}
    etype = str(rec.get("entry_type") or "misc").lower()

    for df in sorted(dup_fields):
        issues.append(f"duplicate_field:{df}")

    doi_vals = dup_fields.get("doi") or ([str(fields.get("doi") or "").strip()] if fields.get("doi") else [])
    eprint_vals = dup_fields.get("eprint") or ([str(fields.get("eprint") or "").strip()] if fields.get("eprint") else [])
    url_vals = dup_fields.get("url") or ([str(fields.get("url") or "").strip()] if fields.get("url") else [])
    author = str(fields.get("author") or "").strip()
    year_raw = str(fields.get("year") or "").strip()
    title = str(fields.get("title") or "").strip()

    has_fallback_credit = etype in ("misc", "manual", "book", "proceedings") and bool(
        fields.get("editor") or fields.get("organization")
    )
    if not author and not has_fallback_credit:
        issues.append("missing_author")
    elif author and "placeholder" in author.lower():
        issues.append("placeholder_author")
    if not title:
        issues.append("missing_title")
    if not year_raw or not re.fullmatch(r"\d{4}", year_raw):
        issues.append("invalid_or_missing_year")
    elif int(year_raw) > current_year + 1 or int(year_raw) < 1800:
        issues.append(f"implausible_year:{year_raw}")

    if etype == "inproceedings" and not fields.get("booktitle"):
        issues.append("missing_venue")
    elif etype == "article" and not fields.get("journal"):
        issues.append("missing_venue")

    for dv in doi_vals:
        if dv:
            _audit_doi(dv, issues)
    for ev in eprint_vals:
        if ev:
            _audit_eprint(ev, current_year, issues)
    for uv in url_vals:
        if uv:
            _audit_url(uv, issues)

    if rec.get("retracted"):
        issues.append("retracted_notice")

    full_text_checked = bool(rec.get("full_text_read"))
    if issues:
        structural_status = "FABRICATION_SUSPECT_OR_INVALID" if any(
            x.startswith(("fabricated", "placeholder", "implausible", "retracted", "duplicate_field")) for x in issues
        ) else "STRUCTURAL_INCOMPLETE"
    elif doi_vals or eprint_vals or title:
        structural_status = "STRUCTURAL_VERIFIED"
    else:
        structural_status = "STRUCTURAL_INCOMPLETE"

    entailment_status = "SEMANTIC_ENTAILMENT_UNVERIFIED"
    if rec.get("http_status") == 200 and not full_text_checked:
        issues.append("url_http200_only_not_entailment")
        entailment_status = "UNVERIFIED_URL_ONLY"

    return {
        "cite_key": rec.get("cite_key") or rec.get("source_id") or "unknown",
        "structural_status": structural_status,
        "entailment_status": entailment_status,
        "semantic_entailment_verified": False,
        "issues": issues,
    }


def audit_bibtex_text(bib_text: str, *, current_year: int = 2026) -> dict[str, Any]:
    entries, parse_errors = parse_bibtex_strict(bib_text)
    seen_keys: set[str] = set()
    dup_keys: list[str] = []
    results: list[dict[str, Any]] = []
    for ent in entries:
        ck = ent["cite_key"]
        if ck in seen_keys:
            dup_keys.append(ck)
        seen_keys.add(ck)
        res = audit_citation_record(ent, current_year=current_year)
        if ck in dup_keys and "duplicate_key" not in res["issues"]:
            res["issues"].append("duplicate_key")
        results.append(res)

    if parse_errors:
        status = "PARSE_ERROR"
    elif not entries:
        status = "EMPTY"
    elif not dup_keys and all(r["structural_status"] == "STRUCTURAL_VERIFIED" for r in results):
        status = "STRUCTURAL_VERIFIED"
    else:
        status = "INVALID"

    all_ok = status == "STRUCTURAL_VERIFIED"
    return {
        "status": status,
        "entry_count": len(entries),
        "parse_errors": parse_errors,
        "duplicate_keys": sorted(set(dup_keys)),
        "all_structural_ok": all_ok,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Offline BibTeX & citation structural auditor.")
    parser.add_argument("--bib", type=Path, required=True)
    args = parser.parse_args(argv)
    rep = audit_bibtex_text(args.bib.read_text(encoding="utf-8"))
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["all_structural_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
