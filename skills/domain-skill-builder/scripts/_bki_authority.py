"""Authority resolution, citation scanning, chunk classification, posture, and intent detection for build_knowledge_index."""
from __future__ import annotations

from contextvars import ContextVar
import functools
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402

_ACTIVE_BKI_FACADE_NS: ContextVar[dict[str, Any] | None] = ContextVar("_bki_active_facade_ns", default=None)


def _bind_facade(fn: Any, facade_ns: dict[str, Any]) -> Any:
    @functools.wraps(fn)
    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        tok = _ACTIVE_BKI_FACADE_NS.set(facade_ns)
        try:
            return fn(*args, **kwargs)
        finally:
            _ACTIVE_BKI_FACADE_NS.reset(tok)

    return _wrapped


def _bki_hook(name: str, default: Any) -> Any:
    ns = _ACTIVE_BKI_FACADE_NS.get()
    if ns is not None:
        return ns.get(name, default)
    mod = sys.modules.get("build_knowledge_index")
    if mod is not None and hasattr(mod, name):
        return getattr(mod, name)
    return default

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
_HTML_COMMENT_STRIP_RE = re.compile(r"<!--[\s\S]*?-->")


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
