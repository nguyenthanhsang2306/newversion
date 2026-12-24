"""Build & query local KB index (SQLite FTS5 + JSON fallback) with intent-aware pre-LIMIT ranking."""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import unicodedata
import uuid
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402
import git_privacy as GP  # noqa: E402

INDEX_SCHEMA_VERSION = "2.2.0"

SEARCH_SCOPES: tuple[str, ...] = ("local_first", "local_only", "supplementary_only", "all")

_ROLE_PRIVILEGE: dict[str, int] = {
    "PRIMARY_USER_MATERIAL": 5,
    "MIXED_PRIMARY_AND_SUPPLEMENTARY": 4,
    "SUPPLEMENTARY_OFFICIAL": 3,
    "SUPPLEMENTARY_ACADEMIC": 2,
    "SUPPLEMENTARY_COMMUNITY": 1,
    "UNVERIFIED": 0,
}

_ROLE_BONUS: dict[str, int] = {
    "PRIMARY_USER_MATERIAL": 45,
    "MIXED_PRIMARY_AND_SUPPLEMENTARY": 35,
    "SUPPLEMENTARY_OFFICIAL": 18,
    "SUPPLEMENTARY_ACADEMIC": 12,
    "SUPPLEMENTARY_COMMUNITY": 0,
    "UNVERIFIED": -25,
}

_CONFLICT_SEVERITY: dict[str, int] = {
    "NONE": 0,
    "UNRESOLVED_DISPUTE": 1,
    "VERSION_OR_SCOPE_DIFF": 2,
    "NOTATION_OR_CONVENTION_DIFF": 3,
    "FACTUAL_CONTRADICTION": 4,
    "SAFETY_OVERRIDE_REQUIRED": 5,
}

CHUNK_TYPES: tuple[str, ...] = (
    "concept",
    "definition",
    "formula",
    "derivation",
    "algorithm",
    "implementation",
    "example",
    "troubleshooting",
    "limitation",
    "source_metadata",
    "citation",
    "project_state",
)

QUERY_INTENTS: tuple[str, ...] = (
    "CONCEPT_QUERY",
    "IMPLEMENTATION_QUERY",
    "FORMULA_QUERY",
    "TROUBLESHOOTING_QUERY",
    "CITATION_QUERY",
    "SOURCE_LOOKUP",
    "PROJECT_QUERY",
)

_CHUNK_PRIORITY_BY_INTENT: dict[str, dict[str, int]] = {
    "CONCEPT_QUERY": {
        "concept": 100, "definition": 95, "algorithm": 90, "formula": 80, "derivation": 75,
        "example": 75, "implementation": 70, "troubleshooting": 65, "limitation": 60,
        "project_state": 25, "citation": -80, "source_metadata": -100,
    },
    "IMPLEMENTATION_QUERY": {
        "implementation": 100, "algorithm": 85, "example": 75, "troubleshooting": 70,
        "concept": 55, "definition": 50, "limitation": 45, "formula": 40, "derivation": 30,
        "project_state": 20, "citation": -80, "source_metadata": -100,
    },
    "FORMULA_QUERY": {
        "formula": 100, "derivation": 95, "definition": 80, "algorithm": 70, "concept": 60,
        "example": 55, "limitation": 45, "implementation": 40, "troubleshooting": 25,
        "project_state": 15, "citation": -80, "source_metadata": -100,
    },
    "TROUBLESHOOTING_QUERY": {
        "troubleshooting": 100, "limitation": 85, "implementation": 70, "example": 55,
        "concept": 45, "definition": 35, "algorithm": 30, "formula": 25, "derivation": 20,
        "project_state": 15, "citation": -80, "source_metadata": -100,
    },
    "CITATION_QUERY": {
        "source_metadata": 100, "citation": 95, "project_state": 20,
    },
    "SOURCE_LOOKUP": {
        "source_metadata": 100, "citation": 95, "project_state": 20,
    },
    "PROJECT_QUERY": {
        "project_state": 100, "concept": 50, "limitation": 45, "source_metadata": -40, "citation": -40,
    },
}

_POSTURE_BONUS: dict[str, int] = {
    "VERIFIED_ELIGIBLE": 30,
    "LOCAL_NOTE": 15,
    "PARTIALLY_ELIGIBLE": 10,
    "METADATA": 0,
    "HISTORICAL_ONLY": -10,
    "CONFLICTING": -15,
    "STALE": -30,
    "UNVERIFIED": -50,
}

_HEADING_SPLIT_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_SOURCE_ID_FIND_RE = re.compile(r"(?<![A-Za-z0-9_-])([A-Z]{2,8}[-_][A-Z0-9][A-Z0-9_-]{0,24})(?![A-Za-z0-9_-])")
_CHUNK_TYPE_DIRECTIVE_RE = re.compile(r"<!--\s*chunk_type:\s*([a-z_]+)\s*-->", re.I)
_SOURCE_ROLE_DIRECTIVE_RE = re.compile(r"<!--\s*source_role:\s*([A-Z_]+)\s*-->", re.I)
_CONFLICT_STATUS_DIRECTIVE_RE = re.compile(r"<!--\s*conflict_status:\s*([A-Z_]+)\s*-->", re.I)
_IDENT_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+(?:[-+:_/.][A-Za-z0-9_]+)+|[A-Za-z]+\+{2}|[A-Za-z]+#")
_USER_NOTES_RE = re.compile(r"(<!-- USER-NOTES:START -->[\s\S]*?<!-- USER-NOTES:END -->)")
_DOMAIN_MAPS_RE = re.compile(r"(<!-- DOMAIN-MAPS:START -->[\s\S]*?<!-- DOMAIN-MAPS:END -->)")
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_SKIP_MD_NAMES = frozenset({"index.md"})
_DOI_IN_TEXT_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\"'<>()]+", re.I)
_URL_IN_TEXT_RE = re.compile(r"https?://[^\s,;\"'<>()]+", re.I)
_FENCED_BLOCK_STRIP_RE = re.compile(r"(?m)^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?^ {0,3}\1[ \t]*$", re.M)
_PLACEHOLDER_STRIP_RE = re.compile(r"<[A-Za-z0-9_ -]{2,40}>|\{\{[^}]+\}\}")
_EXAMPLE_ID_STRIP_RE = re.compile(
    r"(?i)(?:\b(?:e\.g\.|for\s+example)\s*[:=,]?\s*(?:[`'\"]\s*)?|\b(?:example|sample)\s*[:=]\s*(?:[`'\"(\[]\s*)?)[A-Z]{2,8}[-_][A-Z0-9][A-Z0-9_-]{0,24}\b"
)
_UNKNOWN_CITE_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_-])("
    r"(?:SRC|EXT|REF|DOC|PAPER|BOOK|DUP|SUP|URL|WEB|SLIDE|LEC|TRM|DS)[-_][A-Z0-9][A-Z0-9_-]{0,24}"
    r")(?![A-Za-z0-9_-])"
)
_SUPP_PREFIX_RE = re.compile(r"^(?:EXT|SUP|DUP|WEB|URL|REF|PAPER|BOOK)[-_]", re.I)


def _strip_non_citation_markdown(text: str) -> str:
    """Strip HTML comments, fenced blocks, inline code, placeholders, and explicit examples before citation scanning."""
    out = _HTML_COMMENT_STRIP_RE.sub(" ", text)
    out = _FENCED_BLOCK_STRIP_RE.sub(" ", out)
    out = C.strip_inline_code_preserving_source_ids(out)
    out = _PLACEHOLDER_STRIP_RE.sub(" ", out)
    return _EXAMPLE_ID_STRIP_RE.sub(" ", out)


def _extract_unknown_citation_ids(text: str, valid_ids: set[str] | None = None) -> list[str]:
    clean = _strip_non_citation_markdown(text)
    found = set(_UNKNOWN_CITE_ID_RE.findall(clean))
    if valid_ids:
        found -= valid_ids
    return sorted(found)


def _parse_semver(ver: str) -> tuple[int, int, int]:
    parts = re.findall(r"\d+", str(ver or ""))
    nums = [int(x) for x in parts[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def fts5_available() -> bool:
    conn = None
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE _probe USING fts5(x, tokenize='unicode61')")
        conn.execute("INSERT INTO _probe(x) VALUES ('ok')")
        return True
    except sqlite3.Error:
        return False
    finally:
        if conn is not None:
            conn.close()


def _extract_tags(text: str) -> list[str]:
    found: list[str] = []
    for tag in (*C.EPISTEMIC_TAGS, *C.LOCAL_FIRST_DISTINCTION_TAGS):
        if tag in text and tag not in found:
            found.append(tag)
    return found


def _resolve_chunk_authority(
    rel_path: str,
    body: str,
    sids: list[str],
    posture: str,
    reg_res: dict[str, Any] | None,
    *,
    explicit_role: str | None = None,
    explicit_conflict: str | None = None,
    extra_warnings: list[str] | None = None,
    unknown_cites: list[str] | None = None,
) -> dict[str, Any]:
    src_map = reg_res.get("sources_by_id", {}) if reg_res else {}
    work_map = reg_res.get("work_groups", {}).get("source_to_work", {}) if reg_res else {}
    cited_srcs = [src_map[sid] for sid in sids if sid in src_map]

    pri_ids: list[str] = []
    linked_pri_ids: list[str] = []
    sup_ids: list[str] = []
    origins: list[str] = []
    cited_roles: list[str] = []
    has_unverified_cited = bool(unknown_cites)
    canon_works: list[str] = []
    has_safety = "[SAFETY WARNING]" in body

    best_conflict = "UNRESOLVED_DISPUTE" if (rel_path.lower() == "conflicts.md" or "[CONFLICT]" in body) else "NONE"
    if explicit_conflict and explicit_conflict in C.CONFLICT_STATUSES:
        if _CONFLICT_SEVERITY.get(explicit_conflict, 0) > _CONFLICT_SEVERITY.get(best_conflict, 0):
            best_conflict = explicit_conflict

    for sid in sids:
        w = work_map.get(sid, sid)
        if w not in canon_works:
            canon_works.append(w)

    for s in cited_srcs:
        sid = str(s.get("source_id") or "")
        sr = str(s.get("source_role") or "")
        so = str(s.get("source_origin") or "")
        cs = str(s.get("conflict_status") or "NONE")
        asc = str(s.get("authority_scope") or "")
        if so and so not in origins:
            origins.append(so)
        if E.is_valid_primary_source(s):
            cited_roles.append("PRIMARY_USER_MATERIAL")
            if sid not in pri_ids:
                pri_ids.append(sid)
        elif sr.startswith("SUPPLEMENTARY_"):
            cited_roles.append(sr)
            if sid not in sup_ids:
                sup_ids.append(sid)
            for psid in s.get("primary_source_ids") or []:
                if psid not in linked_pri_ids:
                    linked_pri_ids.append(psid)
        else:
            cited_roles.append("UNVERIFIED")
            has_unverified_cited = True
        if _CONFLICT_SEVERITY.get(cs, 0) > _CONFLICT_SEVERITY.get(best_conflict, 0):
            best_conflict = cs
        if E.is_safety_override_source(s) or (asc == "SAFETY_CONSTRAINT" and cs != "NONE"):
            has_safety = True

    clean_body = _strip_non_citation_markdown(body)
    has_supp_tag = "[SUPPLEMENTARY]" in clean_body
    has_pri_tag = "[PRIMARY MATERIAL]" in clean_body
    has_unv_tag = "[UNVERIFIED]" in clean_body
    has_supp_unknown = any(_SUPP_PREFIX_RE.match(u) for u in (unknown_cites or []))

    if "PRIMARY_USER_MATERIAL" in cited_roles and (any(r.startswith("SUPPLEMENTARY_") for r in cited_roles) or has_unverified_cited or has_supp_tag):
        derived_role = "MIXED_PRIMARY_AND_SUPPLEMENTARY"
    elif "PRIMARY_USER_MATERIAL" in cited_roles:
        derived_role = "PRIMARY_USER_MATERIAL"
    elif "SUPPLEMENTARY_OFFICIAL" in cited_roles:
        derived_role = "SUPPLEMENTARY_OFFICIAL"
    elif "SUPPLEMENTARY_ACADEMIC" in cited_roles:
        derived_role = "SUPPLEMENTARY_ACADEMIC"
    elif "SUPPLEMENTARY_COMMUNITY" in cited_roles:
        derived_role = "SUPPLEMENTARY_COMMUNITY"
    elif reg_res is None:
        if has_pri_tag and (has_supp_tag or has_supp_unknown or has_unv_tag or (explicit_role and explicit_role.startswith("SUPPLEMENTARY_"))):
            derived_role = "MIXED_PRIMARY_AND_SUPPLEMENTARY"
        elif has_supp_tag or has_supp_unknown or (explicit_role and explicit_role.startswith("SUPPLEMENTARY_")):
            derived_role = explicit_role if (explicit_role and explicit_role.startswith("SUPPLEMENTARY_")) else "SUPPLEMENTARY_OFFICIAL"
        elif has_unv_tag or unknown_cites or (explicit_role == "UNVERIFIED"):
            derived_role = "UNVERIFIED"
        elif posture == "LOCAL_NOTE":
            derived_role = "PRIMARY_USER_MATERIAL"
        else:
            derived_role = "UNVERIFIED"
    else:
        derived_role = "UNVERIFIED"

    role_warnings: list[str] = list(extra_warnings or [])
    eff_role = derived_role
    if explicit_role and (explicit_role in C.SOURCE_ROLES or explicit_role == "MIXED_PRIMARY_AND_SUPPLEMENTARY"):
        if explicit_role != derived_role:
            if _ROLE_PRIVILEGE.get(explicit_role, 0) > _ROLE_PRIVILEGE.get(derived_role, 0):
                role_warnings.append(
                    f"{rel_path}: conflicting source_role directive '{explicit_role}' ignored; direct citation(s) {sids or ['none']} resolve to '{derived_role}'"
                )
                eff_role = derived_role
            else:
                role_warnings.append(
                    f"{rel_path}: source_role directive '{explicit_role}' downgrades direct citation role '{derived_role}'"
                )
                eff_role = explicit_role

    if has_pri_tag and not pri_ids and reg_res is not None:
        role_warnings.append(
            f"{rel_path}: [PRIMARY MATERIAL] tag lacks a valid primary citation (resolved role '{eff_role}')"
        )

    if origins:
        eff_origin = origins[0] if len(origins) == 1 else "MIXED"
    elif eff_role == "PRIMARY_USER_MATERIAL" and posture == "LOCAL_NOTE":
        eff_origin = "LOCAL_USER_PROVIDED"
    elif eff_role.startswith("SUPPLEMENTARY_"):
        eff_origin = "EXTERNAL_REMOTE"
    else:
        eff_origin = "UNKNOWN"

    return {
        "source_role": eff_role,
        "source_origin": eff_origin,
        "primary_source_ids": pri_ids,
        "linked_primary_source_ids": linked_pri_ids,
        "supplementary_source_ids": sup_ids,
        "conflict_status": best_conflict,
        "has_safety_warning": has_safety,
        "canonical_work_ids": canon_works,
        "role_directive_warning": "; ".join(role_warnings),
    }


def _extract_identifiers(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for m in _IDENT_TOKEN_RE.finditer(text):
        tok = m.group(0)
        low = tok.lower()
        if low not in seen:
            seen.add(low)
            found.append(tok)
    return found


def _extract_source_ids(text: str, valid_ids: set[str] | None = None) -> list[str]:
    clean = _strip_non_citation_markdown(text)
    if valid_ids:
        found = {
            sid
            for sid in valid_ids
            if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(sid)}(?![A-Za-z0-9_-])", clean)
        }
        return sorted(found)
    return sorted(set(_SOURCE_ID_FIND_RE.findall(clean)))


def _classify_chunk_type(
    rel_path: str,
    title: str,
    body: str,
    *,
    default_chunk_type: str | None = None,
) -> tuple[str, bool]:
    m_dir = _CHUNK_TYPE_DIRECTIVE_RE.search(body)
    if m_dir:
        ct = m_dir.group(1).lower()
        if ct in CHUNK_TYPES:
            return ct, ct in ("source_metadata", "citation")

    rel_low = rel_path.lower()
    head_low = C.fold_vietnamese(title)
    if rel_low == "source-registry.json":
        return "source_metadata", True
    if default_chunk_type and default_chunk_type in CHUNK_TYPES:
        return default_chunk_type, default_chunk_type in ("source_metadata", "citation")
    if "project-state" in rel_low or "roadmap" in rel_low or any(k in head_low for k in ("project state", "trang thai du an", "roadmap")):
        return "project_state", False
    if rel_low == "common-errors.md" or any(k in head_low for k in ("troubleshoot", "error", "brownout", "overflow", "bug", "fix", "loi", "khac phuc", "bring-up", "bringup")):
        return "troubleshooting", False
    if rel_low == "formulas.md" or any(k in head_low for k in ("formula", "cong thuc", "equation", "phuong trinh")):
        return "formula", False
    if any(k in head_low for k in ("derivation", "chung minh", "bien doi")):
        return "derivation", False
    if rel_low == "glossary.md" or any(k in head_low for k in ("glossary", "definition", "dinh nghia", "thuat ngu")):
        return "definition", False
    if any(k in head_low for k in ("algorithm", "thuat toan", "pseudocode", "mechanism", "co che")):
        return "algorithm", False
    if rel_low == "conflicts.md" or any(k in head_low for k in ("limitation", "gioi han", "conflict", "mau thuan")):
        return "limitation", False
    if any(k in head_low for k in ("example", "worked", "vi du")):
        return "example", False
    if any(k in head_low for k in ("implementation", "driver", "dma", "api", "firmware", "trien khai", "cau hinh")):
        return "implementation", False
    if any(k in head_low for k in ("citation", "bibtex", "tai lieu tham khao")):
        return "citation", True
    return "concept", False


def _compute_chunk_posture(
    rel_path: str,
    chunk_type: str,
    is_meta: bool,
    body: str,
    source_ids: list[str],
    reg_res: dict[str, Any] | None,
    *,
    reg_present: bool = False,
    reg_valid: bool = True,
    claims_valid: bool | None = None,
) -> str:
    if is_meta or chunk_type in ("source_metadata", "citation"):
        return "METADATA"
    if "[UNVERIFIED]" in body and "[VERIFIED FACT]" not in body and "[DOCUMENTED REQUIREMENT]" not in body:
        return "UNVERIFIED"
    if rel_path.lower() == "conflicts.md":
        return "CONFLICTING"
    if reg_present and (reg_res is None or not reg_valid):
        return "UNVERIFIED"
    if reg_res is None:
        if "[VERIFIED FACT]" in body or "[DOCUMENTED REQUIREMENT]" in body:
            return "UNVERIFIED"
        return "LOCAL_NOTE"
    if not source_ids:
        return "UNVERIFIED"

    elig_map = reg_res.get("eligibility_by_id", {})
    src_map = reg_res.get("sources_by_id", {})
    has_substantive = False
    has_conflicting = False
    has_historical = False
    has_outdated = False
    has_partial = False
    has_ineligible = False
    for sid in source_ids:
        src = src_map.get(sid)
        elig = elig_map.get(sid)
        if not src or not elig:
            has_ineligible = True
            continue
        tier = str(elig.get("tier") or "")
        vstat = str(src.get("verification_status") or "")
        if vstat == "CONFLICTING" or tier == "CONFLICTING_DISPUTED":
            has_conflicting = True
        elif tier == "HISTORICAL_ONLY":
            has_historical = True
        elif vstat == "OUTDATED" or tier == "INELIGIBLE_OUTDATED":
            has_outdated = True
        elif elig.get("substantive_eligible"):
            has_substantive = True
        elif tier in ("ELIGIBLE_ABSTRACT_ONLY", "EXTRACTED_UNREVIEWED"):
            has_partial = True
        else:
            has_ineligible = True
    if has_conflicting:
        return "CONFLICTING"
    if has_historical and not has_substantive and not has_outdated and not has_ineligible and not has_partial:
        return "HISTORICAL_ONLY"
    if (has_outdated or has_historical) and not has_substantive:
        return "STALE"
    if has_substantive and (has_outdated or has_historical or has_partial or has_ineligible):
        return "PARTIALLY_ELIGIBLE"
    if has_substantive:
        return "PARTIALLY_ELIGIBLE" if claims_valid is False else "VERIFIED_ELIGIBLE"
    if has_partial:
        return "PARTIALLY_ELIGIBLE"
    return "UNVERIFIED"


def detect_query_intent(query: str) -> str:
    q_fold = C.fold_vietnamese(query)
    if re.search(r"\b(doi|arxiv|bibtex|citation|cite|trich dan|tai lieu tham khao)\b", q_fold):
        return "CITATION_QUERY"
    if re.search(r"\b(source lookup|tac gia|nguon nao|nguon cua|author|publisher|url)\b", q_fold):
        return "SOURCE_LOOKUP"
    if re.search(r"\b(formula|equation|derive|derivation|cong thuc|phuong trinh|chung minh)\b", q_fold):
        return "FORMULA_QUERY"
    if re.search(r"\b(error|bug|fail|failure|fault|brownout|overflow|ovf|troubleshoot|debug|vi sao|tai sao|loi|khac phuc|sua loi|crash)\b", q_fold):
        return "TROUBLESHOOTING_QUERY"
    if re.search(r"\b(implement|implementation|code|driver|api|config|sdkconfig|dma|psram|gpio|setup|trien khai|cau hinh)\b", q_fold):
        return "IMPLEMENTATION_QUERY"
    if re.search(r"\b(project state|roadmap|trang thai du an|tien do)\b", q_fold):
        return "PROJECT_QUERY"
    return "CONCEPT_QUERY"


_HTML_COMMENT_STRIP_RE = re.compile(r"<!--[\s\S]*?-->")


def _has_non_heading_prose(lines: list[str]) -> bool:
    """Return True when section lines contain real prose beyond comments, blanks, and headings."""
    joined = _HTML_COMMENT_STRIP_RE.sub("", "\n".join(lines))
    for ln in joined.splitlines():
        s = ln.strip()
        if s and not _HEADING_SPLIT_RE.match(s):
            return True
    return False


def _is_directive_line(ln: str) -> bool:
    s = ln.strip()
    return bool(
        _CHUNK_TYPE_DIRECTIVE_RE.fullmatch(s)
        or _SOURCE_ROLE_DIRECTIVE_RE.fullmatch(s)
        or _CONFLICT_STATUS_DIRECTIVE_RE.fullmatch(s)
    )


def _split_section_headers_and_content(sec_lines: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Split section into leading directives/heading, heading line(s), and content body lines."""
    lead_directives: list[str] = []
    heading_lines: list[str] = []
    content_lines: list[str] = []
    seen_heading = False
    for idx, ln in enumerate(sec_lines):
        if not seen_heading:
            if _HEADING_SPLIT_RE.match(ln):
                heading_lines.append(ln)
                seen_heading = True
            elif _is_directive_line(ln):
                lead_directives.append(ln)
            elif not ln.strip():
                continue
            else:
                content_lines.extend(sec_lines[idx:])
                break
        else:
            if not content_lines and (_is_directive_line(ln) or not ln.strip()):
                if _is_directive_line(ln):
                    lead_directives.append(ln)
            else:
                content_lines.append(ln)
    return lead_directives, heading_lines, content_lines


def _split_blocks_with_fences(content_lines: list[str]) -> list[str]:
    blocks: list[str] = []
    cur: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for ln in content_lines:
        stripped = ln.lstrip()
        if fence_char is not None:
            cur.append(ln)
            if re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", stripped):
                fence_char = None
                fence_len = 0
            continue
        m_f = re.match(r"^ {0,3}(`{3,}|~{3,})", ln)
        if m_f:
            fence_char = m_f.group(1)[0]
            fence_len = len(m_f.group(1))
            cur.append(ln)
            continue
        if not ln.strip():
            if cur:
                blocks.append("\n".join(cur).strip())
                cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append("\n".join(cur).strip())
    return [b for b in blocks if b]


def _classify_unit_provenance(
    unit_text: str,
    valid_source_ids: set[str] | None,
    src_map: dict[str, dict[str, Any]],
) -> str:
    stripped = "\n".join(ln for ln in unit_text.splitlines() if not _is_directive_line(ln)).strip()
    clean = _strip_non_citation_markdown(stripped).strip()
    if not clean:
        return "DIRECTIVE_ONLY"
    u_sids = _extract_source_ids(stripped, valid_source_ids)
    u_unknown = _extract_unknown_citation_ids(stripped, valid_source_ids)
    has_pri_tag = "[PRIMARY MATERIAL]" in clean
    has_sup_tag = "[SUPPLEMENTARY]" in clean

    if not src_map:
        has_sup_unk = any(_SUPP_PREFIX_RE.match(u) for u in u_unknown)
        if (has_pri_tag and (has_sup_tag or has_sup_unk)) or ("[UNVERIFIED]" in clean):
            return "MIXED_UNCERTAIN"
        if has_sup_tag or has_sup_unk:
            return "SUPPLEMENTARY"
        if has_pri_tag:
            return "PRIMARY"
        return "UNATTRIBUTED"

    has_pri_cite = any(sid in src_map and E.is_valid_primary_source(src_map[sid]) for sid in u_sids)
    has_sup_cite = any(sid in src_map and str(src_map[sid].get("source_role") or "").startswith("SUPPLEMENTARY_") for sid in u_sids)
    has_unv_cite = bool(u_unknown) or any(
        (sid not in src_map)
        or (not E.is_valid_primary_source(src_map[sid]) and not str(src_map[sid].get("source_role") or "").startswith("SUPPLEMENTARY_"))
        for sid in u_sids
    )

    if (has_pri_cite and (has_sup_cite or has_unv_cite or has_sup_tag)) or (has_pri_tag and has_sup_tag) or has_unv_cite:
        return "MIXED_UNCERTAIN"
    if has_pri_cite and not has_sup_cite and not has_unv_cite and not has_sup_tag:
        return "PRIMARY"
    if has_sup_cite and not has_pri_cite and not has_unv_cite:
        return "SUPPLEMENTARY"
    if not u_sids and not has_pri_tag and not has_sup_tag:
        return "UNATTRIBUTED"
    return "MIXED_UNCERTAIN"


def _partition_mixed_section(
    sec_lines: list[str],
    *,
    valid_source_ids: set[str] | None,
    reg_res: dict[str, Any] | None,
    sec_role: str | None,
) -> tuple[str, list[tuple[str, str, str | None, list[str]]]]:
    """Attempt clean provenance separation of a markdown section.

    Returns (status, [(sub_suffix, sub_body, effective_explicit_role, extra_warnings), ...]).
    """
    lead_dirs, heading_lines, content_lines = _split_section_headers_and_content(sec_lines)
    full_body = "\n".join(sec_lines).strip()
    clean_full = _strip_non_citation_markdown(full_body)
    src_map = reg_res.get("sources_by_id", {}) if reg_res else {}
    body_sids = _extract_source_ids(full_body, valid_source_ids)
    body_unknown = _extract_unknown_citation_ids(full_body, valid_source_ids)

    if reg_res is None:
        has_any_pri = "[PRIMARY MATERIAL]" in clean_full
        has_any_sup = (
            "[SUPPLEMENTARY]" in clean_full
            or any(_SUPP_PREFIX_RE.match(u) for u in body_unknown)
            or bool(sec_role and sec_role.startswith("SUPPLEMENTARY_"))
        )
    else:
        has_any_pri = any(sid in src_map and E.is_valid_primary_source(src_map[sid]) for sid in body_sids) or ("[PRIMARY MATERIAL]" in clean_full)
        has_any_sup = (
            any(sid in src_map and not E.is_valid_primary_source(src_map[sid]) for sid in body_sids)
            or ("[SUPPLEMENTARY]" in clean_full)
            or bool(body_unknown)
        )
    if not (has_any_pri and has_any_sup):
        return "PURE", [("", full_body, sec_role, [])]

    blocks = _split_blocks_with_fences(content_lines)
    pri_units: list[str] = []
    sup_units: list[str] = []
    uncertain_units: list[str] = []
    unattributed_units: list[str] = []

    for blk in blocks:
        kind = _classify_unit_provenance(blk, valid_source_ids, src_map)
        if kind == "DIRECTIVE_ONLY":
            continue
        if kind == "PRIMARY":
            pri_units.append(blk)
        elif kind == "SUPPLEMENTARY":
            sup_units.append(blk)
        elif kind == "MIXED_UNCERTAIN":
            lines_blk = blk.splitlines()
            is_fenced = lines_blk and re.match(r"^ {0,3}(`{3,}|~{3,})", lines_blk[0])
            if len(lines_blk) > 1 and not is_fenced:
                for sub_ln in lines_blk:
                    sub_s = sub_ln.strip()
                    if not sub_s or _is_directive_line(sub_s):
                        continue
                    sub_kind = _classify_unit_provenance(sub_s, valid_source_ids, src_map)
                    if sub_kind == "PRIMARY":
                        pri_units.append(sub_s)
                    elif sub_kind == "SUPPLEMENTARY":
                        sup_units.append(sub_s)
                    elif sub_kind == "UNATTRIBUTED":
                        unattributed_units.append(sub_s)
                    else:
                        uncertain_units.append(sub_s)
            else:
                uncertain_units.append(blk)
        else:
            unattributed_units.append(blk)

    if pri_units and sup_units and not uncertain_units and not unattributed_units:
        kept_dirs = [d for d in lead_dirs if not _SOURCE_ROLE_DIRECTIVE_RE.fullmatch(d.strip())]
        header_block = "\n".join(kept_dirs + heading_lines).strip()
        pri_body = ((header_block + "\n") if header_block else "") + "\n\n".join(pri_units)
        sup_body = ((header_block + "\n") if header_block else "") + "\n\n".join(sup_units)
        sup_warn: list[str] = []
        if sec_role == "PRIMARY_USER_MATERIAL":
            sup_warn.append("section-level PRIMARY_USER_MATERIAL directive withheld from separated supplementary sub-chunk")
        return "SEPARATED", [
            ("primary", pri_body.strip(), sec_role, []),
            ("supplementary", sup_body.strip(), None, sup_warn),
        ]

    if not pri_units and sup_units and not uncertain_units and not unattributed_units:
        return "PURE", [("", full_body, sec_role, [])]

    return "UNCERTAIN_MIXED", [("", full_body, sec_role, [])]


def _chunk_markdown(
    rel_path: str,
    text: str,
    *,
    valid_source_ids: set[str] | None,
    reg_res: dict[str, Any] | None,
    reg_present: bool = False,
    reg_valid: bool = True,
    claims_valid: bool | None = None,
) -> list[dict[str, Any]]:
    norm = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = norm.split("\n")
    raw_sections: list[tuple[int, str, list[str]]] = []
    preamble_lines: list[str] = []
    cur_has_heading = False
    cur_level = 1
    cur_title = Path(rel_path).stem
    cur_lines: list[str] = []

    for ln in lines:
        m = _HEADING_SPLIT_RE.match(ln)
        if m:
            if not cur_has_heading:
                preamble_lines = list(cur_lines)
                cur_has_heading = True
                cur_level = len(m.group(1))
                cur_title = m.group(2).strip()
                cur_lines = [ln]
            else:
                carry_reversed: list[str] = []
                while cur_lines and (not cur_lines[-1].strip() or _is_directive_line(cur_lines[-1])):
                    carry_reversed.append(cur_lines.pop())
                carry_lines = list(reversed(carry_reversed))
                if cur_lines:
                    raw_sections.append((cur_level, cur_title, cur_lines))
                cur_level = len(m.group(1))
                cur_title = m.group(2).strip()
                cur_lines = [x for x in carry_lines if x.strip()] + [ln]
        else:
            cur_lines.append(ln)
    if not cur_has_heading:
        if cur_lines:
            raw_sections.append((cur_level, cur_title, cur_lines))
    elif cur_lines:
        raw_sections.append((cur_level, cur_title, cur_lines))

    # Extract file-level directive & redacted H1 context from preamble or heading-only H1 only (never from inside prose)
    file_default_ctype: str | None = None
    file_default_role: str | None = None
    file_default_conflict: str | None = None
    file_h1_title: str = ""
    if preamble_lines:
        joined_pre = "\n".join(preamble_lines)
        m_top = _CHUNK_TYPE_DIRECTIVE_RE.search(joined_pre)
        if m_top and m_top.group(1).lower() in CHUNK_TYPES:
            file_default_ctype = m_top.group(1).lower()
        m_sr = _SOURCE_ROLE_DIRECTIVE_RE.search(joined_pre)
        if m_sr:
            file_default_role = m_sr.group(1).upper()
        m_cs = _CONFLICT_STATUS_DIRECTIVE_RE.search(joined_pre)
        if m_cs:
            file_default_conflict = m_cs.group(1).upper()
    for lvl, title, sec_lines in raw_sections:
        if lvl == 1 and not file_h1_title and sec_lines and _HEADING_SPLIT_RE.match(sec_lines[0]):
            file_h1_title = C.redact_sensitive_text(title)
        if lvl == 1 and not _has_non_heading_prose(sec_lines):
            joined_sec = "\n".join(sec_lines)
            if file_default_ctype is None:
                m_top = _CHUNK_TYPE_DIRECTIVE_RE.search(joined_sec)
                if m_top and m_top.group(1).lower() in CHUNK_TYPES:
                    file_default_ctype = m_top.group(1).lower()
            if file_default_role is None:
                m_sr = _SOURCE_ROLE_DIRECTIVE_RE.search(joined_sec)
                if m_sr:
                    file_default_role = m_sr.group(1).upper()
            if file_default_conflict is None:
                m_cs = _CONFLICT_STATUS_DIRECTIVE_RE.search(joined_sec)
                if m_cs:
                    file_default_conflict = m_cs.group(1).upper()
        if lvl >= 2 or _has_non_heading_prose(sec_lines):
            break

    has_prose_sections = any(_has_non_heading_prose(sec_lines) for _, _, sec_lines in raw_sections)
    chunks: list[dict[str, Any]] = []
    seq = 0
    for lvl, cur_title, sec_lines in raw_sections:
        if has_prose_sections and not _has_non_heading_prose(sec_lines):
            # Capture top-level redacted H1 title for downstream sections without emitting an UNVERIFIED stub
            if lvl == 1:
                file_h1_title = C.redact_sensitive_text(cur_title)
            continue
        body = "\n".join(sec_lines).strip()
        if not body:
            continue
        seq += 1
        title_red = C.redact_sensitive_text(cur_title)
        body_red_full = C.redact_sensitive_text(body)
        ctype, is_meta = _classify_chunk_type(
            rel_path,
            title_red,
            body_red_full,
            default_chunk_type=file_default_ctype,
        )
        m_sec_sr = _SOURCE_ROLE_DIRECTIVE_RE.search(body_red_full)
        sec_role = m_sec_sr.group(1).upper() if m_sec_sr else file_default_role
        m_sec_cs = _CONFLICT_STATUS_DIRECTIVE_RE.search(body_red_full)
        sec_conflict = m_sec_cs.group(1).upper() if m_sec_cs else file_default_conflict

        part_status, part_items = _partition_mixed_section(
            sec_lines,
            valid_source_ids=valid_source_ids,
            reg_res=reg_res,
            sec_role=sec_role,
        )
        for sub_suffix, sub_body_raw, sub_explicit_role, sub_extra_warns in part_items:
            body_red = C.redact_sensitive_text(sub_body_raw)
            id_key = f"{rel_path}::{seq}::{title_red}::{sub_suffix}" if sub_suffix else f"{rel_path}::{seq}::{title_red}"
            chunk_id = C.sha256_bytes(id_key.encode("utf-8"))[:12]
            sids = _extract_source_ids(body_red, valid_source_ids)
            unknown_cites = _extract_unknown_citation_ids(body_red, valid_source_ids)
            posture = _compute_chunk_posture(
                rel_path,
                ctype,
                is_meta,
                body_red,
                sids,
                reg_res,
                reg_present=reg_present,
                reg_valid=reg_valid,
                claims_valid=claims_valid,
            )
            auth = _resolve_chunk_authority(
                rel_path,
                body_red,
                sids,
                posture,
                reg_res,
                explicit_role=sub_explicit_role,
                explicit_conflict=sec_conflict,
                extra_warnings=sub_extra_warns,
                unknown_cites=unknown_cites,
            )
            if part_status == "SEPARATED":
                prov_status = "SEPARATED_PRIMARY" if sub_suffix == "primary" else "SEPARATED_SUPPLEMENTARY"
            elif part_status == "UNCERTAIN_MIXED":
                prov_status = "UNCERTAIN_MIXED"
                if auth["source_role"] == "PRIMARY_USER_MATERIAL":
                    auth["source_role"] = "MIXED_PRIMARY_AND_SUPPLEMENTARY"
            else:
                prov_status = "PURE"
            h1_prefix = (file_h1_title + "\n") if (file_h1_title and file_h1_title != title_red) else ""
            full_searchable = h1_prefix + title_red + "\n" + body_red
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "rel_path": rel_path,
                    "section_title": title_red,
                    "chunk_type": ctype,
                    "is_metadata_only": is_meta,
                    "evidence_posture": posture,
                    "provenance_status": prov_status,
                    **auth,
                    "body": body_red,
                    "body_ascii": C.fold_vietnamese(full_searchable),
                    "identifiers": " ".join(_extract_identifiers(full_searchable)),
                    "epistemic_tags": _extract_tags(body_red),
                    "source_ids": sids,
                    "content_sha256": C.sha256_bytes(body_red.encode("utf-8")),
                }
            )
    return chunks


def _collect_kb_chunks(kb_dir: Path, project_root: Path) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    reg_present = os.path.lexists(kb_dir / "source-registry.json")
    reg_res, claims_res, load_errs = E.load_registry_and_claims(kb_dir, project_root=project_root)
    reg_valid = bool(reg_res is not None and reg_res.get("valid", False) and not load_errs)
    claims_valid = None if claims_res is None else bool(claims_res.get("valid", False))
    valid_sids = set(reg_res["sources_by_id"].keys()) if reg_res is not None else None
    chunks: list[dict[str, Any]] = []

    for cur_root, dirnames, filenames in os.walk(kb_dir, topdown=True, followlinks=False):
        wr = Path(cur_root)
        dirnames[:] = sorted(
            d for d in dirnames if d not in C.KB_RUNTIME_DIRS and not C.is_reparse_point(wr / d)
        )
        for fn in sorted(filenames):
            fp = wr / fn
            if C.is_reparse_point(fp) or C.is_sensitive_filename(fn):
                continue
            rel = fp.relative_to(kb_dir).as_posix()
            if wr == kb_dir and (fn.lower() in _SKIP_MD_NAMES or fn in C.KB_RUNTIME_FILES):
                continue
            if fp.suffix.lower() == ".md":
                chunks.extend(
                    _chunk_markdown(
                        rel,
                        fp.read_text(encoding="utf-8", errors="replace"),
                        valid_source_ids=valid_sids,
                        reg_res=reg_res,
                        reg_present=reg_present,
                        reg_valid=reg_valid,
                        claims_valid=claims_valid,
                    )
                )
            elif fn == "source-registry.json":
                src_iter: list[dict[str, Any]] = []
                reg_ver_str = str(reg_res.get("schema_version") or "2.0.0") if reg_res else "2.0.0"
                if reg_res is not None:
                    src_map_norm = reg_res.get("sources_by_id", {})
                    src_iter = [src_map_norm[sid] for sid in sorted(src_map_norm)]
                else:
                    try:
                        reg = json.loads(fp.read_text(encoding="utf-8"))
                        reg_ver_str = str(reg.get("schema_version") or "2.0.0")
                        src_iter = [
                            E.normalize_source_record(s, reg_ver_str)
                            for s in reg.get("sources", [])
                            if isinstance(s, dict)
                        ]
                    except (OSError, json.JSONDecodeError):
                        src_iter = []
                work_map_norm = reg_res.get("work_groups", {}).get("source_to_work", {}) if reg_res else {}
                for ns in src_iter:
                    sid = C.redact_sensitive_text(str(ns.get("source_id", "SRC")))
                    srole = str(ns.get("source_role") or "UNVERIFIED")
                    if srole == "PRIMARY_USER_MATERIAL" and not E.is_valid_primary_source(ns):
                        srole = "UNVERIFIED"
                    sorig = str(ns.get("source_origin") or "UNKNOWN")
                    cstat = str(ns.get("conflict_status") or "NONE")
                    pri_ids_m = [sid] if E.is_valid_primary_source(ns) else []
                    linked_pri_ids_m = list(ns.get("primary_source_ids") or []) if srole.startswith("SUPPLEMENTARY_") else []
                    sup_ids_m = [sid] if srole.startswith("SUPPLEMENTARY_") else []
                    cwork = [work_map_norm.get(sid, str(ns.get("canonical_work_id") or sid))]
                    has_safe_m = E.is_safety_override_source(ns) or (ns.get("authority_scope") == "SAFETY_CONSTRAINT" and cstat != "NONE")
                    raw_body = (
                        f"{sid}: {ns.get('title', '')}\n"
                        f"Role: {srole} | Origin: {sorig} | Conflict: {cstat}\n"
                        f"Type: {ns.get('source_type', '')} | Status: {ns.get('verification_status', '')} | "
                        f"Extraction: {ns.get('extraction_status', '')} | Semantic: {ns.get('semantic_review_status', '')}\n"
                        f"Author/Publisher: {ns.get('author', '')} / {ns.get('publisher', '')} | Version: {ns.get('version', '')}\n"
                        f"Topics: {', '.join(str(t) for t in ns.get('relevant_topics', []))}\n"
                        f"URL/DOI: {ns.get('url', '')} {ns.get('doi', '')}\n"
                        f"Evidence: {ns.get('evidence_location', '')}\n"
                        f"Limitations: {ns.get('limitations', '')}"
                    ).strip()
                    body_red = C.redact_sensitive_text(raw_body)
                    chunk_id = C.sha256_bytes(f"source-registry::{sid}".encode("utf-8"))[:12]
                    chunks.append(
                        {
                            "chunk_id": chunk_id,
                            "rel_path": rel,
                            "section_title": f"Source {sid}",
                            "chunk_type": "source_metadata",
                            "is_metadata_only": True,
                            "evidence_posture": "METADATA",
                            "provenance_status": "PURE",
                            "source_role": srole,
                            "source_origin": sorig,
                            "primary_source_ids": pri_ids_m,
                            "linked_primary_source_ids": linked_pri_ids_m,
                            "supplementary_source_ids": sup_ids_m,
                            "conflict_status": cstat,
                            "has_safety_warning": has_safe_m,
                            "canonical_work_ids": cwork,
                            "role_directive_warning": "",
                            "body": body_red,
                            "body_ascii": C.fold_vietnamese(body_red),
                            "identifiers": " ".join(_extract_identifiers(body_red) + [sid]),
                            "epistemic_tags": [],
                            "source_ids": [sid],
                            "content_sha256": C.sha256_bytes(body_red.encode("utf-8")),
                        }
                    )
    chunks.sort(key=lambda c: (c["rel_path"], c["chunk_id"]))
    return chunks, reg_res


def checkpoint_sqlite_if_exists(db_path: Path, project_root: Path | None = None) -> None:
    if not os.path.lexists(db_path):
        return
    if project_root is not None:
        C.safe_resolve_within(project_root, db_path, allow_missing=False, refuse_hardlink=True)
    elif C.is_reparse_point(db_path):
        raise ValueError("ReparsePoint SQLite DB refused")
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        mode = conn.execute("PRAGMA journal_mode").fetchone()
        if mode and str(mode[0]).lower() == "wal":
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if not row or row[0] != 0 or row[1] != row[2]:
                raise RuntimeError(f"WAL checkpoint incomplete/busy: {row}")
            new_mode = conn.execute("PRAGMA journal_mode=DELETE").fetchone()
            if new_mode and str(new_mode[0]).lower() != "delete":
                raise RuntimeError(f"Failed to leave WAL mode: {new_mode}")
        conn.commit()
    finally:
        conn.close()


def backup_sqlite_safe(src_db: Path, dst_db: Path, project_root: Path) -> None:
    C.safe_resolve_within(project_root, src_db, allow_missing=False, refuse_hardlink=True)
    C.safe_resolve_within(project_root, dst_db, allow_missing=True, refuse_hardlink=True)
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst_db.with_suffix(dst_db.suffix + ".tmp")
    C.safe_resolve_within(project_root, tmp_dst, allow_missing=True, refuse_hardlink=True)
    if tmp_dst.exists():
        tmp_dst.unlink()
    src_conn = sqlite3.connect(str(src_db), timeout=5.0)
    dst_conn = sqlite3.connect(str(tmp_dst), timeout=5.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.execute("PRAGMA journal_mode=DELETE")
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()
    os.replace(tmp_dst, dst_db)


def _remove_stale_sqlite(project_root: Path, kb_dir: Path) -> None:
    for fn in ("kb.sqlite", "kb.sqlite-wal", "kb.sqlite-shm"):
        cand = kb_dir / fn
        if os.path.lexists(cand):
            C.safe_resolve_within(project_root, cand, allow_missing=False, refuse_hardlink=True)
            cand.unlink()


def _build_sqlite(
    project_root: Path,
    db_path: Path,
    chunks: list[dict[str, Any]],
    index_gen_id: str,
    *,
    local_foundation_present: bool = False,
    index_json_sha256: str = "",
    indexed_source_hashes: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    C.safe_resolve_within(project_root, db_path, allow_missing=True, refuse_hardlink=True)
    tmp_db = db_path.parent / f".kb.sqlite.{uuid.uuid4().hex[:8]}.tmp"
    C.safe_resolve_within(project_root, tmp_db, allow_missing=True, refuse_hardlink=True)
    if tmp_db.exists():
        tmp_db.unlink()
    conn = sqlite3.connect(str(tmp_db))
    try:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.executescript(
            """
            CREATE TABLE kb_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chunk_id TEXT UNIQUE NOT NULL,
                rel_path TEXT NOT NULL,
                section_title TEXT NOT NULL,
                chunk_type TEXT NOT NULL,
                is_metadata_only INTEGER NOT NULL,
                evidence_posture TEXT NOT NULL,
                body TEXT NOT NULL,
                body_ascii TEXT NOT NULL,
                identifiers TEXT NOT NULL,
                epistemic_tags TEXT NOT NULL,
                source_ids TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                source_role TEXT NOT NULL,
                source_origin TEXT NOT NULL,
                primary_source_ids TEXT NOT NULL,
                linked_primary_source_ids TEXT NOT NULL,
                supplementary_source_ids TEXT NOT NULL,
                conflict_status TEXT NOT NULL,
                has_safety_warning INTEGER NOT NULL,
                canonical_work_ids TEXT NOT NULL,
                provenance_status TEXT NOT NULL,
                role_directive_warning TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE chunks_fts USING fts5(
                section_title,
                body,
                body_ascii,
                identifiers,
                content='chunks',
                content_rowid='id',
                tokenize='unicode61'
            );
            CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN
                INSERT INTO chunks_fts(rowid, section_title, body, body_ascii, identifiers)
                VALUES (new.id, new.section_title, new.body, new.body_ascii, new.identifiers);
            END;
            CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN
                INSERT INTO chunks_fts(chunks_fts, rowid, section_title, body, body_ascii, identifiers)
                VALUES('delete', old.id, old.section_title, old.body, old.body_ascii, old.identifiers);
            END;
            CREATE TRIGGER chunks_au AFTER UPDATE ON chunks BEGIN
                INSERT INTO chunks_fts(chunks_fts, rowid, section_title, body, body_ascii, identifiers)
                VALUES('delete', old.id, old.section_title, old.body, old.body_ascii, old.identifiers);
                INSERT INTO chunks_fts(rowid, section_title, body, body_ascii, identifiers)
                VALUES (new.id, new.section_title, new.body, new.body_ascii, new.identifiers);
            END;
            """
        )
        with conn:
            conn.execute("INSERT INTO kb_meta(key, value) VALUES ('index_generation_id', ?)", (index_gen_id,))
            conn.execute("INSERT INTO kb_meta(key, value) VALUES ('index_schema_version', ?)", (INDEX_SCHEMA_VERSION,))
            conn.execute(
                "INSERT INTO kb_meta(key, value) VALUES ('local_foundation_present', ?)",
                ("1" if local_foundation_present else "0",),
            )
            if index_json_sha256:
                conn.execute("INSERT INTO kb_meta(key, value) VALUES ('index_json_sha256', ?)", (index_json_sha256,))
            if indexed_source_hashes is not None:
                conn.execute(
                    "INSERT INTO kb_meta(key, value) VALUES ('indexed_source_hashes', ?)",
                    (json.dumps(indexed_source_hashes, ensure_ascii=False, sort_keys=True),),
                )
            conn.executemany(
                """
                INSERT INTO chunks(
                    chunk_id, rel_path, section_title, chunk_type, is_metadata_only, evidence_posture,
                    body, body_ascii, identifiers, epistemic_tags, source_ids, content_sha256,
                    source_role, source_origin, primary_source_ids, linked_primary_source_ids,
                    supplementary_source_ids, conflict_status, has_safety_warning, canonical_work_ids,
                    provenance_status, role_directive_warning
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c["chunk_id"],
                        c["rel_path"],
                        c["section_title"],
                        c["chunk_type"],
                        1 if c["is_metadata_only"] else 0,
                        c["evidence_posture"],
                        c["body"],
                        c["body_ascii"],
                        c["identifiers"],
                        json.dumps(c["epistemic_tags"], ensure_ascii=False),
                        json.dumps(c["source_ids"], ensure_ascii=False),
                        c["content_sha256"],
                        c.get("source_role", "UNVERIFIED"),
                        c.get("source_origin", "UNKNOWN"),
                        json.dumps(c.get("primary_source_ids", []), ensure_ascii=False),
                        json.dumps(c.get("linked_primary_source_ids", []), ensure_ascii=False),
                        json.dumps(c.get("supplementary_source_ids", []), ensure_ascii=False),
                        c.get("conflict_status", "NONE"),
                        1 if c.get("has_safety_warning") else 0,
                        json.dumps(c.get("canonical_work_ids", []), ensure_ascii=False),
                        c.get("provenance_status", "PURE"),
                        c.get("role_directive_warning", ""),
                    )
                    for c in chunks
                ],
            )
            conn.execute("INSERT INTO chunks_fts(chunks_fts, rank) VALUES('integrity-check', 1)")
        c_cnt = int(conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
    except Exception:
        conn.close()
        if tmp_db.exists():
            tmp_db.unlink()
        raise
    else:
        conn.close()
    os.replace(tmp_db, db_path)
    return {"sqlite_chunks": c_cnt, "fts_integrity": "OK"}


def _render_index_md(chunks: list[dict[str, Any]], backend: str, existing_md: str) -> str:
    notes_match = _USER_NOTES_RE.search(existing_md) if existing_md else None
    user_notes = notes_match.group(1) if notes_match else (
        "<!-- USER-NOTES:START -->\n## User Notes (Preserved Across Rebuilds)\n\n"
        "Add manual notes here.\n<!-- USER-NOTES:END -->"
    )
    maps_match = _DOMAIN_MAPS_RE.search(existing_md) if existing_md else None
    domain_maps = maps_match.group(1) if maps_match else ""

    by_file: dict[str, list[dict[str, Any]]] = {}
    for c in chunks:
        by_file.setdefault(c["rel_path"], []).append(c)

    lines = [
        "# Domain Knowledge Index",
        "",
        f"- **Updated (UTC):** `{C.utc_now_iso()}`",
        f"- **Index Schema:** `{INDEX_SCHEMA_VERSION}` | **Retrieval Backend:** `{backend}`",
        f"- **Indexed Chunks:** `{len(chunks)}` across `{len(by_file)}` file(s)",
        "",
        "## Indexed Sections",
        "",
        "| File | Chunks | Types | Source Roles | Source IDs | Epistemic Tags |",
        "|---|---:|---|---|---|---|",
    ]
    for rel in sorted(by_file):
        items = by_file[rel]
        ctypes = sorted({it["chunk_type"] for it in items})
        roles = sorted({it.get("source_role", "UNVERIFIED") for it in items})
        sids = sorted({s for it in items for s in it["source_ids"]})
        tags = sorted({t for it in items for t in it["epistemic_tags"]})
        lines.append(f"| `{rel}` | {len(items)} | {', '.join(ctypes)} | {', '.join(roles)} | {', '.join(sids) or '—'} | {', '.join(tags) or '—'} |")
    if domain_maps:
        lines.extend(["", domain_maps])
    lines.extend(
        [
            "",
            "## Retrieval Commands",
            "",
            "```text",
            'python -B ./scripts/build_knowledge_index.py search --project-root . --query "<term>" --limit 5 --format compact',
            'python -B ./scripts/build_knowledge_index.py fetch --project-root . --chunk-id "<id>" --format compact',
            "```",
            "",
            user_notes,
            "",
        ]
    )
    return "\n".join(lines)


def _index_lock(kb_dir: Path, project_root: Path):
    from contextlib import contextmanager
    import time

    @contextmanager
    def _mgr():
        lock_p = C.safe_resolve_within(project_root, kb_dir / ".index.lock", allow_missing=True, refuse_hardlink=True)
        fd: int | None = None
        acquired = False
        try:
            for attempt in range(25):
                try:
                    fd = os.open(str(lock_p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    acquired = True
                    break
                except FileExistsError:
                    if attempt in (0, 10) and C.try_reclaim_stale_pid_lock(lock_p):
                        continue
                    time.sleep(0.05)
            if not acquired or fd is None:
                raise RuntimeError("Concurrent index build lock held (.domain-kb/.index.lock)")
            payload = json.dumps({"pid": os.getpid(), "created_utc": C.utc_now_iso()}) + "\n"
            os.write(fd, payload.encode("utf-8"))
            os.close(fd)
            fd = None
            yield
        finally:
            if fd is not None:
                os.close(fd)
            if acquired and lock_p.exists():
                try:
                    lock_p.unlink()
                except OSError:
                    pass

    return _mgr()


def build_index(
    project_root: Path,
    kb_rel: str = ".domain-kb",
    *,
    force_fallback: bool = False,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=True, allow_subdirs=False)
    kb_dir.mkdir(parents=True, exist_ok=True)
    with _index_lock(kb_dir, project_root):
        chunks, reg_res = _collect_kb_chunks(kb_dir, project_root)
        fts_ok = fts5_available()
        use_fts5 = (not force_fallback) and fts_ok
        backend = "sqlite-fts5" if use_fts5 else "json-fallback"
        index_gen_id = uuid.uuid4().hex[:16]
        local_foundation_present = bool(
            (reg_res and any(E.is_valid_primary_source(s) for s in reg_res["sources_by_id"].values()))
            or any(c.get("source_role") == "PRIMARY_USER_MATERIAL" for c in chunks)
        )
        build_warnings = sorted({str(c.get("role_directive_warning") or "") for c in chunks if str(c.get("role_directive_warning") or "").strip()})
        indexed_source_hashes: dict[str, dict[str, Any]] = {}
        if reg_res is not None:
            elig_map = reg_res.get("eligibility_by_id", {})
            for sid, src in sorted(reg_res["sources_by_id"].items()):
                elig = elig_map.get(sid) or {}
                indexed_source_hashes[str(sid)] = {
                    "content_hash": str(src.get("content_hash") or "").strip().lower(),
                    "local_path": str(src.get("local_path") or "").strip(),
                    "verification_status": str(src.get("verification_status") or ""),
                    "publication_stage": str(src.get("publication_stage") or "PUBLISHED").upper(),
                    "semantic_review_status": str(src.get("semantic_review_status") or ""),
                    "historical_use_only": bool(src.get("historical_use_only", False)),
                    "eligibility_tier": str(elig.get("tier") or ""),
                    "substantive_eligible": bool(elig.get("substantive_eligible", False)),
                    "effective_depth": str(elig.get("effective_depth") or ""),
                }
        index_payload = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "index_generation_id": index_gen_id,
            "updated_utc": C.utc_now_iso(),
            "backend": backend,
            "fts5_available": fts_ok,
            "local_foundation_present": local_foundation_present,
            "warning_count": len(build_warnings),
            "warnings": build_warnings,
            "chunk_count": len(chunks),
            "indexed_source_hashes": indexed_source_hashes,
            "chunks": chunks,
        }
        idx_bytes = (json.dumps(index_payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        idx_sha = C.sha256_bytes(idx_bytes)
        C.atomic_write_bytes(kb_dir / "index.json", idx_bytes, project_root=project_root)

        db_path = kb_dir / "kb.sqlite"
        sqlite_stats: dict[str, Any] = {}
        if use_fts5:
            sqlite_stats = _build_sqlite(
                project_root,
                db_path,
                chunks,
                index_gen_id,
                local_foundation_present=local_foundation_present,
                index_json_sha256=idx_sha,
                indexed_source_hashes=indexed_source_hashes,
            )
        else:
            _remove_stale_sqlite(project_root, kb_dir)

        idx_md_path = kb_dir / "index.md"
        existing_md = idx_md_path.read_text(encoding="utf-8", errors="replace") if idx_md_path.is_file() else ""
        C.atomic_write_text(idx_md_path, _render_index_md(chunks, backend, existing_md), project_root=project_root)

        return {
            "status": "OK",
            "schema_version": INDEX_SCHEMA_VERSION,
            "backend": backend,
            "index_generation_id": index_gen_id,
            "chunk_count": len(chunks),
            "warning_count": len(build_warnings),
            "warnings": build_warnings,
            "kb_dir": C.normalize_rel_posix(kb_dir, project_root),
            **sqlite_stats,
        }


def _make_snippet(text: str, query: str, max_len: int = 180) -> str:
    flat = " ".join(text.split())
    if len(flat) <= max_len:
        return flat
    q_low = C.fold_vietnamese(query)
    f_low = C.fold_vietnamese(flat)
    pos = f_low.find(q_low) if q_low else -1
    if pos == -1:
        toks = [t for t in _WORD_RE.findall(q_low) if len(t) >= 2]
        for t in toks:
            pos = f_low.find(t)
            if pos != -1:
                break
    if pos == -1:
        return flat[: max_len - 3] + "..."
    start = max(0, pos - 40)
    end = min(len(flat), start + max_len)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(flat) else ""
    return f"{prefix}{flat[start:end]}{suffix}"


def _has_special_ident(query_tok: str) -> bool:
    clean = query_tok.strip("\"'")
    return any(ch in clean for ch in ("-", "+", ":", "/", ".", "_", "#"))


def _exact_ident_match(text: str, ident: str) -> bool:
    pat = re.compile(r"(?<![A-Za-z0-9_+:#/-])" + re.escape(ident) + r"(?![A-Za-z0-9_+:#/-])", re.I)
    return bool(pat.search(text))


def _escape_fts5_terms(tokens: list[str], *, use_or: bool = False) -> str:
    sep = " OR " if use_or else " "
    return sep.join(f'"{t}"' for t in tokens if t)


def _json_or_list(val: Any) -> list[str]:
    if isinstance(val, str):
        try:
            loaded = json.loads(val)
            return list(loaded) if isinstance(loaded, list) else []
        except json.JSONDecodeError:
            return []
    return list(val) if isinstance(val, list) else []


def _row_to_candidate(item: Any, q: str, *, match_mode: str, lexical_score: float) -> dict[str, Any]:
    body = item["body"]
    keys = item.keys() if hasattr(item, "keys") else item
    srole = item["source_role"] if "source_role" in keys else "UNVERIFIED"
    sorig = item["source_origin"] if "source_origin" in keys else "UNKNOWN"
    pri_ids = _json_or_list(item["primary_source_ids"]) if "primary_source_ids" in keys else []
    linked_pri_ids = _json_or_list(item["linked_primary_source_ids"]) if "linked_primary_source_ids" in keys else []
    sup_ids = _json_or_list(item["supplementary_source_ids"]) if "supplementary_source_ids" in keys else []
    cstat = item["conflict_status"] if "conflict_status" in keys else "NONE"
    hsafe = bool(item["has_safety_warning"]) if "has_safety_warning" in keys else False
    cworks = _json_or_list(item["canonical_work_ids"]) if "canonical_work_ids" in keys else []
    prov_st = item["provenance_status"] if "provenance_status" in keys else ""
    role_warn = item["role_directive_warning"] if "role_directive_warning" in keys else ""
    return {
        "chunk_id": item["chunk_id"],
        "rel_path": item["rel_path"],
        "section_title": item["section_title"],
        "chunk_type": item["chunk_type"],
        "is_metadata_only": bool(item["is_metadata_only"]),
        "evidence_posture": item["evidence_posture"],
        "provenance_status": prov_st,
        "source_role": srole,
        "source_origin": sorig,
        "primary_source_ids": pri_ids,
        "linked_primary_source_ids": linked_pri_ids,
        "supplementary_source_ids": sup_ids,
        "conflict_status": cstat,
        "has_safety_warning": hsafe,
        "canonical_work_ids": cworks,
        "role_directive_warning": role_warn,
        "snippet": _make_snippet(body, q),
        "_body": body,
        "lexical_score": lexical_score,
        "score": lexical_score,
        "match_mode": match_mode,
        "source_ids": _json_or_list(item["source_ids"]),
        "epistemic_tags": _json_or_list(item["epistemic_tags"]),
        "content_sha256": item["content_sha256"],
    }


def _match_special_token_items(
    items: list[Any],
    *,
    special_tokens: list[str],
    core_plain: list[str],
    q: str,
    scope: str = "local_first",
    reg_res: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Shared special-identifier matcher with scope-aware AND->OR core_plain fallback (R1-09)."""
    exact_hits: list[dict[str, Any]] = []
    or_hits: list[dict[str, Any]] = []
    seen_or: set[str] = set()
    quorum = _min_or_quorum(core_plain) if core_plain else 0
    for item in items:
        cid = item["chunk_id"]
        stitle = item["section_title"]
        body = item["body"]
        idents = item["identifiers"]
        body_ascii = item["body_ascii"]
        hay = stitle + "\n" + body + "\n" + idents
        if not all(_exact_ident_match(hay, tok) for tok in special_tokens):
            continue
        row_tokens = set(_WORD_RE.findall(body_ascii))
        if not core_plain or all(w in row_tokens for w in core_plain):
            exact_hits.append(_row_to_candidate(item, q, match_mode="exact_identifier", lexical_score=-1000.0))
        elif cid not in seen_or:
            overlap = sum(1 for w in set(core_plain) if w in row_tokens)
            if overlap >= quorum:
                seen_or.add(cid)
                sc = round(-(500.0 + 10.0 * overlap), 4)
                or_hits.append(_row_to_candidate(item, q, match_mode="exact_identifier_or", lexical_score=sc))
    if _filter_candidates_by_scope(
        exact_hits,
        scope,
        reg_res=reg_res,
        check_live=scope in ("local_only", "supplementary_only"),
    ):
        return exact_hits
    return exact_hits + or_hits


def _min_or_quorum(words: list[str]) -> int:
    uniq = set(words)
    return 1 if len(uniq) <= 2 else max(2, (len(uniq) + 1) // 2)


def _rank_candidates(
    candidates: list[dict[str, Any]],
    intent: str,
    *,
    q_fold: str = "",
    core_words: list[str] | None = None,
    special_tokens: list[str] | None = None,
    scope: str = "local_first",
) -> list[dict[str, Any]]:
    """Shared deterministic pre-LIMIT ranking with relevance-scaled source authority (R1-17, R2-20, Local-First)."""
    pri_map = _CHUNK_PRIORITY_BY_INTENT.get(intent, _CHUNK_PRIORITY_BY_INTENT["CONCEPT_QUERY"])
    core_set = set(core_words or ())
    spec_fold = [C.fold_vietnamese(sp) for sp in (special_tokens or ()) if C.fold_vietnamese(sp)]
    req_terms = list(core_set) + spec_fold
    wants_example = bool(q_fold and re.search(r"\b(?:example|worked|vi du|minh hoa)\b", q_fold))
    wants_algorithm = bool(q_fold and re.search(r"\b(?:hoat dong|co che|mechanism|algorithm)\b|\bhow\s+(?:does|do)\b", q_fold))
    wants_doi = bool(q_fold and re.search(r"\bdoi\b", q_fold))
    wants_url = bool(q_fold and re.search(r"\burl\b", q_fold))
    entity_words = {w for w in core_set if w not in ("doi", "url", "bibtex", "citation", "cite", "source", "lookup", "author", "publisher")}

    def _sort_key(c: dict[str, Any]) -> tuple[float, float, str]:
        ctype = c.get("chunk_type", "concept")
        posture = c.get("evidence_posture", "LOCAL_NOTE")
        srole = c.get("source_role", "UNVERIFIED")
        pri = pri_map.get(ctype, 10)
        p_bonus = _POSTURE_BONUS.get(posture, 0) if intent not in ("CITATION_QUERY", "SOURCE_LOOKUP") else 0
        q_bonus = 0.0
        raw_body = str(c.get("_body") or c.get("snippet") or "")
        title_fold = C.fold_vietnamese(c.get("section_title", ""))
        body_fold = C.fold_vietnamese(raw_body)
        hay_fold = title_fold + "\n" + body_fold
        hay_tok_set = set(_WORD_RE.findall(hay_fold))

        if req_terms:
            cov_hits = 0
            for t in core_set:
                if t in hay_tok_set or t in hay_fold:
                    cov_hits += 1
            for sp in spec_fold:
                if sp in hay_fold:
                    cov_hits += 1
            term_cov = cov_hits / float(len(req_terms))
        else:
            term_cov = 1.0

        if intent not in ("CITATION_QUERY", "SOURCE_LOOKUP"):
            if c.get("match_mode") in ("exact_identifier", "fts5_bm25", "json_keyword"):
                q_bonus += 60.0 if term_cov >= 0.999 else round(35.0 * term_cov, 2)
            else:
                q_bonus += round(35.0 * term_cov, 2)
            if core_set:
                title_tokens = set(_WORD_RE.findall(title_fold))
                if core_set & title_tokens:
                    q_bonus += 15.0
            if wants_example and ctype == "example":
                q_bonus += 30.0
            if wants_algorithm and ctype == "algorithm":
                q_bonus += 15.0
            # Scale authority bonus by relevance term_cov so irrelevant local content never outranks relevant evidence
            if scope in ("local_first", "all") and not c.get("is_metadata_only"):
                raw_role_bonus = _ROLE_BONUS.get(srole, 0)
                if raw_role_bonus >= 0:
                    q_bonus += round(raw_role_bonus * term_cov, 2)
                else:
                    q_bonus += float(raw_role_bonus)
        else:
            if entity_words:
                ent_hits = sum(1 for ew in entity_words if ew in body_fold)
                q_bonus += ent_hits * 25.0
            if wants_doi:
                if _DOI_IN_TEXT_RE.search(raw_body):
                    q_bonus += 120.0
                else:
                    q_bonus -= 80.0
            if wants_url:
                if _URL_IN_TEXT_RE.search(raw_body):
                    q_bonus += 60.0
                else:
                    q_bonus -= 40.0
            if "PEER_REVIEWED" in raw_body or "OFFICIAL_DOCUMENTATION" in raw_body:
                q_bonus += 15.0
        rank_score = -(pri + p_bonus + q_bonus)
        body_words_list = _WORD_RE.findall(body_fold)
        tf_sum = sum(body_words_list.count(w) for w in core_set) if core_set else 0
        phrase_hit = 1.0 if (q_fold and q_fold in body_fold) else 0.0
        shared_lex = -round(float(tf_sum) + phrase_hit * 5.0 - min(len(body_words_list), 2000) * 0.001, 4)
        c["score"] = shared_lex
        return (rank_score, shared_lex, str(c.get("chunk_id", "")))
    return sorted(candidates, key=_sort_key)


def _verify_chunk_live_authority(chunk: dict[str, Any], reg_res: dict[str, Any] | None, scope: str) -> str | None:
    """Recompute chunk authority against chunk body + live source-registry.json; return error string or None (R2-03)."""
    cid = chunk.get("chunk_id")
    stored_role = str(chunk.get("source_role") or "UNVERIFIED")
    rel_path = str(chunk.get("rel_path") or "")
    body_text = str(chunk.get("_body") or chunk.get("body") or "")

    if chunk.get("is_metadata_only", False):
        if rel_path != "source-registry.json":
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} has unexpected rel_path={rel_path!r}"
        if reg_res is None:
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} missing live source-registry.json"
        sids = [str(s) for s in (chunk.get("source_ids") or []) if str(s)]
        if len(sids) != 1 or sids[0] not in reg_res["sources_by_id"]:
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} missing valid single source_id in live registry"
        sid = sids[0]
        valid_sids = set(reg_res["sources_by_id"].keys())
        body_sids = _extract_source_ids(body_text, valid_sids)
        unk_actual = _extract_unknown_citation_ids(body_text, valid_sids)
        if unk_actual or set(body_sids) - {sid}:
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} contains foreign source IDs"
        ns = reg_res["sources_by_id"][sid]
        if E.is_valid_primary_source(ns):
            live_role = "PRIMARY_USER_MATERIAL"
            pri_ids = [sid]
            sup_ids = []
        elif str(ns.get("source_role") or "").startswith("SUPPLEMENTARY_"):
            live_role = str(ns.get("source_role") or "UNVERIFIED")
            pri_ids = []
            sup_ids = [sid]
        else:
            live_role = "UNVERIFIED"
            pri_ids = []
            sup_ids = []
        if _ROLE_PRIVILEGE.get(stored_role, 0) > _ROLE_PRIVILEGE.get(live_role, 0):
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} stored source_role={stored_role} exceeds live role={live_role}"
        recomputed_view = {
            **chunk,
            "source_role": live_role,
            "primary_source_ids": pri_ids,
            "supplementary_source_ids": sup_ids,
        }
        if not _is_chunk_in_scope(recomputed_view, scope):
            return f"SCOPE_VIOLATION: metadata-only chunk {cid} live role={live_role} excluded under scope '{scope}'"
        return None

    valid_sids = set(reg_res["sources_by_id"].keys()) if reg_res is not None else None
    sids_actual = _extract_source_ids(body_text, valid_sids)
    unk_actual = _extract_unknown_citation_ids(body_text, valid_sids)
    auth_actual = _resolve_chunk_authority(
        rel_path,
        body_text,
        sids_actual,
        str(chunk.get("evidence_posture") or ""),
        reg_res,
        unknown_cites=unk_actual,
    )
    if _ROLE_PRIVILEGE.get(stored_role, 0) > _ROLE_PRIVILEGE.get(auth_actual["source_role"], 0):
        return (
            f"SCOPE_VIOLATION: chunk {cid} metadata source_role={stored_role} "
            f"exceeds body citation authority={auth_actual['source_role']}"
        )
    recomputed_view = {
        **chunk,
        "source_role": auth_actual["source_role"],
        "primary_source_ids": auth_actual["primary_source_ids"],
        "supplementary_source_ids": auth_actual["supplementary_source_ids"],
    }
    if not _is_chunk_in_scope(recomputed_view, scope):
        return (
            f"SCOPE_VIOLATION: chunk {cid} body provenance ({auth_actual['source_role']}) "
            f"is excluded under scope '{scope}'"
        )
    return None


def _is_chunk_in_scope(chunk: dict[str, Any], scope: str, *, reg_res: dict[str, Any] | None = None, check_live: bool = False) -> bool:
    srole = str(chunk.get("source_role") or "UNVERIFIED")
    prov_st = chunk.get("provenance_status")
    body_text = str(chunk.get("_body") or chunk.get("body") or "")
    sids = chunk.get("source_ids") or []
    pri_sids = chunk.get("primary_source_ids") or []
    sup_sids = chunk.get("supplementary_source_ids") or []
    is_meta = bool(chunk.get("is_metadata_only", False))
    if scope == "local_only":
        if srole != "PRIMARY_USER_MATERIAL":
            return False
        if prov_st not in ("PURE", "SEPARATED_PRIMARY"):
            return False
        if sup_sids or "[SUPPLEMENTARY]" in _strip_non_citation_markdown(body_text):
            return False
        if not is_meta and sids and not pri_sids:
            return False
        if check_live and _verify_chunk_live_authority(chunk, reg_res, scope) is not None:
            return False
        return True
    if scope == "supplementary_only":
        if not srole.startswith("SUPPLEMENTARY_"):
            return False
        if prov_st not in ("PURE", "SEPARATED_SUPPLEMENTARY"):
            return False
        if pri_sids:
            return False
        if check_live and _verify_chunk_live_authority(chunk, reg_res, scope) is not None:
            return False
        return True
    return True


def _load_live_registry_only(kb_dir: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and structurally validate live source-registry.json without hashing unrelated files."""
    reg_path = kb_dir / "source-registry.json"
    if not os.path.lexists(reg_path):
        return None, []
    if C.is_reparse_point(reg_path) or not reg_path.is_file():
        return None, ["Unsafe source-registry.json (symlink/reparse or non-file)"]
    try:
        reg_data = json.loads(reg_path.read_text(encoding="utf-8"))
        reg_res = E.validate_source_registry_data(reg_data, project_root=None, plan_state=None)
        return reg_res, []
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return None, [f"Corrupt or unreadable source-registry.json: {exc}"]


def _check_live_source_state(
    sid: str,
    *,
    reg_res: dict[str, Any] | None,
    reg_load_errs: list[str],
    project_root: Path,
    indexed_source_hashes: dict[str, Any] | None,
    source_cache: dict[str, dict[str, Any]],
    file_cache: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Check whether a cited source's live file, registry, or eligibility drifted since index build, memoized per query."""
    cached = source_cache.get(sid)
    if cached is not None:
        return cached

    def _finish(
        *,
        present: bool,
        stale: bool,
        reason: str = "",
        detail: str = "",
        verification_status: str = "",
        publication_stage: str = "",
        semantic_review_status: str = "",
        substantive_eligible: bool = False,
        eligibility_tier: str = "",
        effective_depth: str = "",
        historical_transition: bool = False,
        reg_valid: bool = False,
    ) -> dict[str, Any]:
        res = {
            "present": present,
            "stale": stale,
            "reason": reason,
            "detail": detail,
            "verification_status": verification_status,
            "publication_stage": publication_stage,
            "semantic_review_status": semantic_review_status,
            "substantive_eligible": substantive_eligible,
            "eligibility_tier": eligibility_tier,
            "effective_depth": effective_depth,
            "historical_transition": historical_transition,
            "reg_valid": reg_valid,
        }
        source_cache[sid] = res
        return res

    if reg_load_errs:
        return _finish(present=False, stale=True, reason="registry_corrupt_or_unreadable", detail=reg_load_errs[0])

    idx_map = indexed_source_hashes if isinstance(indexed_source_hashes, dict) else {}
    if reg_res is None:
        stale = bool(idx_map)
        return _finish(
            present=False,
            stale=stale,
            reason="registry_missing" if stale else "",
            detail="source-registry.json missing after index build" if stale else "",
        )

    reg_valid = bool(reg_res.get("valid", False))
    src_map = reg_res.get("sources_by_id", {})
    elig_map = reg_res.get("eligibility_by_id", {})
    if sid not in src_map:
        in_idx = sid in idx_map
        return _finish(
            present=False,
            stale=in_idx,
            reason="source_removed_from_registry" if in_idx else "",
            detail=f"{sid} removed from source-registry.json" if in_idx else "",
            reg_valid=reg_valid,
        )

    src = src_map[sid]
    live_elig = elig_map.get(sid) or {}
    reg_hash = str(src.get("content_hash") or "").strip().lower()
    reg_lpath = str(src.get("local_path") or "").strip()
    vstat = str(src.get("verification_status") or "")
    pub_stage = str(src.get("publication_stage") or "PUBLISHED").upper()
    sem_stat = str(src.get("semantic_review_status") or "")
    live_sub = bool(live_elig.get("substantive_eligible", False))
    live_tier = str(live_elig.get("tier") or "")
    live_depth = str(live_elig.get("effective_depth") or "")
    idx_meta = idx_map.get(sid)
    historical_transition = False

    def _finish_src(*, stale: bool, reason: str = "", detail: str = "", hist_tx: bool = False) -> dict[str, Any]:
        return _finish(
            present=True,
            stale=stale,
            reason=reason,
            detail=detail,
            verification_status=vstat,
            publication_stage=pub_stage,
            semantic_review_status=sem_stat,
            substantive_eligible=live_sub,
            eligibility_tier=live_tier,
            effective_depth=live_depth,
            historical_transition=hist_tx,
            reg_valid=reg_valid,
        )

    if isinstance(idx_meta, dict):
        idx_hash = str(idx_meta.get("content_hash") or "").strip().lower()
        idx_lpath = str(idx_meta.get("local_path") or "").strip()
        idx_vstat = str(idx_meta.get("verification_status") or "")
        if idx_hash and reg_hash != idx_hash:
            return _finish_src(
                stale=True,
                reason="registry_hash_changed_since_index",
                detail=f"{sid} registry content_hash changed ({idx_hash[:12]} -> {reg_hash[:12]})",
            )
        if idx_lpath and reg_lpath != idx_lpath:
            return _finish_src(
                stale=True,
                reason="registry_local_path_changed_since_index",
                detail=f"{sid} registry local_path changed ({idx_lpath!r} -> {reg_lpath!r})",
            )
        idx_has_elig = ("substantive_eligible" in idx_meta) or ("eligibility_tier" in idx_meta)
        if idx_has_elig:
            idx_sub = bool(idx_meta.get("substantive_eligible", False))
            idx_tier = str(idx_meta.get("eligibility_tier") or "")
            if (idx_sub and not live_sub) or (idx_tier and live_tier != idx_tier and not live_sub):
                if live_tier == "HISTORICAL_ONLY" and reg_valid:
                    historical_transition = True
                else:
                    return _finish_src(
                        stale=True,
                        reason="registry_eligibility_changed_since_index",
                        detail=(
                            f"{sid} eligibility changed ({idx_tier or idx_sub} -> {live_tier}, "
                            f"stage={pub_stage}, status={vstat}, semantic_review={sem_stat})"
                        ),
                    )
        elif idx_vstat and vstat != idx_vstat and vstat in ("OUTDATED", "REJECTED", "UNAVAILABLE", "UNVERIFIED", "CONFLICTING"):
            if live_tier == "HISTORICAL_ONLY" and reg_valid:
                historical_transition = True
            else:
                return _finish_src(
                    stale=True,
                    reason="registry_status_changed_since_index",
                    detail=f"{sid} verification_status changed ({idx_vstat} -> {vstat})",
                )

    if reg_lpath:
        fkey = reg_lpath.replace("\\", "/")
        finfo = file_cache.get(fkey)
        if finfo is None:
            try:
                lp = C.safe_resolve_within(project_root, reg_lpath, allow_missing=False)
                if not lp.is_file():
                    finfo = {"exists": False, "sha256": "", "error": f"not a file: {reg_lpath}"}
                else:
                    finfo = {"exists": True, "sha256": C.sha256_file(lp).lower(), "error": ""}
            except Exception as exc:
                finfo = {"exists": False, "sha256": "", "error": str(exc)}
            file_cache[fkey] = finfo

        if not finfo["exists"]:
            return _finish_src(
                stale=True,
                reason="local_file_missing",
                detail=f"{sid} local file missing ({reg_lpath}: {finfo['error']})",
            )
        expected_hash = reg_hash or (str(idx_meta.get("content_hash") or "").strip().lower() if isinstance(idx_meta, dict) else "")
        if expected_hash and finfo["sha256"] != expected_hash:
            return _finish_src(
                stale=True,
                reason="local_file_hash_mismatch",
                detail=f"{sid} local file hash mismatch for {reg_lpath} ({finfo['sha256'][:12]} != {expected_hash[:12]})",
            )

    return _finish_src(stale=False, hist_tx=historical_transition)


def _direct_chunk_source_ids(chunk: dict[str, Any], reg_res: dict[str, Any] | None) -> list[str]:
    """Return sorted source IDs directly cited by chunk (never supplementary linked_primary_source_ids)."""
    if chunk.get("is_metadata_only", False):
        return sorted({str(s) for s in (chunk.get("source_ids") or []) if str(s)})
    body_text = str(chunk.get("_body") or chunk.get("body") or "")
    valid_sids = set(reg_res["sources_by_id"].keys()) if reg_res is not None else None
    body_sids = _extract_source_ids(body_text, valid_sids)
    stored_sids = [str(s) for s in (chunk.get("source_ids") or []) if str(s)]
    return sorted(set(body_sids) | set(stored_sids))


def _reconcile_historical_chunk_posture(
    chunk: dict[str, Any],
    direct_sids: list[str],
    source_cache: dict[str, dict[str, Any]],
) -> str | None:
    """Reconcile a content chunk's posture to HISTORICAL_ONLY or PARTIALLY_ELIGIBLE when live sources become historical."""
    if chunk.get("is_metadata_only", False) or not direct_sids:
        return None
    posture = str(chunk.get("evidence_posture") or "")
    states = [source_cache[sid] for sid in direct_sids if sid in source_cache and source_cache[sid].get("present")]
    if not states:
        return None
    if posture != "VERIFIED_ELIGIBLE" and not any(st.get("historical_transition") for st in states):
        return None
    if any(st.get("eligibility_tier") == "HISTORICAL_ONLY" for st in states):
        if any(st.get("substantive_eligible") for st in states):
            return "PARTIALLY_ELIGIBLE"
        return "HISTORICAL_ONLY"
    return None


def _detect_chunk_live_source_drift(
    chunk: dict[str, Any],
    *,
    reg_res: dict[str, Any] | None,
    reg_load_errs: list[str],
    project_root: Path,
    indexed_source_hashes: dict[str, Any] | None,
    source_cache: dict[str, dict[str, Any]],
    file_cache: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    """Return live source drift entries for sources directly cited by this chunk (never linked_primary_source_ids)."""
    direct_sids = _direct_chunk_source_ids(chunk, reg_res)
    posture = str(chunk.get("evidence_posture") or "")
    if reg_load_errs:
        if direct_sids or posture == "VERIFIED_ELIGIBLE":
            return [{"source_id": direct_sids[0] if direct_sids else "*", "reason": "registry_corrupt_or_unreadable", "detail": reg_load_errs[0]}]
        return []

    if not direct_sids:
        return []

    stored_set = {str(s) for s in (chunk.get("source_ids") or []) if str(s)}
    idx_map = indexed_source_hashes if isinstance(indexed_source_hashes, dict) else {}
    drifts: list[dict[str, str]] = []
    for sid in direct_sids:
        st = _check_live_source_state(
            sid,
            reg_res=reg_res,
            reg_load_errs=reg_load_errs,
            project_root=project_root,
            indexed_source_hashes=idx_map,
            source_cache=source_cache,
            file_cache=file_cache,
        )
        if st["stale"]:
            drifts.append({"source_id": sid, "reason": st["reason"], "detail": st["detail"]})
        elif not st["present"] and reg_res is not None and sid in stored_set:
            drifts.append({"source_id": sid, "reason": "source_removed_from_registry", "detail": f"{sid} missing from live source-registry.json"})
        elif not st["present"] and reg_res is None and posture == "VERIFIED_ELIGIBLE":
            drifts.append({"source_id": sid, "reason": "registry_missing", "detail": f"source-registry.json missing for verified citation {sid}"})
        elif st["present"]:
            if posture == "VERIFIED_ELIGIBLE":
                if not st.get("reg_valid", True):
                    drifts.append(
                        {
                            "source_id": sid,
                            "reason": "registry_invalid",
                            "detail": f"{sid} cannot remain VERIFIED_ELIGIBLE while source-registry.json is invalid",
                        }
                    )
                elif not st.get("substantive_eligible", False):
                    if st.get("eligibility_tier") == "HISTORICAL_ONLY" and not chunk.get("is_metadata_only", False):
                        continue
                    drifts.append(
                        {
                            "source_id": sid,
                            "reason": "source_eligibility_ineligible",
                            "detail": (
                                f"{sid} is not substantively eligible (tier={st.get('eligibility_tier')}, "
                                f"stage={st.get('publication_stage')}, status={st.get('verification_status')}, "
                                f"semantic_review={st.get('semantic_review_status')})"
                            ),
                        }
                    )
            elif chunk.get("is_metadata_only", False) and st.get("historical_transition", False):
                drifts.append(
                    {
                        "source_id": sid,
                        "reason": "registry_eligibility_changed_since_index",
                        "detail": f"{sid} metadata changed to HISTORICAL_ONLY; rebuild index",
                    }
                )
    return drifts


def _filter_fresh_candidates(
    candidates: list[dict[str, Any]],
    *,
    reg_res: dict[str, Any] | None,
    reg_load_errs: list[str],
    project_root: Path,
    indexed_source_hashes: dict[str, Any] | None,
    source_cache: dict[str, dict[str, Any]],
    file_cache: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    fresh: list[dict[str, Any]] = []
    stale: list[dict[str, Any]] = []
    stale_sources: list[dict[str, str]] = []
    seen_stale_pairs: set[tuple[str, str]] = set()
    for c in candidates:
        drifts = _detect_chunk_live_source_drift(
            c,
            reg_res=reg_res,
            reg_load_errs=reg_load_errs,
            project_root=project_root,
            indexed_source_hashes=indexed_source_hashes,
            source_cache=source_cache,
            file_cache=file_cache,
        )
        if drifts:
            stale.append(c)
            for d in drifts:
                key = (d["source_id"], d["reason"])
                if key not in seen_stale_pairs:
                    seen_stale_pairs.add(key)
                    stale_sources.append(d)
        else:
            direct_sids = _direct_chunk_source_ids(c, reg_res)
            new_posture = _reconcile_historical_chunk_posture(c, direct_sids, source_cache)
            if new_posture is not None:
                c = dict(c)
                c["evidence_posture"] = new_posture
                c["live_eligibility_reconciled"] = True
            fresh.append(c)
    return fresh, stale, stale_sources


def _filter_candidates_by_scope(
    candidates: list[dict[str, Any]],
    scope: str,
    *,
    reg_res: dict[str, Any] | None = None,
    check_live: bool = False,
) -> list[dict[str, Any]]:
    if scope in ("local_only", "supplementary_only"):
        return [c for c in candidates if _is_chunk_in_scope(c, scope, reg_res=reg_res, check_live=check_live)]
    return candidates


def _deduplicate_supplementary_candidates(ranked: list[dict[str, Any]], intent: str) -> tuple[list[dict[str, Any]], int]:
    """Prevent duplicate external sources/mirrors from dominating retrieval results."""
    if intent in ("CITATION_QUERY", "SOURCE_LOOKUP"):
        return ranked, 0
    kept: list[dict[str, Any]] = []
    seen_work_keys: set[tuple[str, ...]] = set()
    seen_body_keys: set[tuple[str, str]] = set()
    dropped = 0
    for c in ranked:
        srole = str(c.get("source_role") or "")
        if c.get("is_metadata_only") or not srole.startswith("SUPPLEMENTARY_"):
            kept.append(c)
            continue
        ctype = str(c.get("chunk_type") or "concept")
        cworks = tuple(sorted(str(w) for w in (c.get("canonical_work_ids") or []) if w))
        norm_body = _SOURCE_ID_FIND_RE.sub("", str(c.get("_body") or c.get("snippet") or ""))
        norm_body = re.sub(r"\s+", " ", C.fold_vietnamese(norm_body)).strip()
        body_key = (C.sha256_bytes(norm_body.encode("utf-8"))[:16], ctype)
        work_key = (ctype, *cworks) if cworks else ()
        if (work_key and work_key in seen_work_keys) or body_key in seen_body_keys:
            dropped += 1
            continue
        if work_key:
            seen_work_keys.add(work_key)
        seen_body_keys.add(body_key)
        kept.append(c)
    return kept, dropped


_WARNING_BOUNDARY_RE = re.compile(
    r"\[(?:SUPPLEMENTARY|PRIMARY MATERIAL|DERIVED|PROJECT POLICY|ASSUMPTION|CONFLICT|UNVERIFIED|SAFETY WARNING)\]"
)


def _extract_safety_warnings(pool_item: dict[str, Any]) -> list[str]:
    """Extract all safety warning spans, clipping cleanly before any subsequent authority/distinction tag (R2-04)."""
    raw_body = str(pool_item.get("_body") or pool_item.get("body") or "")
    sids = [str(x) for x in (pool_item.get("source_ids") or []) if str(x)]
    section = str(pool_item.get("section_title") or "")
    found: list[str] = []
    if raw_body:
        for ln in raw_body.splitlines():
            pos = 0
            while pos < len(ln):
                idx = ln.find("[SAFETY WARNING]", pos)
                if idx == -1:
                    break
                tail = ln[idx:]
                m_bound = _WARNING_BOUNDARY_RE.search(tail, len("[SAFETY WARNING]"))
                span = tail[: m_bound.start()] if m_bound else tail
                cleaned = " ".join(span.split())[:240].strip()
                if cleaned:
                    found.append(cleaned)
                pos = (idx + m_bound.start()) if m_bound else len(ln)
        if found:
            return found
        m_ov = re.search(r"SAFETY_OVERRIDE_REQUIRED[^\r\n]*", raw_body)
        if m_ov and not pool_item.get("is_metadata_only"):
            tail_ov = m_ov.group(0)
            m_bound = _WARNING_BOUNDARY_RE.search(tail_ov)
            span_ov = tail_ov[: m_bound.start()] if m_bound else tail_ov
            cleaned_ov = " ".join(span_ov.split())[:240].strip()
            if cleaned_ov:
                return [cleaned_ov]
    sid_txt = ", ".join(sids) if sids else "unknown"
    return [f"SAFETY_OVERRIDE_REQUIRED ({sid_txt}): {section}"[:240]]


def _collect_conflicts_and_safety(
    sliced: list[dict[str, Any]],
    all_chunks: list[dict[str, Any]],
    extra_safety_candidates: list[dict[str, Any]] | None = None,
    extra_related_candidates: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    active_conflicts: list[dict[str, Any]] = []
    safety_warnings: list[dict[str, Any]] = []
    seen_conf: set[str] = set()
    seen_safe: set[tuple[str, str]] = set()
    sliced_cids = {str(c.get("chunk_id") or "") for c in sliced}
    extra_safe_cids = {str(c.get("chunk_id") or "") for c in (extra_safety_candidates or [])}
    sliced_sections = {(str(c.get("rel_path") or ""), str(c.get("section_title") or "")) for c in sliced}
    cited_ids = {
        sid
        for c in sliced
        for sid in (c.get("source_ids") or []) + (c.get("primary_source_ids") or []) + (c.get("linked_primary_source_ids") or [])
    }
    safety_pool = list(sliced) + list(extra_related_candidates or [])
    safety_sections = {(str(c.get("rel_path") or ""), str(c.get("section_title") or "")) for c in safety_pool}
    safety_cited_ids = {
        sid
        for c in safety_pool
        for sid in (c.get("source_ids") or []) + (c.get("primary_source_ids") or []) + (c.get("linked_primary_source_ids") or [])
    }

    for pool_item in list(sliced) + list(extra_safety_candidates or []) + list(all_chunks):
        cid = str(pool_item.get("chunk_id") or "")
        cstat = str(pool_item.get("conflict_status") or "NONE")
        hsafe = bool(pool_item.get("has_safety_warning", False)) or cstat == "SAFETY_OVERRIDE_REQUIRED"
        posture = str(pool_item.get("evidence_posture") or "")
        item_sids = set(
            (pool_item.get("source_ids") or [])
            + (pool_item.get("primary_source_ids") or [])
            + (pool_item.get("linked_primary_source_ids") or [])
        )
        in_sliced = cid in sliced_cids
        item_sec = (str(pool_item.get("rel_path") or ""), str(pool_item.get("section_title") or ""))
        same_section = item_sec in sliced_sections
        related = in_sliced or (cid in extra_safe_cids) or same_section or bool(cited_ids & item_sids)
        related_safety = related or (item_sec in safety_sections) or bool(safety_cited_ids & item_sids)
        if not related and not (hsafe and related_safety):
            continue
        if related and (cstat != "NONE" or posture == "CONFLICTING") and cid not in seen_conf:
            seen_conf.add(cid)
            active_conflicts.append(
                {
                    "chunk_id": cid,
                    "rel_path": pool_item.get("rel_path", ""),
                    "section_title": pool_item.get("section_title", ""),
                    "conflict_status": cstat,
                    "source_ids": pool_item.get("source_ids", []),
                }
            )
        if hsafe and related_safety:
            for w_txt in _extract_safety_warnings(pool_item):
                w_key = (cid, " ".join(w_txt.lower().split()))
                if w_key in seen_safe:
                    continue
                seen_safe.add(w_key)
                safety_warnings.append(
                    {
                        "chunk_id": cid,
                        "rel_path": pool_item.get("rel_path", ""),
                        "section_title": pool_item.get("section_title", ""),
                        "conflict_status": cstat,
                        "warning": w_txt,
                    }
                )
    return active_conflicts, safety_warnings


_CITATION_META_WORDS = frozenset(
    {
        "doi", "url", "bibtex", "citation", "cite", "source", "lookup", "author", "authors",
        "publisher", "version", "title", "paper", "repo", "repository", "reference", "official",
        "link", "id", "cua", "la", "gi", "of", "the", "what",
    }
)


def _compute_answerability(
    results: list[dict[str, Any]],
    intent: str,
    *,
    schema_compatible: bool,
    q_fold: str = "",
    core_words: list[str] | None = None,
    special_tokens: list[str] | None = None,
    excluded_stale_non_meta: int = 0,
    excluded_stale_total: int = 0,
) -> str:
    if not schema_compatible:
        return "INDEX_REBUILD_REQUIRED"
    if not results:
        return "STALE_EVIDENCE" if excluded_stale_total > 0 else "INSUFFICIENT_KNOWLEDGE"
    if intent in ("CITATION_QUERY", "SOURCE_LOOKUP"):
        wants_doi = bool(q_fold and re.search(r"\bdoi\b", q_fold))
        wants_url = bool(q_fold and re.search(r"\burl\b", q_fold))
        entity_words = [w for w in (core_words or []) if w not in _CITATION_META_WORDS]
        req_special = [C.fold_vietnamese(sp) for sp in (special_tokens or []) if C.fold_vietnamese(sp)]

        def _row_matches_entity(r: dict[str, Any]) -> bool:
            raw = str(r.get("_body") or r.get("snippet") or "")
            if wants_doi and not _DOI_IN_TEXT_RE.search(raw):
                return False
            if wants_url and not _URL_IN_TEXT_RE.search(raw):
                return False
            hay_fold = C.fold_vietnamese(raw + "\n" + str(r.get("section_title") or ""))
            toks = set(_WORD_RE.findall(hay_fold))
            if entity_words and not all(ew in toks for ew in entity_words):
                return False
            if req_special and not all(sp in hay_fold for sp in req_special):
                return False
            return True

        if not any(_row_matches_entity(r) for r in results):
            return "STALE_EVIDENCE" if excluded_stale_total > 0 else "INSUFFICIENT_KNOWLEDGE"
        return "ANSWERABLE"
    non_meta = [r for r in results if not r.get("is_metadata_only", False)]
    if not non_meta:
        return "STALE_EVIDENCE" if excluded_stale_non_meta > 0 else "INSUFFICIENT_KNOWLEDGE"
    postures = {r.get("evidence_posture", "LOCAL_NOTE") for r in non_meta}
    if postures == {"UNVERIFIED"}:
        return "STALE_EVIDENCE" if excluded_stale_non_meta > 0 else "INSUFFICIENT_KNOWLEDGE"
    if postures == {"HISTORICAL_ONLY"}:
        return "HISTORICAL_ONLY"
    if postures <= {"STALE", "HISTORICAL_ONLY"}:
        return "STALE_EVIDENCE"
    if postures == {"CONFLICTING"}:
        return "CONFLICTING_EVIDENCE"
    if postures & {"CONFLICTING", "STALE", "HISTORICAL_ONLY", "UNVERIFIED", "PARTIALLY_ELIGIBLE"}:
        return "PARTIALLY_ANSWERABLE"
    return "ANSWERABLE"


_QUERY_STOPWORDS = frozenset(
    {
        "how", "does", "do", "what", "why", "is", "are", "the", "of", "in", "on", "for", "and", "or", "to", "with",
        "work", "works", "working", "explain", "describe", "cause", "causes", "happen", "use", "used", "using",
        "la", "gi", "nhu", "the", "nao", "vi", "sao", "tai", "cua", "va", "ve", "trong", "cho", "hoat", "dong",
        "bi", "co", "khong", "duoc", "nhung", "cac", "mot", "giai", "thich", "nguyen", "nhan", "khac", "phuc",
        "implementation", "concept", "formula", "equation", "citation", "doi", "source", "lookup",
        "mechanism", "cong", "thuc", "trien", "khai",
    }
)


def _strip_intent_boilerplate_words(words: list[str], intent: str, *, has_special: bool = False) -> list[str]:
    core = [w for w in words if w not in _QUERY_STOPWORDS]
    if core:
        return core
    return [] if has_special else words


def _finalize_search_response(
    *,
    candidates: list[dict[str, Any]],
    all_chunks: list[dict[str, Any]],
    local_foundation_present: bool,
    backend: str,
    active_gen: str,
    q: str,
    eff_intent: str,
    q_fold: str,
    match_words: list[str],
    special_tokens: list[str],
    limit: int,
    scope: str,
    project_root: Path,
    reg_res: dict[str, Any] | None = None,
    reg_load_errs: list[str] | None = None,
    indexed_source_hashes: dict[str, Any] | None = None,
    source_cache: dict[str, dict[str, Any]] | None = None,
    file_cache: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    scoped = _filter_candidates_by_scope(
        candidates,
        scope,
        reg_res=reg_res,
        check_live=scope in ("local_only", "supplementary_only"),
    )
    mixed_before = sum(1 for c in candidates if c.get("source_role") == "MIXED_PRIMARY_AND_SUPPLEMENTARY")
    mixed_after = sum(1 for c in scoped if c.get("source_role") == "MIXED_PRIMARY_AND_SUPPLEMENTARY")
    excluded_mixed_cnt = max(0, mixed_before - mixed_after)
    extra_safety = [
        c
        for c in candidates
        if bool(c.get("has_safety_warning", False)) or str(c.get("conflict_status") or "") == "SAFETY_OVERRIDE_REQUIRED"
    ]
    s_cache = source_cache if source_cache is not None else {}
    f_cache = file_cache if file_cache is not None else {}
    fresh, stale_cands, stale_sources = _filter_fresh_candidates(
        scoped,
        reg_res=reg_res,
        reg_load_errs=list(reg_load_errs or ()),
        project_root=project_root,
        indexed_source_hashes=indexed_source_hashes,
        source_cache=s_cache,
        file_cache=f_cache,
    )
    excluded_stale_cnt = len(stale_cands)
    excluded_stale_non_meta = sum(1 for c in stale_cands if not c.get("is_metadata_only", False))
    ranked = _rank_candidates(
        fresh,
        eff_intent,
        q_fold=q_fold,
        core_words=match_words,
        special_tokens=special_tokens,
        scope=scope,
    )
    deduped, dedup_cnt = _deduplicate_supplementary_candidates(ranked, eff_intent)
    sliced = deduped[:limit]
    ans = _compute_answerability(
        sliced,
        eff_intent,
        schema_compatible=True,
        q_fold=q_fold,
        core_words=match_words,
        special_tokens=special_tokens,
        excluded_stale_non_meta=excluded_stale_non_meta,
        excluded_stale_total=excluded_stale_cnt,
    )
    active_conflicts, safety_warnings = _collect_conflicts_and_safety(
        sliced,
        all_chunks,
        extra_safety_candidates=extra_safety,
        extra_related_candidates=stale_cands,
    )
    pri_cnt = sum(1 for r in sliced if r.get("source_role") == "PRIMARY_USER_MATERIAL")
    sup_cnt = sum(1 for r in sliced if str(r.get("source_role") or "").startswith("SUPPLEMENTARY_"))
    mixed_cnt = sum(1 for r in sliced if r.get("source_role") == "MIXED_PRIMARY_AND_SUPPLEMENTARY")
    if not local_foundation_present:
        pri_note = "No primary user materials exist in this KB; results reflect supplementary sources only."
    elif scope in ("local_only", "supplementary_only") and not sliced and excluded_mixed_cnt > 0:
        pri_note = (
            f"Excluded {excluded_mixed_cnt} uncertain mixed-provenance chunk(s) under strict scope '{scope}'."
        )
    elif scope != "supplementary_only" and pri_cnt == 0 and (sup_cnt > 0 or mixed_cnt > 0):
        pri_note = (
            "Local primary materials did not cover this query purely; mixed or supplementary external sources are shown."
            if mixed_cnt > 0
            else "Local primary materials did not cover this query directly; supplementary external sources are shown."
        )
    else:
        pri_note = ""
    if any(not r.get("is_metadata_only", False) and r.get("evidence_posture") == "HISTORICAL_ONLY" for r in sliced):
        hist_note = "Results include historical-only material (superseded; not valid as current verified evidence)."
        pri_note = f"{pri_note} {hist_note}".strip() if pri_note else hist_note
    if excluded_stale_cnt > 0:
        stale_sids = ", ".join(sorted({d["source_id"] for d in stale_sources if d.get("source_id")}))
        stale_note = (
            f"Excluded {excluded_stale_cnt} stale chunk(s) citing changed/missing/ineligible source(s) ({stale_sids}); "
            "update evidence and rebuild index."
        )
        pri_note = f"{pri_note} {stale_note}".strip() if pri_note else stale_note
    for item in sliced:
        item.pop("_body", None)
    return {
        "query": q,
        "intent": eff_intent,
        "scope": scope,
        "backend": backend,
        "index_generation_id": active_gen,
        "answerability": ans,
        "local_foundation_present": local_foundation_present,
        "primary_result_count": pri_cnt,
        "supplementary_result_count": sup_cnt,
        "mixed_result_count": mixed_cnt,
        "excluded_mixed_count": excluded_mixed_cnt,
        "excluded_stale_count": excluded_stale_cnt,
        "stale_sources": stale_sources,
        "primary_limitation_note": pri_note,
        "deduplicated_external_count": dedup_cnt,
        "active_conflicts": active_conflicts,
        "safety_warnings": safety_warnings,
        "count": len(sliced),
        "results": sliced,
    }


def _read_index_json_header_meta(idx_path: Path) -> tuple[str | None, str | None, bool | None]:
    """Read schema_version, index_generation_id, local_foundation_present without parsing all chunks when possible."""
    with idx_path.open("r", encoding="utf-8", errors="replace") as fh:
        head = fh.read(2048)
    m_ver = re.search(r'"schema_version"\s*:\s*"([^"]+)"', head)
    m_gen = re.search(r'"index_generation_id"\s*:\s*"([^"]*)"', head)
    m_lf = re.search(r'"local_foundation_present"\s*:\s*(true|false)', head)
    if m_ver and m_gen:
        lf_val = None if not m_lf else (m_lf.group(1) == "true")
        return m_ver.group(1), m_gen.group(1), lf_val
    data = json.loads(idx_path.read_text(encoding="utf-8"))
    lf_val = bool(data["local_foundation_present"]) if "local_foundation_present" in data else None
    return str(data.get("schema_version") or ""), data.get("index_generation_id"), lf_val


def search_index(
    project_root: Path,
    query: str,
    kb_rel: str = ".domain-kb",
    *,
    limit: int = 5,
    intent: str | None = None,
    scope: str = "local_first",
    force_fallback: bool = False,
) -> dict[str, Any]:
    if scope not in SEARCH_SCOPES:
        raise ValueError(f"Invalid search scope '{scope}' (expected one of {SEARCH_SCOPES})")
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    q = unicodedata.normalize("NFC", query.strip())
    eff_intent = intent if intent in QUERY_INTENTS else detect_query_intent(q)
    if not q:
        return {
            "query": query,
            "intent": eff_intent,
            "scope": scope,
            "backend": "none",
            "answerability": "INSUFFICIENT_KNOWLEDGE",
            "local_foundation_present": False,
            "primary_result_count": 0,
            "supplementary_result_count": 0,
            "mixed_result_count": 0,
            "excluded_mixed_count": 0,
            "excluded_stale_count": 0,
            "stale_sources": [],
            "primary_limitation_note": "",
            "deduplicated_external_count": 0,
            "active_conflicts": [],
            "safety_warnings": [],
            "count": 0,
            "results": [],
        }

    idx_path = kb_dir / "index.json"
    has_idx_json = idx_path.is_file() and not C.is_reparse_point(idx_path)
    json_meta_gen: str | None = None
    json_schema_ver: str | None = None
    json_lf_present: bool | None = None
    if has_idx_json:
        json_schema_ver, json_meta_gen, json_lf_present = _read_index_json_header_meta(idx_path)

    special_tokens = [tok.strip("\"'").rstrip("?.,!;:") for tok in q.split() if _has_special_ident(tok.rstrip("?.,!;:"))]
    q_fold = C.fold_vietnamese(q)
    plain_raw_words = [w for w in _WORD_RE.findall(q_fold) if not any(w in C.fold_vietnamese(sp) for sp in special_tokens)]
    match_words = _strip_intent_boilerplate_words(plain_raw_words, eff_intent, has_special=bool(special_tokens))

    db_path = kb_dir / "kb.sqlite"
    use_fts5 = (not force_fallback) and db_path.is_file() and not C.is_reparse_point(db_path) and fts5_available()
    candidates: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    active_gen = json_meta_gen or ""
    strict_scope = scope in ("local_only", "supplementary_only")
    reg_res, reg_load_errs = _load_live_registry_only(kb_dir)
    source_cache: dict[str, dict[str, Any]] = {}
    file_cache: dict[str, dict[str, Any]] = {}
    indexed_source_hashes: dict[str, Any] = {}

    if use_fts5:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            row_ver = conn.execute("SELECT value FROM kb_meta WHERE key='index_schema_version'").fetchone()
            row_gen = conn.execute("SELECT value FROM kb_meta WHERE key='index_generation_id'").fetchone()
            row_lf = conn.execute("SELECT value FROM kb_meta WHERE key='local_foundation_present'").fetchone()
            row_sh = conn.execute("SELECT value FROM kb_meta WHERE key='indexed_source_hashes'").fetchone()
            if row_sh and row_sh[0]:
                try:
                    loaded_sh = json.loads(str(row_sh[0]))
                    if isinstance(loaded_sh, dict):
                        indexed_source_hashes = loaded_sh
                except json.JSONDecodeError:
                    indexed_source_hashes = {}
            ver_str = str(row_ver[0]) if row_ver else ""
            if not ver_str.startswith("2.") or (strict_scope and _parse_semver(ver_str) < (2, 2, 0)):
                conn.close()
                return {
                    "query": q,
                    "intent": eff_intent,
                    "scope": scope,
                    "backend": "sqlite-fts5",
                    "index_generation_id": row_gen[0] if row_gen else "",
                    "answerability": "INDEX_REBUILD_REQUIRED",
                    "excluded_stale_count": 0,
                    "stale_sources": [],
                    "count": 0,
                    "results": [],
                }
            if json_meta_gen is not None and (not row_gen or row_gen[0] != json_meta_gen):
                conn.close()
                return {
                    "query": q,
                    "intent": eff_intent,
                    "scope": scope,
                    "backend": "sqlite-fts5",
                    "index_generation_id": f"sqlite={row_gen[0] if row_gen else ''},json={json_meta_gen}",
                    "answerability": "INDEX_REBUILD_REQUIRED",
                    "excluded_stale_count": 0,
                    "stale_sources": [],
                    "count": 0,
                    "results": [],
                    "error": "SQLite/JSON index_generation_id mismatch; run build",
                }
            if strict_scope and json_schema_ver is not None and _parse_semver(json_schema_ver) < (2, 2, 0):
                conn.close()
                return {
                    "query": q,
                    "intent": eff_intent,
                    "scope": scope,
                    "backend": "sqlite-fts5",
                    "index_generation_id": row_gen[0] if row_gen else "",
                    "answerability": "INDEX_REBUILD_REQUIRED",
                    "excluded_stale_count": 0,
                    "stale_sources": [],
                    "count": 0,
                    "results": [],
                }

            active_gen = row_gen[0] if row_gen else active_gen
            has_v21 = _parse_semver(ver_str) >= (2, 1, 0)
            has_v22 = _parse_semver(ver_str) >= (2, 2, 0)
            if row_lf is not None:
                local_foundation_present = row_lf[0] == "1"
            elif json_lf_present is not None:
                local_foundation_present = json_lf_present
            else:
                pri_hit = conn.execute("SELECT 1 FROM chunks WHERE source_role='PRIMARY_USER_MATERIAL' LIMIT 1").fetchone() if has_v21 else None
                local_foundation_present = bool(pri_hit)

            extra_cols = ""
            extra_c_cols = ""
            if has_v21:
                extra_cols = ", source_role, source_origin, primary_source_ids, supplementary_source_ids, conflict_status, has_safety_warning, canonical_work_ids"
                extra_c_cols = ", c.source_role, c.source_origin, c.primary_source_ids, c.supplementary_source_ids, c.conflict_status, c.has_safety_warning, c.canonical_work_ids"
            if has_v22:
                extra_cols += ", linked_primary_source_ids, provenance_status, role_directive_warning"
                extra_c_cols += ", c.linked_primary_source_ids, c.provenance_status, c.role_directive_warning"

            if special_tokens:
                where_parts: list[str] = []
                params: list[str] = []
                for sp in special_tokens:
                    sp_fold = C.fold_vietnamese(sp)
                    esc = sp_fold.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                    pat = f"%{esc}%"
                    where_parts.append(
                        "(body_ascii LIKE ? ESCAPE '\\' OR identifiers LIKE ? ESCAPE '\\' OR body LIKE ? ESCAPE '\\' OR section_title LIKE ? ESCAPE '\\')"
                    )
                    params.extend([pat, pat, pat, pat])
                where_sql = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""
                rows = conn.execute(
                    f"SELECT chunk_id, rel_path, section_title, chunk_type, is_metadata_only, evidence_posture, body, body_ascii, identifiers, epistemic_tags, source_ids, content_sha256{extra_cols} FROM chunks{where_sql} ORDER BY chunk_id ASC",
                    params,
                ).fetchall()
                core_plain = _strip_intent_boilerplate_words(plain_raw_words, eff_intent, has_special=True)
                matched = _match_special_token_items(
                    rows,
                    special_tokens=special_tokens,
                    core_plain=core_plain,
                    q=q,
                    scope=scope,
                    reg_res=reg_res,
                )
                for item in matched:
                    seen_ids.add(item["chunk_id"])
                    candidates.append(item)
            else:
                fts_q = _escape_fts5_terms(match_words)
                if fts_q:
                    rows = conn.execute(
                        f"""
                        SELECT c.chunk_id, c.rel_path, c.section_title, c.chunk_type, c.is_metadata_only, c.evidence_posture,
                               c.body, c.epistemic_tags, c.source_ids, c.content_sha256{extra_c_cols}, bm25(chunks_fts) AS score
                        FROM chunks_fts
                        JOIN chunks c ON c.id = chunks_fts.rowid
                        WHERE chunks_fts MATCH ?
                        ORDER BY score ASC, c.chunk_id ASC
                        """,
                        (fts_q,),
                    ).fetchall()
                    for row in rows:
                        if row["chunk_id"] in seen_ids:
                            continue
                        seen_ids.add(row["chunk_id"])
                        sc = round(float(row["score"]), 4)
                        candidates.append(_row_to_candidate(row, q, match_mode="fts5_bm25", lexical_score=sc))
                    if not _filter_candidates_by_scope(candidates, scope, reg_res=reg_res, check_live=strict_scope) and len(match_words) > 1:
                        quorum = _min_or_quorum(match_words)
                        uniq_q = set(match_words)
                        fts_or = _escape_fts5_terms(match_words, use_or=True)
                        or_rows = conn.execute(
                            f"""
                            SELECT c.chunk_id, c.rel_path, c.section_title, c.chunk_type, c.is_metadata_only, c.evidence_posture,
                                   c.body, c.body_ascii, c.epistemic_tags, c.source_ids, c.content_sha256{extra_c_cols}, bm25(chunks_fts) AS score
                            FROM chunks_fts
                            JOIN chunks c ON c.id = chunks_fts.rowid
                            WHERE chunks_fts MATCH ?
                            ORDER BY score ASC, c.chunk_id ASC
                            """,
                            (fts_or,),
                        ).fetchall()
                        for row in or_rows:
                            if row["chunk_id"] in seen_ids:
                                continue
                            row_tok_set = set(_WORD_RE.findall(row["body_ascii"]))
                            if sum(1 for w in uniq_q if w in row_tok_set) < quorum:
                                continue
                            seen_ids.add(row["chunk_id"])
                            sc = round(float(row["score"]), 4)
                            candidates.append(_row_to_candidate(row, q, match_mode="fts5_bm25_or", lexical_score=sc))

            where_meta = "conflict_status != 'NONE' OR has_safety_warning = 1 OR evidence_posture = 'CONFLICTING'" if has_v21 else "evidence_posture = 'CONFLICTING'"
            meta_rows = conn.execute(
                f"SELECT chunk_id, rel_path, section_title, chunk_type, is_metadata_only, evidence_posture, body, epistemic_tags, source_ids, content_sha256{extra_cols} FROM chunks WHERE {where_meta} ORDER BY chunk_id ASC"
            ).fetchall()
            meta_chunks = [_row_to_candidate(r, q, match_mode="meta", lexical_score=0.0) for r in meta_rows]
            return _finalize_search_response(
                candidates=candidates,
                all_chunks=meta_chunks,
                local_foundation_present=local_foundation_present,
                backend="sqlite-fts5",
                active_gen=active_gen,
                q=q,
                eff_intent=eff_intent,
                q_fold=q_fold,
                match_words=match_words,
                special_tokens=special_tokens,
                limit=limit,
                scope=scope,
                project_root=project_root,
                reg_res=reg_res,
                reg_load_errs=reg_load_errs,
                indexed_source_hashes=indexed_source_hashes,
                source_cache=source_cache,
                file_cache=file_cache,
            )
        finally:
            try:
                conn.close()
            except sqlite3.Error:
                pass

    if not has_idx_json:
        raise FileNotFoundError("Missing both usable kb.sqlite and index.json; run 'build' first")
    json_data = json.loads(idx_path.read_text(encoding="utf-8"))
    json_meta_gen = json_data.get("index_generation_id")
    if isinstance(json_data.get("indexed_source_hashes"), dict):
        indexed_source_hashes = json_data["indexed_source_hashes"]
    all_chunks: list[dict[str, Any]] = list(json_data.get("chunks", []))
    if "local_foundation_present" in json_data:
        local_foundation_present = bool(json_data["local_foundation_present"])
    else:
        local_foundation_present = any(c.get("source_role") == "PRIMARY_USER_MATERIAL" for c in all_chunks)

    jver = str(json_data.get("schema_version") or "")
    if not jver.startswith("2.") or (strict_scope and _parse_semver(jver) < (2, 2, 0)):
        return {
            "query": q,
            "intent": eff_intent,
            "scope": scope,
            "backend": "json-fallback",
            "index_generation_id": str(json_meta_gen or ""),
            "answerability": "INDEX_REBUILD_REQUIRED",
            "excluded_stale_count": 0,
            "stale_sources": [],
            "count": 0,
            "results": [],
        }

    if special_tokens:
        core_plain = _strip_intent_boilerplate_words(plain_raw_words, eff_intent, has_special=True)
        candidates = _match_special_token_items(
            all_chunks,
            special_tokens=special_tokens,
            core_plain=core_plain,
            q=q,
            scope=scope,
            reg_res=reg_res,
        )
    else:
        for c in all_chunks:
            hay_tokens = _WORD_RE.findall(c["body_ascii"])
            hay_token_set = set(hay_tokens)
            if match_words and all(w in hay_token_set for w in match_words):
                hits = sum(hay_tokens.count(w) for w in match_words)
                if q_fold in c["body_ascii"]:
                    hits += 5
                candidates.append(_row_to_candidate(c, q, match_mode="json_keyword", lexical_score=round(-float(hits), 4)))

    if not _filter_candidates_by_scope(candidates, scope, reg_res=reg_res, check_live=strict_scope) and not special_tokens and match_words and len(match_words) > 1:
        quorum = _min_or_quorum(match_words)
        uniq_q = set(match_words)
        existing_cids = {c["chunk_id"] for c in candidates}
        for c in all_chunks:
            if c["chunk_id"] in existing_cids:
                continue
            hay_tokens = _WORD_RE.findall(c["body_ascii"])
            hay_token_set = set(hay_tokens)
            matched_distinct = sum(1 for w in uniq_q if w in hay_token_set)
            if matched_distinct >= quorum:
                hits = sum(hay_tokens.count(w) for w in match_words) + (matched_distinct * 3)
                candidates.append(_row_to_candidate(c, q, match_mode="json_keyword_or", lexical_score=round(-float(hits), 4)))

    return _finalize_search_response(
        candidates=candidates,
        all_chunks=all_chunks,
        local_foundation_present=local_foundation_present,
        backend="json-fallback",
        active_gen=str(json_meta_gen or ""),
        q=q,
        eff_intent=eff_intent,
        q_fold=q_fold,
        match_words=match_words,
        special_tokens=special_tokens,
        limit=limit,
        scope=scope,
        project_root=project_root,
        reg_res=reg_res,
        reg_load_errs=reg_load_errs,
        indexed_source_hashes=indexed_source_hashes,
        source_cache=source_cache,
        file_cache=file_cache,
    )


def _sqlite_row_to_chunk(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "chunk_id": row["chunk_id"],
        "rel_path": row["rel_path"],
        "section_title": row["section_title"],
        "chunk_type": row["chunk_type"],
        "is_metadata_only": bool(row["is_metadata_only"]),
        "evidence_posture": row["evidence_posture"],
        "provenance_status": row["provenance_status"] if "provenance_status" in keys else "",
        "source_role": row["source_role"] if "source_role" in keys else "UNVERIFIED",
        "source_origin": row["source_origin"] if "source_origin" in keys else "UNKNOWN",
        "primary_source_ids": _json_or_list(row["primary_source_ids"]) if "primary_source_ids" in keys else [],
        "linked_primary_source_ids": _json_or_list(row["linked_primary_source_ids"]) if "linked_primary_source_ids" in keys else [],
        "supplementary_source_ids": _json_or_list(row["supplementary_source_ids"]) if "supplementary_source_ids" in keys else [],
        "conflict_status": row["conflict_status"] if "conflict_status" in keys else "NONE",
        "has_safety_warning": bool(row["has_safety_warning"]) if "has_safety_warning" in keys else False,
        "canonical_work_ids": _json_or_list(row["canonical_work_ids"]) if "canonical_work_ids" in keys else [],
        "role_directive_warning": row["role_directive_warning"] if "role_directive_warning" in keys else "",
        "body": row["body"],
        "body_ascii": row["body_ascii"],
        "identifiers": row["identifiers"],
        "epistemic_tags": _json_or_list(row["epistemic_tags"]),
        "source_ids": _json_or_list(row["source_ids"]),
        "content_sha256": row["content_sha256"],
    }


def _verify_chunk_metadata_against_body(
    chunk: dict[str, Any],
    kb_dir: Path,
    project_root: Path,
    scope: str,
    *,
    reg_res: dict[str, Any] | None = None,
    reg_loaded: bool = False,
) -> None:
    if not reg_loaded:
        reg_res, _ = _load_live_registry_only(kb_dir)
    err = _verify_chunk_live_authority(chunk, reg_res, scope)
    if err is not None:
        raise ValueError(err)


def fetch_chunk(
    project_root: Path,
    chunk_id: str,
    kb_rel: str = ".domain-kb",
    *,
    expected_generation: str | None = None,
    expected_sha256: str | None = None,
    scope: str | None = None,
) -> dict[str, Any]:
    if scope is not None and scope not in SEARCH_SCOPES:
        raise ValueError(f"Invalid fetch scope '{scope}' (expected one of {SEARCH_SCOPES})")
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    strict_scope = scope in ("local_only", "supplementary_only")
    idx_path = kb_dir / "index.json"
    db_path = kb_dir / "kb.sqlite"
    has_idx = idx_path.is_file() and not C.is_reparse_point(idx_path)
    has_db = db_path.is_file() and not C.is_reparse_point(db_path)

    if not has_idx and not has_db:
        raise FileNotFoundError("Missing index.json; run 'build' first")

    actual_gen = ""
    target_chunk: dict[str, Any] | None = None
    db_row_check: sqlite3.Row | None = None
    json_ver: str | None = None
    json_gen: str | None = None
    idx_hash_matched_sqlite = False
    indexed_source_hashes: dict[str, Any] = {}

    if has_db:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            r_ver = conn.execute("SELECT value FROM kb_meta WHERE key='index_schema_version'").fetchone()
            r_gen = conn.execute("SELECT value FROM kb_meta WHERE key='index_generation_id'").fetchone()
            r_idx_sha = conn.execute("SELECT value FROM kb_meta WHERE key='index_json_sha256'").fetchone()
            r_src_hashes = conn.execute("SELECT value FROM kb_meta WHERE key='indexed_source_hashes'").fetchone()
            if r_src_hashes and r_src_hashes[0]:
                try:
                    loaded_sh = json.loads(str(r_src_hashes[0]))
                    if isinstance(loaded_sh, dict):
                        indexed_source_hashes = loaded_sh
                except json.JSONDecodeError:
                    indexed_source_hashes = {}
            db_ver = str(r_ver[0]) if r_ver else ""
            db_gen = str(r_gen[0]) if r_gen else ""
            if strict_scope and _parse_semver(db_ver) < (2, 2, 0):
                raise ValueError("INDEX_REBUILD_REQUIRED: strict scope requires SQLite index schema >= 2.2.0")
            if has_idx and _parse_semver(db_ver) >= (2, 2, 0) and r_idx_sha and r_idx_sha[0]:
                idx_hash_matched_sqlite = (C.sha256_file(idx_path) == str(r_idx_sha[0]))
            if has_idx and not idx_hash_matched_sqlite:
                json_ver, json_gen, _ = _read_index_json_header_meta(idx_path)
                if strict_scope and _parse_semver(json_ver or "") < (2, 2, 0):
                    raise ValueError("INDEX_REBUILD_REQUIRED: strict scope requires index schema >= 2.2.0")
                if json_gen is not None and db_gen != json_gen:
                    raise ValueError(f"INDEX_GENERATION_MISMATCH: sqlite={db_gen} != json={json_gen}")
            actual_gen = db_gen or str(json_gen or "")
            if expected_generation and actual_gen != expected_generation:
                raise ValueError(f"INDEX_GENERATION_MISMATCH: expected {expected_generation} != actual {actual_gen}")
            if _parse_semver(db_ver) >= (2, 2, 0):
                row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
                if (not has_idx) or idx_hash_matched_sqlite:
                    if row is None:
                        return {"status": "NOT_FOUND", "index_generation_id": actual_gen, "chunk_id": chunk_id}
                    target_chunk = _sqlite_row_to_chunk(row)
                else:
                    db_row_check = row
        finally:
            conn.close()
    elif has_idx:
        json_ver, json_gen, _ = _read_index_json_header_meta(idx_path)
        if strict_scope and _parse_semver(json_ver or "") < (2, 2, 0):
            raise ValueError("INDEX_REBUILD_REQUIRED: strict scope requires index schema >= 2.2.0")
        actual_gen = str(json_gen or "")
        if expected_generation and actual_gen != expected_generation:
            raise ValueError(f"INDEX_GENERATION_MISMATCH: expected {expected_generation} != actual {actual_gen}")

    if target_chunk is None:
        if not has_idx:
            raise FileNotFoundError("Missing index.json; run 'build' first")
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        if isinstance(data.get("indexed_source_hashes"), dict):
            indexed_source_hashes = data["indexed_source_hashes"]
        actual_gen = str(data.get("index_generation_id") or "")
        if strict_scope and _parse_semver(str(data.get("schema_version") or "")) < (2, 2, 0):
            raise ValueError("INDEX_REBUILD_REQUIRED: strict scope requires index schema >= 2.2.0")
        if expected_generation and actual_gen != expected_generation:
            raise ValueError(f"INDEX_GENERATION_MISMATCH: expected {expected_generation} != actual {actual_gen}")
        for c in data.get("chunks", []):
            if c.get("chunk_id") == chunk_id:
                target_chunk = c
                break
        if target_chunk is None:
            return {"status": "NOT_FOUND", "index_generation_id": actual_gen, "chunk_id": chunk_id}

    if db_row_check is not None and target_chunk.get("content_sha256") and db_row_check["content_sha256"]:
        if (
            str(db_row_check["body"] or "") != str(target_chunk.get("body") or "")
            or str(db_row_check["content_sha256"] or "") != str(target_chunk.get("content_sha256") or "")
        ):
            raise ValueError(f"CHUNK_SHA256_TAMPERED: {chunk_id} sqlite row diverges from index.json")

    reg_res, reg_load_errs = _load_live_registry_only(kb_dir)
    if scope is not None:
        if not _is_chunk_in_scope(target_chunk, scope):
            raise ValueError(
                f"SCOPE_VIOLATION: chunk {chunk_id} (source_role={target_chunk.get('source_role', 'UNVERIFIED')}, "
                f"provenance_status={target_chunk.get('provenance_status', '')}) is excluded under scope '{scope}'"
            )
        _verify_chunk_metadata_against_body(target_chunk, kb_dir, project_root, scope, reg_res=reg_res, reg_loaded=True)

    body_text = str(target_chunk.get("body") or "")
    recomputed_sha = C.sha256_bytes(body_text.encode("utf-8"))
    stored_sha = str(target_chunk.get("content_sha256") or "")
    if stored_sha and recomputed_sha != stored_sha:
        raise ValueError(f"CHUNK_SHA256_TAMPERED: {chunk_id} recomputed hash != stored hash")
    if expected_sha256 and recomputed_sha != expected_sha256:
        raise ValueError(f"CHUNK_SHA256_MISMATCH: {chunk_id} content changed")

    fetch_source_cache: dict[str, dict[str, Any]] = {}
    fetch_file_cache: dict[str, dict[str, Any]] = {}
    drifts = _detect_chunk_live_source_drift(
        target_chunk,
        reg_res=reg_res,
        reg_load_errs=reg_load_errs,
        project_root=project_root,
        indexed_source_hashes=indexed_source_hashes,
        source_cache=fetch_source_cache,
        file_cache=fetch_file_cache,
    )
    if drifts:
        summary = "; ".join(f"{d['source_id']}: {d['reason']}" for d in drifts)
        raise ValueError(
            f"STALE_SOURCE_DRIFT: chunk {chunk_id} cites changed, missing, or ineligible source(s) ({summary}); "
            f"update evidence and rebuild index"
        )

    direct_sids = _direct_chunk_source_ids(target_chunk, reg_res)
    reconciled_posture = _reconcile_historical_chunk_posture(target_chunk, direct_sids, fetch_source_cache)
    live_reconciled = reconciled_posture is not None
    if reconciled_posture is not None:
        target_chunk = dict(target_chunk)
        target_chunk["evidence_posture"] = reconciled_posture
        target_chunk["live_eligibility_reconciled"] = True

    return {
        "status": "FOUND",
        "index_generation_id": actual_gen,
        "body_sha256_verified": bool(stored_sha or expected_sha256),
        "body_sha256_computed": recomputed_sha,
        "live_eligibility_reconciled": live_reconciled,
        "chunk": target_chunk,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False, description="SQLite FTS5 + JSON fallback KB indexer/retriever.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build")
    p_b.add_argument("--project-root", required=True)
    p_b.add_argument("--kb-dir", default=".domain-kb")
    p_b.add_argument("--force-fallback", action="store_true")
    p_b.add_argument("--allow-unexcluded-kb", action="store_true")

    p_s = sub.add_parser("search")
    p_s.add_argument("--project-root", required=True)
    p_s.add_argument("--query", required=True)
    p_s.add_argument("--kb-dir", default=".domain-kb")
    p_s.add_argument("--limit", type=int, default=5)
    p_s.add_argument("--intent", choices=QUERY_INTENTS)
    p_s.add_argument("--scope", choices=SEARCH_SCOPES, default="local_first")
    p_s.add_argument("--force-fallback", action="store_true")
    p_s.add_argument("--format", choices=("json", "compact"), default="json")

    p_f = sub.add_parser("fetch")
    p_f.add_argument("--project-root", required=True)
    p_f.add_argument("--chunk-id", required=True)
    p_f.add_argument("--kb-dir", default=".domain-kb")
    p_f.add_argument("--expected-generation")
    p_f.add_argument("--expected-sha256")
    p_f.add_argument("--scope", choices=SEARCH_SCOPES)
    p_f.add_argument("--format", choices=("json", "compact"), default="json")

    args = parser.parse_args(argv)
    try:
        root = C.resolve_project_root(args.project_root)
        if args.cmd == "build":
            res = build_index(root, args.kb_dir, force_fallback=args.force_fallback, allow_unexcluded=args.allow_unexcluded_kb)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "search":
            res = search_index(root, args.query, args.kb_dir, limit=max(1, args.limit), intent=args.intent, scope=args.scope, force_fallback=args.force_fallback)
            if args.format == "compact":
                lines = [
                    f"KB_SEARCH backend={res['backend']} intent={res['intent']} scope={res.get('scope', 'local_first')} "
                    f"answerability={res['answerability']} local_foundation={res.get('local_foundation_present')} "
                    f"gen={res.get('index_generation_id', '')} count={res['count']} mixed={res.get('mixed_result_count', 0)} stale={res.get('excluded_stale_count', 0)} query={res['query']}"
                ]
                if res.get("primary_limitation_note"):
                    lines.append(f"NOTE: {res['primary_limitation_note']}")
                for sw in res.get("safety_warnings", []):
                    lines.append(f"SAFETY_WARNING: [{sw['chunk_id']}] {sw['conflict_status']} | {sw['warning']}")
                for ac in res.get("active_conflicts", []):
                    lines.append(f"CONFLICT: [{ac['chunk_id']}] {ac['conflict_status']} ({','.join(ac['source_ids'])}) {ac['rel_path']}")
                for r in res["results"]:
                    lines.append(
                        f"- [{r['chunk_id']}] {r['rel_path']} :: {r['section_title']} "
                        f"[{r['chunk_type']}/{r.get('source_role', 'UNVERIFIED')}/{r['evidence_posture']}] ({r['match_mode']}, {r['score']}) | {r['snippet']}"
                    )
                print("\n".join(lines))
            else:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        res = fetch_chunk(
            root,
            args.chunk_id,
            args.kb_dir,
            expected_generation=args.expected_generation,
            expected_sha256=args.expected_sha256,
            scope=args.scope,
        )
        if args.format == "compact" and res["status"] == "FOUND":
            c = res["chunk"]
            print(f"KB_FETCH [{c['chunk_id']}] [{c.get('chunk_type', 'concept')}/{c.get('source_role', 'UNVERIFIED')}/{c.get('evidence_posture', 'LOCAL_NOTE')}] {c['rel_path']} :: {c['section_title']}\n{c['body']}")
        else:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "FOUND" else 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
