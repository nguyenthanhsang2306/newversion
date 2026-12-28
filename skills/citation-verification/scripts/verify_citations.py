"""Offline structural citation, BibTeX hygiene, and fabrication pattern auditor (<25 KB, pure stdlib)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_ENTRY_HEAD_RE = re.compile(r"@([A-Za-z]+)\s*([{(])")
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_FAKE_DOI_RE = re.compile(r"^10\.(?:0{4}|1000|9999)/(?:fake|test|placeholder|dummy|example)", re.I)
_ARXIV_ID_RE = re.compile(r"^(\d{2})(\d{2})\.(\d{4,5})(?:v\d+)?$")
_BIBTEX_META_TYPES = frozenset({"comment", "preamble", "string"})


def parse_bibtex(text: str) -> list[dict[str, Any]]:
    """Parse BibTeX entries safely handling nested braces/parens and skipping @comment/@preamble/@string."""
    entries: list[dict[str, Any]] = []
    pos = 0
    n = len(text)
    while pos < n:
        m = _ENTRY_HEAD_RE.search(text, pos)
        if not m:
            break
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        brace_start = m.end() - 1
        depth = 0
        in_quote = False
        end_idx = n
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
        pos = end_idx + 1
        if etype in _BIBTEX_META_TYPES:
            continue
        body = text[brace_start + 1 : end_idx]
        comma = body.find(",")
        if comma == -1:
            continue
        key = body[:comma].strip()
        if not key or re.search(r"\s", key):
            continue
        fields_raw = body[comma + 1 :]
        fields = _parse_fields(fields_raw)
        entries.append({"entry_type": etype, "cite_key": key, "fields": fields})
    return entries


def _parse_fields(raw: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    i = 0
    n = len(raw)
    while i < n:
        while i < n and raw[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        eq = raw.find("=", i)
        if eq == -1:
            break
        fname = raw[i:eq].strip().lower()
        j = eq + 1
        while j < n and raw[j] in " \t\r\n":
            j += 1
        if j >= n:
            break
        if raw[j] == "{":
            d = 0
            k = j
            while k < n:
                if raw[k] == "{":
                    d += 1
                elif raw[k] == "}":
                    d -= 1
                    if d == 0:
                        break
                k += 1
            val = raw[j + 1 : k].strip()
            i = k + 1
        elif raw[j] == '"':
            k = j + 1
            while k < n:
                if raw[k] == '"' and raw[k - 1] != "\\":
                    break
                k += 1
            val = raw[j + 1 : k].strip()
            i = k + 1
        else:
            k = j
            while k < n and raw[k] not in ",\r\n":
                k += 1
            val = raw[j:k].strip()
            i = k
        if fname:
            fields[fname] = val
    return fields


def audit_citation_record(rec: dict[str, Any], *, current_year: int = 2026) -> dict[str, Any]:
    """Audit one citation record structurally; never claim semantic entailment without verified full-text check."""
    issues: list[str] = []
    fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else rec
    etype = str(rec.get("entry_type") or "misc").lower()
    doi = str(fields.get("doi") or "").strip()
    eprint = str(fields.get("eprint") or "").strip()
    url = str(fields.get("url") or "").strip()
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

    if doi:
        if _FAKE_DOI_RE.search(doi) or "fake" in doi.lower() or "placeholder" in doi.lower():
            issues.append("fabricated_or_placeholder_doi")
        elif not _DOI_RE.match(doi):
            issues.append("malformed_doi")

    if eprint:
        m_arx = _ARXIV_ID_RE.match(eprint)
        if not m_arx:
            issues.append("malformed_arxiv_id")
        else:
            yy = int(m_arx.group(1))
            mm = int(m_arx.group(2))
            if mm < 1 or mm > 12 or yy < 7 or yy > (current_year % 100):
                issues.append(f"implausible_arxiv_id:{eprint}")

    if url and any(h in url.lower() for h in ("example.com", "example.org", "example.net", "localhost")):
        issues.append("placeholder_url")

    if rec.get("retracted"):
        issues.append("retracted_notice")

    full_text_checked = bool(rec.get("full_text_read"))
    if issues:
        structural_status = "FABRICATION_SUSPECT_OR_INVALID" if any(
            x.startswith(("fabricated", "placeholder", "implausible", "retracted")) for x in issues
        ) else "STRUCTURAL_INCOMPLETE"
    elif doi or eprint or title:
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
    entries = parse_bibtex(bib_text)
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
    return {
        "entry_count": len(entries),
        "duplicate_keys": sorted(set(dup_keys)),
        "all_structural_ok": not dup_keys and all(r["structural_status"] == "STRUCTURAL_VERIFIED" for r in results),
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
