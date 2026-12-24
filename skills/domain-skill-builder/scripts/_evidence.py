"""Single source of truth for source eligibility, deduplication, claim grounding, and 10-dimension evidence evaluation."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import _common as C

PLACEHOLDER_HOSTS: frozenset[str] = frozenset(
    {"example.com", "example.org", "example.net", "localhost", "127.0.0.1", "0.0.0.0", "::1"}
)
SOURCE_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
CLAIM_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
_PLACEHOLDER_DATES: frozenset[str] = frozenset({"", "yyyy-mm-dd", "0000-00-00", "1900-01-01", "tbd", "unknown", "n/a"})
_PLACEHOLDER_VERSIONS: frozenset[str] = frozenset({"", "tbd", "unknown", "n/a", "<version>"})
_DATE_ISO_RE = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")
_ARXIV_ID_RE = re.compile(r"(?:arxiv\.org/(?:abs|pdf)/|arxiv:)(\d{4}\.\d{4,5})(v\d+)?", re.I)
_HEX64_RE = re.compile(r"^[a-f0-9]{64}$")

REQUIRED_SOURCE_FIELDS: tuple[str, ...] = (
    "source_id",
    "title",
    "author",
    "publisher",
    "source_type",
    "url",
    "doi",
    "publication_date",
    "accessed_date",
    "version",
    "license",
    "relevant_topics",
    "verification_status",
    "evidence_location",
    "limitations",
)

CLAIM_CATEGORIES: tuple[str, ...] = (
    "BIBLIOGRAPHIC",
    "OVERVIEW",
    "METHOD_DETAIL",
    "FORMULA",
    "HYPERPARAMETER",
    "BENCHMARK_RESULT",
    "ABLATION",
    "IMPLEMENTATION_DETAIL",
    "HARDWARE_REQUIREMENT",
    "HISTORICAL_BACKGROUND",
    "DISPUTED_CONFLICT",
    "GENERAL_CONCEPT",
)

CLAIM_TYPES: tuple[str, ...] = (
    "VERIFIED_FACT",
    "DOCUMENTED_REQUIREMENT",
    "INFERENCE",
    "ASSUMPTION",
    "HYPOTHESIS",
    "DISPUTED_CONFLICT",
    "UNVERIFIED",
    "PROJECT_POLICY",
)
SUPPORTED_REGISTRY_SCHEMAS: frozenset[str] = frozenset({"1.0.0", "2.0.0"})
_UNPINNED_VERSIONS: frozenset[str] = frozenset({"", "main", "master", "latest", "head", "current", "rolling", "tbd", "unknown", "n/a", "<version>"})
_LOCATOR_KEYS: frozenset[str] = frozenset(
    {"section", "page", "pages", "trang", "line", "lines", "table", "figure", "equation", "symbol", "quote_anchor", "chapter", "commit", "file", "url_anchor", "slide", "cell"}
)
_PLACEHOLDER_LOCATORS: frozenset[str] = frozenset({"", "none", "null", "n/a", "na", "tbd", "unknown", "?", "-"})
_PAGE_INTENT_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(?:"
    r"(?P<word>page\(s\)|pages|page|trang)(?:\s*[:=]\s*|\s+)"
    r"|(?P<dot>pp\.|pgs\.|pg\.|tr\.|p\.|p:)(?:\s+|(?=-?\d))"
    r"|(?P<bare>pp|pgs|pg|p)(?:\s*[:]\s*|\s+(?=-?\d+(?:\s*(?:[-–—]|đến|den|tới|toi|to|,|và|va|and|&)|\b(?![.\d]))))"
    r")"
    r"(?P<spec>[^;\n\]\)]*)",
    re.I,
)
_NON_PAGE_LOCATOR_BOUNDARY_RE = re.compile(
    r"\s*,\s*(?=(?:section|sec\.?|table|fig\.?|figure|equation|eq\.?|appendix|chapter|ch\.?|slide|line|lines|symbol|column|col\.?)\b)",
    re.I,
)
_RQ_ID_PREFIX_RE = re.compile(r"^\s*(RQ[-_]?\d+)\b", re.I)

SUPPORT_LEVELS: tuple[str, ...] = (
    "DIRECTLY_SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "DERIVED",
    "INFERRED",
    "CONTRADICTED",
    "UNSUPPORTED",
    "UNVERIFIED",
)

SUBSTANTIVE_CLAIM_CATEGORIES: frozenset[str] = frozenset(
    {
        "METHOD_DETAIL",
        "FORMULA",
        "HYPERPARAMETER",
        "BENCHMARK_RESULT",
        "ABLATION",
        "IMPLEMENTATION_DETAIL",
        "HARDWARE_REQUIREMENT",
        "GENERAL_CONCEPT",
    }
)

HIGH_RIGOR_CATEGORIES: frozenset[str] = frozenset(
    {"HARDWARE_REQUIREMENT", "FORMULA", "HYPERPARAMETER", "BENCHMARK_RESULT", "ABLATION"}
)

MECHANICAL_CHECKS_SCOPE = (
    "Mechanical verification only: validates schema, file SHA-256 hashes, provenance syntax, "
    "extraction/review coverage, citation token existence, independent work deduplication, and eligibility matrix rules. "
    "Does NOT prove semantic entailment or scientific truth."
)
SEMANTIC_ENTAILMENT_NOTE = (
    "Semantic entailment (whether cited text actually supports the technical statement) requires "
    "agent/human review recorded in semantic_review_status and claims.json."
)


def normalize_url(url: str) -> str:
    s = url.strip()
    if not s:
        return ""
    try:
        p = urlparse(s)
        host = (p.hostname or "").lower()
        path = (p.path or "").rstrip("/")
        scheme = p.scheme.lower()
        return f"{scheme}://{host}{path}" + (f"?{p.query}" if p.query else "")
    except ValueError:
        return s.rstrip("/").lower()


def normalize_doi(doi: str) -> str:
    s = doi.strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.I)
    return s.lower()


def extract_arxiv_base_and_version(url: str, doi: str) -> tuple[str, str]:
    for cand in (url, doi):
        m = _ARXIV_ID_RE.search(cand or "")
        if m:
            return m.group(1), (m.group(2) or "").lower()
    m_doi = re.match(r"^10\.48550/arxiv\.(\d{4}\.\d{4,5})$", normalize_doi(doi or ""))
    if m_doi:
        return m_doi.group(1), ""
    return "", ""


def resolve_work_identity(src: dict[str, Any]) -> dict[str, Any]:
    """Extract canonical work & version identity keys for deduplicating mirrors/preprints."""
    url = str(src.get("url") or "").strip()
    doi = normalize_doi(str(src.get("doi") or ""))
    chash = str(src.get("content_hash") or "").strip().lower()
    canon_explicit = str(src.get("canonical_work_id") or "").strip()
    arxiv_base, arxiv_ver = extract_arxiv_base_and_version(url, doi)
    norm_url = normalize_url(url)

    keys: list[str] = []
    if canon_explicit:
        keys.append(f"work:{canon_explicit}")
    if arxiv_base:
        keys.append(f"arxiv:{arxiv_base}")
    if doi:
        keys.append(f"doi:{doi}")
    if norm_url:
        keys.append(f"url:{norm_url}")
    if _HEX64_RE.match(chash):
        keys.append(f"sha256:{chash}")
    if not keys:
        keys.append(f"source:{src.get('source_id', '')}")

    return {
        "source_id": str(src.get("source_id") or ""),
        "canonical_work_id": canon_explicit or (f"arxiv:{arxiv_base}" if arxiv_base else (f"doi:{doi}" if doi else keys[0])),
        "arxiv_base_id": arxiv_base,
        "arxiv_version": arxiv_ver or str(src.get("version") or "").strip(),
        "normalized_doi": doi,
        "normalized_url": norm_url,
        "content_hash": chash,
        "identity_keys": keys,
    }


def group_independent_works(sources: list[dict[str, Any]]) -> dict[str, Any]:
    """Union-find transitive deduplication of sources representing the same underlying work."""
    valid_sources = [s for s in sources if isinstance(s, dict) and isinstance(s.get("source_id"), str) and s.get("source_id")]
    n = len(valid_sources)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    key_owner: dict[str, int] = {}
    identities: list[dict[str, Any]] = []
    for idx, src in enumerate(valid_sources):
        ident = resolve_work_identity(src)
        identities.append(ident)
        for k in ident["identity_keys"]:
            if k in key_owner:
                union(idx, key_owner[k])
            else:
                key_owner[k] = idx

    groups: dict[int, list[dict[str, Any]]] = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(identities[idx])

    source_to_work: dict[str, str] = {}
    work_to_sources: dict[str, list[str]] = {}
    for root_idx in sorted(groups):
        members = groups[root_idx]
        work_id = sorted(m["canonical_work_id"] for m in members)[0]
        sids = sorted(m["source_id"] for m in members)
        work_to_sources[work_id] = sids
        for sid in sids:
            source_to_work[sid] = work_id

    return {
        "source_to_work": source_to_work,
        "work_to_sources": work_to_sources,
        "independent_work_count": len(work_to_sources),
    }


def is_paginated_source(src: dict[str, Any]) -> bool:
    """Return True if a source represents a paginated document (e.g., PDF) rather than unpaginated code/HTML/Markdown."""
    tp = src.get("total_pages")
    if type(tp) is int:
        return True
    cov_u = str(src.get("coverage_unit") or "").strip().lower()
    if cov_u == "page":
        return True
    em = str(src.get("extraction_method") or "").strip().lower()
    if em.startswith("pymupdf") or "pdf" in em:
        return True
    lpath = str(src.get("local_path") or "").strip().lower()
    if lpath.endswith(".pdf"):
        return True
    url = str(src.get("url") or "").strip()
    if url:
        try:
            upath = (urlparse(url).path or "").lower()
            if upath.endswith(".pdf") or "/pdf/" in upath:
                return True
        except ValueError:
            pass
    if isinstance(src.get("pages_read"), list) and len(src["pages_read"]) > 0:
        return True
    return False


def _infer_source_origin(out: dict[str, Any]) -> str:
    if out.get("generated_by_ai") is True:
        return "AI_GENERATED_ARTIFACT"
    raw = str(out.get("source_origin") or "").strip()
    if raw:
        return raw
    user_des = out.get("user_designated_primary") is True
    lpath = str(out.get("local_path") or "").strip()
    url_s = str(out.get("url") or "").strip()
    doi_s = str(out.get("doi") or "").strip()
    dl_url = str(out.get("downloaded_from_url") or "").strip()
    if lpath:
        if C.is_external_cache_path(lpath) or url_s or doi_s or dl_url:
            return "USER_DESIGNATED_PRIMARY_EXTERNAL" if user_des else "EXTERNAL_DOWNLOADED_LOCAL"
        return "LOCAL_USER_PROVIDED"
    if user_des and (url_s or doi_s):
        return "USER_DESIGNATED_PRIMARY_EXTERNAL"
    return "EXTERNAL_REMOTE"


def _infer_source_role(out: dict[str, Any], origin: str) -> str:
    raw = str(out.get("source_role") or "").strip()
    if raw:
        return raw
    stype = str(out.get("source_type") or "")
    vstat = str(out.get("verification_status") or "")
    if stype == "UNVERIFIED" or vstat in ("REJECTED", "UNAVAILABLE"):
        return "UNVERIFIED"
    if origin in ("LOCAL_USER_PROVIDED", "USER_DESIGNATED_PRIMARY_EXTERNAL"):
        return "PRIMARY_USER_MATERIAL"
    if stype in ("PRIMARY_SOURCE", "OFFICIAL_DOCUMENTATION", "MAINTAINER_REFERENCE"):
        return "SUPPLEMENTARY_OFFICIAL"
    if stype in ("PEER_REVIEWED", "UNIVERSITY_MATERIAL"):
        return "SUPPLEMENTARY_ACADEMIC"
    return "SUPPLEMENTARY_COMMUNITY"


def normalize_source_record(src: dict[str, Any], schema_version: str = "2.0.0") -> dict[str, Any]:
    """Normalize v1.0.0 and v2.0.0 source records without ever fabricating semantic review or auto-promoting external origins."""
    out = dict(src)
    is_v1 = str(schema_version) == "1.0.0"
    m_ext = out.get("machine_extraction_status") or out.get("extraction_status") or ("METADATA_ONLY" if not is_v1 else "NOT_APPLICABLE")
    ext = out.get("extraction_status") or m_ext
    out["extraction_status"] = ext
    out["machine_extraction_status"] = m_ext

    if "semantic_review_status" not in out or not out.get("semantic_review_status"):
        out["semantic_review_status"] = "LEGACY_UNSPECIFIED" if is_v1 else "UNREVIEWED"
    if "access_status" not in out or not out.get("access_status"):
        if out.get("verification_status") == "UNAVAILABLE":
            out["access_status"] = "UNAVAILABLE"
        elif out.get("local_path"):
            out["access_status"] = "LOCAL_AVAILABLE"
        elif out.get("url") or out.get("doi"):
            out["access_status"] = "ONLINE_ACCESSIBLE"
        else:
            out["access_status"] = "UNAVAILABLE"
    if "pages_read" not in out or not isinstance(out.get("pages_read"), list):
        out["pages_read"] = []
    if "sections_read" not in out or not isinstance(out.get("sections_read"), list):
        out["sections_read"] = []
    if "conflict_with" not in out or not isinstance(out.get("conflict_with"), list):
        out["conflict_with"] = []
    out["historical_use_only"] = out.get("historical_use_only") is True
    out["publication_stage"] = str(out.get("publication_stage") or "PUBLISHED").upper()
    out["user_designated_primary"] = out.get("user_designated_primary") is True
    out["generated_by_ai"] = out.get("generated_by_ai") is True
    out["_source_role_explicit"] = bool(out.get("source_role"))
    out["_source_origin_explicit"] = bool(out.get("source_origin"))
    origin = _infer_source_origin(out)
    out["source_origin"] = origin
    out["source_role"] = _infer_source_role(out, origin)
    out["authority_scope"] = str(out.get("authority_scope") or "UNSCOPED").strip() or "UNSCOPED"
    out["conflict_status"] = str(out.get("conflict_status") or "NONE").strip() or "NONE"
    for lf_list in ("supported_local_topics", "knowledge_gap_ids", "primary_source_ids", "supplementary_source_ids"):
        val = out.get(lf_list)
        out[lf_list] = [str(x).strip() for x in val if str(x).strip()] if isinstance(val, list) else []
    out["_is_legacy_v1"] = is_v1
    return out


def derive_effective_depth(src: dict[str, Any], schema_version: str = "2.0.0") -> tuple[str, list[str]]:
    """Compute honest weakest-link reading depth across extraction, semantic review, access, and coverage (R2-08)."""
    norm = normalize_source_record(src, schema_version)
    is_v1 = bool(norm.get("_is_legacy_v1"))
    warnings: list[str] = []
    sid = str(norm.get("source_id") or "?")
    ext = str(norm.get("extraction_status", ""))
    m_ext = str(norm.get("machine_extraction_status", ""))
    sem = str(norm.get("semantic_review_status", ""))
    vstat = str(norm.get("verification_status", ""))
    astat = str(norm.get("access_status", ""))
    pages_read = norm.get("pages_read") or []
    total_pages = norm.get("total_pages")
    ocr_needed = norm.get("ocr_needed_pages") or []

    # Machine failures / unreadable / invalid NOT_APPLICABLE always win
    if ext == "OCR_REQUIRED" or m_ext == "OCR_REQUIRED":
        return "OCR_REQUIRED", warnings
    if ext in ("EXTRACTION_FAILED", "EXTRACTION_UNAVAILABLE") or m_ext in ("EXTRACTION_FAILED", "EXTRACTION_UNAVAILABLE"):
        return "FAILED_OR_UNAVAILABLE", warnings
    if ext == "NOT_READ" or m_ext == "NOT_READ":
        if ext != "NOT_READ":
            warnings.append(f"{sid}: {ext} downgraded to NOT_READ because machine_extraction_status=NOT_READ")
        return "NOT_READ", warnings
    if not is_v1 and m_ext == "NOT_APPLICABLE" and ext in ("READ_FULL", "READ_PARTIAL"):
        warnings.append(f"{sid}: {ext} with schema v{schema_version} machine_extraction_status=NOT_APPLICABLE downgraded to METADATA_ONLY")
        return "METADATA_ONLY", warnings

    if astat == "UNAVAILABLE":
        return "FAILED_OR_UNAVAILABLE", warnings
    if astat in ("PAYWALLED", "FULL_TEXT_UNAVAILABLE"):
        if ext in ("READ_FULL", "READ_PARTIAL") or m_ext in ("READ_FULL", "READ_PARTIAL"):
            warnings.append(f"{sid}: {ext} downgraded because access_status={astat}")
        if ext == "ABSTRACT_READ" or m_ext == "ABSTRACT_READ" or vstat == "ABSTRACT_ONLY":
            return ("EXTRACTED_UNREVIEWED" if sem == "UNREVIEWED" else "ABSTRACT_REVIEWED"), warnings
        return "METADATA_ONLY", warnings

    # Metadata-only extraction cannot be elevated by ABSTRACT_ONLY or READ_FULL status
    if ext == "METADATA_ONLY" or m_ext == "METADATA_ONLY":
        if vstat == "ABSTRACT_ONLY" or ext in ("READ_FULL", "READ_PARTIAL", "ABSTRACT_READ"):
            warnings.append(f"{sid}: {ext}/{vstat} downgraded to METADATA_ONLY due to machine/extraction status")
        return "METADATA_ONLY", warnings

    # Unreviewed extraction (or LEGACY_UNSPECIFIED outside v1) cannot satisfy substantive claims (R1-07, R2-08)
    if sem == "UNREVIEWED" or (sem == "LEGACY_UNSPECIFIED" and not is_v1):
        if sem == "LEGACY_UNSPECIFIED" and not is_v1:
            warnings.append(f"{sid}: LEGACY_UNSPECIFIED rejected under schema v{schema_version}; treated as EXTRACTED_UNREVIEWED")
        return "EXTRACTED_UNREVIEWED", warnings

    if ext == "ABSTRACT_READ" or m_ext == "ABSTRACT_READ" or vstat == "ABSTRACT_ONLY":
        if ext == "READ_FULL":
            warnings.append(f"{sid}: READ_FULL downgraded to ABSTRACT_REVIEWED due to abstract-level scope")
        return "ABSTRACT_REVIEWED", warnings

    # Check page coverage gaps on paginated documents (including empty pages_read, total_pages=0, or missing total_pages!)
    if ext in ("READ_FULL", "READ_PARTIAL"):
        if type(total_pages) is int:
            if total_pages <= 0:
                warnings.append(f"{sid}: invalid total_pages={total_pages}; downgraded to METADATA_ONLY")
                return "METADATA_ONLY", warnings
            covered = {p for p in pages_read if type(p) is int and 1 <= p <= total_pages}
            if len(covered) == 0:
                warnings.append(f"{sid}: {ext} declared with 0/{total_pages} pages_read; downgraded to METADATA_ONLY")
                return "METADATA_ONLY", warnings
            if ext == "READ_FULL" and len(covered) < total_pages:
                warnings.append(
                    f"{sid}: READ_FULL declared with {len(covered)}/{total_pages} pages_read; effective depth capped at PARTIAL_REVIEWED"
                )
                return ("LEGACY_PARTIAL_UNSPECIFIED" if sem == "LEGACY_UNSPECIFIED" else "PARTIAL_REVIEWED"), warnings
        elif is_paginated_source(norm):
            covered = {p for p in pages_read if type(p) is int and p >= 1}
            if len(covered) == 0:
                warnings.append(f"{sid}: paginated source missing total_pages and pages_read; downgraded to METADATA_ONLY")
                return "METADATA_ONLY", warnings
            warnings.append(
                f"{sid}: paginated source missing total_pages; cannot verify full page coverage (capped at PARTIAL_REVIEWED)"
            )
            return ("LEGACY_PARTIAL_UNSPECIFIED" if sem == "LEGACY_UNSPECIFIED" else "PARTIAL_REVIEWED"), warnings
        if isinstance(ocr_needed, list) and len(ocr_needed) > 0:
            warnings.append(f"{sid}: {ext} has ocr_needed_pages; effective depth capped at PARTIAL_REVIEWED")
            return ("LEGACY_PARTIAL_UNSPECIFIED" if sem == "LEGACY_UNSPECIFIED" else "PARTIAL_REVIEWED"), warnings
        if m_ext == "READ_PARTIAL" and ext == "READ_FULL":
            warnings.append(f"{sid}: READ_FULL capped at PARTIAL_REVIEWED because machine_extraction_status=READ_PARTIAL")
            return ("LEGACY_PARTIAL_UNSPECIFIED" if sem == "LEGACY_UNSPECIFIED" else "PARTIAL_REVIEWED"), warnings
        if sem == "PARTIALLY_REVIEWED":
            return "PARTIAL_REVIEWED", warnings
        if sem == "LEGACY_UNSPECIFIED":
            return ("LEGACY_PARTIAL_UNSPECIFIED" if (ext == "READ_PARTIAL" or m_ext == "READ_PARTIAL") else "LEGACY_FULL_UNSPECIFIED"), warnings
        return ("PARTIAL_REVIEWED" if ext == "READ_PARTIAL" else "FULL_REVIEWED"), warnings

    return "METADATA_ONLY", warnings


def _has_valid_provenance(norm: dict[str, Any]) -> bool:
    url = str(norm.get("url") or "").strip()
    doi = str(norm.get("doi") or "").strip()
    local_path = str(norm.get("local_path") or "").strip()
    chash = str(norm.get("content_hash") or "").strip().lower()
    if local_path and _HEX64_RE.match(chash):
        return True
    if url and C.is_valid_url(url):
        host = (urlparse(url).hostname or "").lower()
        if host not in PLACEHOLDER_HOSTS:
            return True
    if doi and C.is_valid_doi(doi):
        return True
    return False


def evaluate_source_eligibility(
    src: dict[str, Any],
    *,
    schema_version: str = "2.0.0",
    allow_legacy_v1_compat: bool = True,
) -> dict[str, Any]:
    """Single canonical eligibility evaluation for a source record."""
    norm = normalize_source_record(src, schema_version)
    sid = str(norm.get("source_id") or "")
    stype = str(norm.get("source_type") or "")
    vstat = str(norm.get("verification_status") or "")
    ev_loc = str(norm.get("evidence_location") or "").strip()
    lims = str(norm.get("limitations") or "").strip()
    pub_stage = str(norm.get("publication_stage") or "PUBLISHED").upper()

    eff_depth, depth_warns = derive_effective_depth(norm, schema_version)
    has_prov = _has_valid_provenance(norm)
    reasons: list[str] = list(depth_warns)

    if pub_stage == "RETRACTED" or vstat in ("REJECTED", "UNAVAILABLE") or stype == "UNVERIFIED" or norm.get("source_role") == "UNVERIFIED":
        return {
            "source_id": sid,
            "tier": "INELIGIBLE",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"} if (has_prov and norm.get("source_role") == "UNVERIFIED" and stype != "UNVERIFIED" and vstat not in ("REJECTED", "UNAVAILABLE") and pub_stage != "RETRACTED") else set(),
            "reasons": reasons + [f"ineligible status={vstat}/type={stype}/role={norm.get('source_role')}/stage={pub_stage}"],
        }

    if vstat == "OUTDATED":
        allowed = {"BIBLIOGRAPHIC"}
        if norm.get("historical_use_only") and lims and eff_depth in ("FULL_REVIEWED", "PARTIAL_REVIEWED", "LEGACY_FULL_UNSPECIFIED", "LEGACY_PARTIAL_UNSPECIFIED", "ABSTRACT_REVIEWED"):
            allowed.add("HISTORICAL_BACKGROUND")
            tier = "HISTORICAL_ONLY"
        else:
            tier = "INELIGIBLE_OUTDATED"
        return {
            "source_id": sid,
            "tier": tier,
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": allowed,
            "reasons": reasons + ["OUTDATED source excluded from current substantive facts"],
        }

    if vstat == "CONFLICTING":
        allowed = {"BIBLIOGRAPHIC", "DISPUTED_CONFLICT"} if lims and norm.get("conflict_with") else {"BIBLIOGRAPHIC"}
        return {
            "source_id": sid,
            "tier": "CONFLICTING_DISPUTED",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": allowed,
            "reasons": reasons + ["CONFLICTING source requires dispute tracking"],
        }

    if eff_depth in ("OCR_REQUIRED", "FAILED_OR_UNAVAILABLE", "NOT_READ"):
        return {
            "source_id": sid,
            "tier": "INELIGIBLE",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"} if has_prov else set(),
            "reasons": reasons + [f"unreadable extraction depth {eff_depth}"],
        }

    if eff_depth == "EXTRACTED_UNREVIEWED":
        return {
            "source_id": sid,
            "tier": "EXTRACTED_UNREVIEWED",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"},
            "reasons": reasons + ["semantic_review_status is UNREVIEWED"],
        }

    if eff_depth == "METADATA_ONLY":
        return {
            "source_id": sid,
            "tier": "ELIGIBLE_METADATA_ONLY",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"},
            "reasons": reasons + ["METADATA_ONLY restricts claims to bibliographic metadata"],
        }

    if eff_depth == "ABSTRACT_REVIEWED" or vstat == "ABSTRACT_ONLY":
        return {
            "source_id": sid,
            "tier": "ELIGIBLE_ABSTRACT_ONLY",
            "substantive_eligible": False,
            "effective_depth": "ABSTRACT_REVIEWED",
            "allowed_claim_categories": {"BIBLIOGRAPHIC", "OVERVIEW"},
            "reasons": reasons + ["ABSTRACT_READ permits only overview/reported-objective claims"],
        }

    # Substantive depths: FULL_REVIEWED / PARTIAL_REVIEWED (or v1 legacy when explicitly allowed)
    is_legacy_depth = eff_depth in ("LEGACY_FULL_UNSPECIFIED", "LEGACY_PARTIAL_UNSPECIFIED")
    if is_legacy_depth and not allow_legacy_v1_compat:
        return {
            "source_id": sid,
            "tier": "EXTRACTED_UNREVIEWED",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"},
            "reasons": reasons + ["legacy v1 source lacks explicit semantic_review_status"],
        }

    if not has_prov:
        return {
            "source_id": sid,
            "tier": "INELIGIBLE",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": set(),
            "reasons": reasons + ["missing valid provenance (non-placeholder URL, DOI, or local_path+hash)"],
        }

    if not ev_loc:
        return {
            "source_id": sid,
            "tier": "INELIGIBLE",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC"},
            "reasons": reasons + ["missing non-empty evidence_location"],
        }

    if vstat == "PARTIALLY_VERIFIED" and not lims:
        return {
            "source_id": sid,
            "tier": "INELIGIBLE",
            "substantive_eligible": False,
            "effective_depth": eff_depth,
            "allowed_claim_categories": {"BIBLIOGRAPHIC", "OVERVIEW"},
            "reasons": reasons + ["PARTIALLY_VERIFIED requires explicit limitations"],
        }

    # Source-type allowlist per claim category (R1-10)
    allowed = set(CLAIM_CATEGORIES) - {"HISTORICAL_BACKGROUND", "DISPUTED_CONFLICT"}
    if stype == "COMMUNITY_REFERENCE":
        allowed -= {"HARDWARE_REQUIREMENT", "BENCHMARK_RESULT", "ABLATION"}
    elif stype == "MAINTAINER_REFERENCE":
        # Maintainer examples/code can inform implementation & concepts, not datasheet hardware voltage/pin specs alone
        allowed -= {"HARDWARE_REQUIREMENT"}

    tier = "ELIGIBLE_FULL" if eff_depth in ("FULL_REVIEWED", "LEGACY_FULL_UNSPECIFIED") else "ELIGIBLE_PARTIAL"
    return {
        "source_id": sid,
        "tier": tier,
        "substantive_eligible": vstat in ("LOCAL_VERIFIED", "ONLINE_VERIFIED", "PARTIALLY_VERIFIED"),
        "effective_depth": eff_depth,
        "allowed_claim_categories": allowed,
        "reasons": reasons,
    }


def _norm_topic(value: str) -> str:
    return re.sub(r"\s+", " ", C.fold_vietnamese(str(value or ""))).strip()


def topic_matches_text(topic: str, text: str) -> bool:
    """Return True when normalized topic appears as a token-bounded phrase inside text."""
    t = _norm_topic(topic)
    h = _norm_topic(text)
    if not t or not h:
        return False
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", h))


def _topic_overlaps(topic: str, candidates: set[str]) -> bool:
    t = _norm_topic(topic)
    if not t or not candidates:
        return False
    for c in candidates:
        cn = _norm_topic(c)
        if not cn:
            continue
        if t == cn or topic_matches_text(t, cn) or (len(cn) >= 3 and topic_matches_text(cn, t)):
            return True
    return False


def _topic_overlaps_any(topics: set[str], candidates: set[str]) -> bool:
    return any(_topic_overlaps(t, candidates) for t in topics)


def normalize_topic_aliases(raw: Any) -> dict[str, list[str]]:
    """Validate and normalize an explicit topic alias mapping {canonical_topic: [alias, ...]}."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("topic_aliases must be a JSON object mapping canonical topic to alias list")
    merged: dict[str, list[str]] = {}
    norm_to_key: dict[str, str] = {}
    seen_per_key: dict[str, set[str]] = {}
    for k, vals in raw.items():
        if not isinstance(k, str) or not k.strip():
            raise ValueError(f"topic_aliases key {k!r} must be a non-empty string")
        kn = _norm_topic(k)
        if not kn:
            raise ValueError(f"topic_aliases key {k!r} normalizes to empty topic")
        if not isinstance(vals, (list, tuple)):
            raise ValueError(f"topic_aliases[{k!r}] must be a list of alias strings")
        canon_k = norm_to_key.setdefault(kn, k.strip())
        bucket = merged.setdefault(canon_k, [])
        seen = seen_per_key.setdefault(kn, set())
        for v in vals:
            if not isinstance(v, str):
                raise ValueError(f"topic_aliases[{k!r}] contains non-string alias {v!r}")
            vs = v.strip()
            vn = _norm_topic(vs)
            if not vs or not vn or vn == kn or vn in seen:
                continue
            seen.add(vn)
            bucket.append(vs)
    return {k: v for k, v in merged.items() if v}


def validate_topic_aliases_for_required_topics(
    required_topics: list[str],
    topic_aliases: dict[str, list[str]] | None,
) -> list[str]:
    """Reject aliases that collapse two distinct required topics into each other."""
    norm_aliases = normalize_topic_aliases(topic_aliases)
    req_norms = {_norm_topic(t) for t in required_topics if _norm_topic(t)}
    errors: list[str] = []
    for k, aliases in norm_aliases.items():
        kn = _norm_topic(k)
        for a in aliases:
            an = _norm_topic(a)
            if an in req_norms and an != kn:
                errors.append(f"topic_aliases collision: alias {a!r} for {k!r} matches distinct required topic")
    return errors


def required_topic_identities(required_topic: str, topic_aliases: dict[str, list[str]] | None = None) -> set[str]:
    """Return normalized canonical identity and explicitly defined aliases for a required topic."""
    req_norm = _norm_topic(required_topic)
    if not req_norm:
        return set()
    idents = {req_norm}
    for k, vals in (topic_aliases or {}).items():
        if _norm_topic(k) == req_norm:
            for v in vals:
                vn = _norm_topic(v)
                if vn:
                    idents.add(vn)
    return idents


def explicit_topic_list_matches(
    required_topic: str,
    declared_topics: list[str] | tuple[str, ...],
    topic_aliases: dict[str, list[str]] | None = None,
) -> bool:
    """Match required_topic against an explicit topic list by normalized identity or defined alias only."""
    idents = required_topic_identities(required_topic, topic_aliases)
    if not idents:
        return False
    return any(_norm_topic(t) in idents for t in declared_topics if str(t or "").strip())


def claim_text_matches_topic_one_way(
    required_topic: str,
    claim_text: str,
    topic_aliases: dict[str, list[str]] | None = None,
) -> bool:
    """Infer topic coverage from claim_text strictly one-way (required topic/alias inside claim text)."""
    idents = required_topic_identities(required_topic, topic_aliases)
    txt = str(claim_text or "").strip()
    if not idents or not txt:
        return False
    return any(topic_matches_text(ident, txt) for ident in idents)


def is_valid_primary_source(src: dict[str, Any]) -> bool:
    """Return True iff src is genuinely PRIMARY_USER_MATERIAL (local or explicitly user-designated external, non-AI)."""
    if str(src.get("source_role") or "") != "PRIMARY_USER_MATERIAL":
        return False
    if str(src.get("source_origin") or "") == "AI_GENERATED_ARTIFACT" or src.get("generated_by_ai") is True:
        return False
    if str(src.get("source_origin") or "") == "LOCAL_USER_PROVIDED":
        lpath = str(src.get("local_path") or "").strip()
        if not lpath or C.is_external_cache_path(lpath):
            return False
        if str(src.get("downloaded_from_url") or "").strip():
            return False
        if str(src.get("verification_status") or "") == "ONLINE_VERIFIED":
            return False
        return True
    return src.get("user_designated_primary") is True


def is_safety_override_source(src: dict[str, Any]) -> bool:
    """Return True when source triggers SAFETY_OVERRIDE_REQUIRED via conflict_status or conflict_details.safety_critical."""
    if str(src.get("conflict_status") or "") == "SAFETY_OVERRIDE_REQUIRED":
        return True
    cd = src.get("conflict_details")
    return isinstance(cd, dict) and (cd.get("safety_critical") is True)


def _load_plan_state_optional(kb_dir: Path | None) -> dict[str, Any] | None:
    if kb_dir is None:
        return None
    rp = kb_dir / "research-state.json"
    if not os.path.lexists(rp) or C.is_reparse_point(rp) or not rp.is_file():
        return None
    try:
        data = json.loads(rp.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def validate_source_registry_data(
    data: Any,
    project_root: Path | None = None,
    *,
    allow_legacy_v1_compat: bool = True,
    plan_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate source-registry.json structurally and compute eligibility & independent works."""
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise ValueError("source-registry.json must be a JSON object with a 'sources' array")

    schema_version = str(data.get("schema_version") or "")
    is_v1 = schema_version == "1.0.0"
    errors: list[str] = []
    if schema_version not in SUPPORTED_REGISTRY_SCHEMAS:
        errors.append(f"Unsupported source-registry schema_version '{schema_version}' (expected 1.0.0 or 2.0.0)")
    warnings: list[str] = []
    seen_ids: set[str] = set()
    seen_urls: dict[str, str] = {}
    seen_dois: dict[str, str] = {}
    seen_hashes: dict[str, str] = {}
    status_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    role_counts: dict[str, int] = {}
    origin_counts: dict[str, int] = {}
    effective_depth_counts: dict[str, int] = {}
    eligibility_counts: dict[str, int] = {}
    eligibility_by_id: dict[str, dict[str, Any]] = {}
    sources_by_id: dict[str, dict[str, Any]] = {}
    conflict_records: list[dict[str, Any]] = []
    safety_override_source_ids: list[str] = []

    sources: list[Any] = data["sources"]
    all_ids = {s.get("source_id") for s in sources if isinstance(s, dict) and isinstance(s.get("source_id"), str)}
    work_groups = group_independent_works([s for s in sources if isinstance(s, dict)])

    for idx, raw_src in enumerate(sources):
        if not isinstance(raw_src, dict):
            errors.append(f"sources[{idx}]: entry must be a JSON object")
            continue
        sid = raw_src.get("source_id", f"index:{idx}")
        missing = [f for f in REQUIRED_SOURCE_FIELDS if f not in raw_src]
        if missing:
            errors.append(f"{sid}: missing required fields: {', '.join(missing)}")
            continue

        if not isinstance(sid, str) or not SOURCE_ID_RE.match(sid):
            errors.append(f"{sid}: invalid source_id syntax (use uppercase e.g. SRC-01)")
        elif sid in seen_ids:
            errors.append(f"{sid}: duplicate source_id")
        seen_ids.add(str(sid))

        for bfield in ("user_designated_primary", "generated_by_ai", "historical_use_only"):
            if bfield in raw_src and type(raw_src[bfield]) is not bool:
                errors.append(f"{sid}: {bfield} must be a JSON boolean (got {type(raw_src[bfield]).__name__})")
        cd_raw = raw_src.get("conflict_details")
        if cd_raw is not None:
            if not isinstance(cd_raw, dict):
                errors.append(f"{sid}: conflict_details must be a JSON object")
            elif "safety_critical" in cd_raw and type(cd_raw["safety_critical"]) is not bool:
                errors.append(
                    f"{sid}: conflict_details.safety_critical must be a JSON boolean (got {type(cd_raw['safety_critical']).__name__})"
                )

        src = normalize_source_record(raw_src, schema_version)
        sources_by_id[str(sid)] = src
        stype = src["source_type"]
        vstat = src["verification_status"]
        estat = src["extraction_status"]
        mstat = src["machine_extraction_status"]
        sem = src["semantic_review_status"]
        rstage = src.get("reading_stage")
        astat = src.get("access_status")
        srole = src["source_role"]
        sorig = src["source_origin"]
        ascope = src["authority_scope"]
        cstatus = src["conflict_status"]

        if stype not in C.SOURCE_TYPES:
            errors.append(f"{sid}: invalid source_type '{stype}'")
        else:
            type_counts[stype] = type_counts.get(stype, 0) + 1
        if srole not in C.SOURCE_ROLES:
            errors.append(f"{sid}: invalid source_role '{srole}'")
        else:
            role_counts[srole] = role_counts.get(srole, 0) + 1
        if sorig not in C.SOURCE_ORIGINS:
            errors.append(f"{sid}: invalid source_origin '{sorig}'")
        else:
            origin_counts[sorig] = origin_counts.get(sorig, 0) + 1
        if ascope not in C.AUTHORITY_SCOPES:
            errors.append(f"{sid}: invalid authority_scope '{ascope}'")
        if cstatus not in C.CONFLICT_STATUSES:
            errors.append(f"{sid}: invalid conflict_status '{cstatus}'")
        if vstat not in C.VERIFICATION_STATUSES:
            errors.append(f"{sid}: invalid verification_status '{vstat}'")
        else:
            status_counts[vstat] = status_counts.get(vstat, 0) + 1
        if estat not in C.EXTRACTION_STATUSES:
            errors.append(f"{sid}: invalid extraction_status '{estat}'")
        if mstat not in C.EXTRACTION_STATUSES:
            errors.append(f"{sid}: invalid machine_extraction_status '{mstat}'")
        if sem not in C.SEMANTIC_REVIEW_STATUSES:
            errors.append(f"{sid}: invalid semantic_review_status '{sem}'")
        elif sem == "LEGACY_UNSPECIFIED":
            if is_v1:
                warnings.append(f"{sid}: legacy v1 record lacks semantic_review_status (treated as LEGACY_UNSPECIFIED)")
            else:
                errors.append(f"{sid}: schema {schema_version} forbids LEGACY_UNSPECIFIED semantic_review_status")
        if rstage is not None and rstage not in C.READING_STAGES:
            errors.append(f"{sid}: invalid reading_stage '{rstage}'")
        if astat not in C.ACCESS_STATUSES:
            errors.append(f"{sid}: invalid access_status '{astat}'")

        if not isinstance(src["title"], str) or not src["title"].strip():
            errors.append(f"{sid}: empty title")
        if not isinstance(src["relevant_topics"], list) or not src["relevant_topics"]:
            errors.append(f"{sid}: relevant_topics must be a non-empty list")

        url = str(src["url"] or "").strip()
        doi = str(src["doi"] or "").strip()
        local_rel = str(src.get("local_path") or "").strip()
        chash = str(src.get("content_hash") or "").strip().lower()
        ev_loc = str(src["evidence_location"] or "").strip()
        lims = str(src["limitations"] or "").strip()

        if url:
            if not C.is_valid_url(url):
                errors.append(f"{sid}: invalid URL syntax '{url}'")
            else:
                host = (urlparse(url).hostname or "").lower()
                if host in PLACEHOLDER_HOSTS and vstat in ("ONLINE_VERIFIED", "PARTIALLY_VERIFIED"):
                    errors.append(f"{sid}: placeholder host '{host}' cannot be {vstat}")
                nu = normalize_url(url)
                if nu in seen_urls:
                    warnings.append(f"{sid}: duplicate URL matches {seen_urls[nu]}")
                else:
                    seen_urls[nu] = str(sid)

        if doi:
            if not C.is_valid_doi(doi):
                errors.append(f"{sid}: invalid DOI syntax '{doi}'")
            else:
                nd = normalize_doi(doi)
                if nd in seen_dois:
                    warnings.append(f"{sid}: duplicate DOI matches {seen_dois[nd]}")
                else:
                    seen_dois[nd] = str(sid)

        if chash:
            if not _HEX64_RE.match(chash):
                errors.append(f"{sid}: content_hash must be 64-char lowercase hex SHA-256")
            elif chash in seen_hashes:
                warnings.append(f"{sid}: duplicate content_hash matches {seen_hashes[chash]}")
            else:
                seen_hashes[chash] = str(sid)

        # Date & version sanity checks (R1-10)
        pub_d = str(src.get("publication_date") or "").strip()
        acc_d = str(src.get("accessed_date") or "").strip()
        ver_s = str(src.get("version") or "").strip()
        if pub_d.lower() in _PLACEHOLDER_DATES or (pub_d and not _DATE_ISO_RE.match(pub_d)):
            warnings.append(f"{sid}: publication_date '{pub_d}' missing or non-ISO format")
        if acc_d.lower() in _PLACEHOLDER_DATES or (acc_d and not _DATE_ISO_RE.match(acc_d)):
            warnings.append(f"{sid}: accessed_date '{acc_d}' missing or non-ISO format")
        if ver_s.lower() in _PLACEHOLDER_VERSIONS:
            warnings.append(f"{sid}: version '{ver_s}' missing or placeholder")

        # Strict provenance & extraction consistency
        if vstat == "ONLINE_VERIFIED":
            if not url and not doi:
                errors.append(f"{sid}: ONLINE_VERIFIED requires url or doi")
            if estat not in ("READ_FULL", "READ_PARTIAL"):
                errors.append(f"{sid}: ONLINE_VERIFIED requires extraction_status READ_FULL or READ_PARTIAL (got {estat})")
            if not ev_loc:
                errors.append(f"{sid}: ONLINE_VERIFIED requires non-empty evidence_location")

        if vstat == "LOCAL_VERIFIED":
            if not local_rel:
                errors.append(f"{sid}: LOCAL_VERIFIED requires local_path")
            elif project_root is not None:
                try:
                    lp = C.safe_resolve_within(project_root, local_rel, allow_missing=False)
                except Exception as exc:
                    errors.append(f"{sid}: LOCAL_VERIFIED local_path invalid/missing ({exc})")
                else:
                    if not lp.is_file():
                        errors.append(f"{sid}: LOCAL_VERIFIED local_path is not a file: {local_rel}")
                    elif chash:
                        actual_hash = C.sha256_file(lp)
                        if actual_hash != chash:
                            errors.append(f"{sid}: content_hash mismatch for {local_rel}")
            if not chash:
                errors.append(f"{sid}: LOCAL_VERIFIED requires 64-hex content_hash")
            if estat not in ("READ_FULL", "READ_PARTIAL"):
                errors.append(f"{sid}: LOCAL_VERIFIED requires extraction_status READ_FULL or READ_PARTIAL (got {estat})")
            if not ev_loc:
                errors.append(f"{sid}: LOCAL_VERIFIED requires non-empty evidence_location")

        if vstat == "PARTIALLY_VERIFIED":
            # R1-06: require provenance, hash if local, readable extraction, evidence_location, and limitations
            if not url and not doi and not local_rel:
                errors.append(f"{sid}: PARTIALLY_VERIFIED requires valid provenance (url, doi, or local_path)")
            if local_rel:
                if not chash:
                    errors.append(f"{sid}: PARTIALLY_VERIFIED with local_path requires 64-hex content_hash")
                elif project_root is not None:
                    try:
                        lp = C.safe_resolve_within(project_root, local_rel, allow_missing=False)
                        if not lp.is_file() or C.sha256_file(lp) != chash:
                            errors.append(f"{sid}: PARTIALLY_VERIFIED local file missing or content_hash mismatch")
                    except Exception as exc:
                        errors.append(f"{sid}: PARTIALLY_VERIFIED local_path invalid ({exc})")
            if estat in ("OCR_REQUIRED", "EXTRACTION_FAILED", "EXTRACTION_UNAVAILABLE", "NOT_READ"):
                errors.append(f"{sid}: PARTIALLY_VERIFIED cannot have unreadable extraction_status '{estat}'")
            if not ev_loc:
                errors.append(f"{sid}: PARTIALLY_VERIFIED requires non-empty evidence_location")
            if not lims:
                errors.append(f"{sid}: PARTIALLY_VERIFIED requires limitations explaining unverified scope")

        if vstat == "CONFLICTING":
            cwith = src.get("conflict_with", [])
            if not lims:
                errors.append(f"{sid}: CONFLICTING source must explain conflict in limitations")
            if not isinstance(cwith, list) or not cwith:
                errors.append(f"{sid}: CONFLICTING source must populate non-empty conflict_with IDs")
            else:
                for ref_id in cwith:
                    if ref_id == sid:
                        errors.append(f"{sid}: self-conflict not allowed in conflict_with")
                    elif not isinstance(ref_id, str) or ref_id not in all_ids:
                        errors.append(f"{sid}: conflict_with references unknown source_id '{ref_id}'")
        elif src.get("conflict_with"):
            # Even on non-CONFLICTING records, forbid self-conflict (R1-11)
            for ref_id in src["conflict_with"]:
                if ref_id == sid:
                    errors.append(f"{sid}: self-conflict not allowed in conflict_with")
                elif not isinstance(ref_id, str) or ref_id not in all_ids:
                    errors.append(f"{sid}: conflict_with references unknown source_id '{ref_id}'")

        if vstat == "OUTDATED":
            warnings.append(f"{sid}: source marked OUTDATED ({src.get('version', '')})")
        if stype == "UNVERIFIED" and vstat in ("LOCAL_VERIFIED", "ONLINE_VERIFIED", "PARTIALLY_VERIFIED"):
            errors.append(f"{sid}: source_type UNVERIFIED cannot carry status {vstat}")
        if stype == "COMMUNITY_REFERENCE":
            warnings.append(f"{sid}: COMMUNITY_REFERENCE should be cross-checked with primary/official source")
        if vstat == "ABSTRACT_ONLY" and estat == "READ_FULL":
            errors.append(f"{sid}: ABSTRACT_ONLY contradicts extraction_status=READ_FULL")
        if estat == "READ_FULL" and mstat in ("NOT_READ", "METADATA_ONLY", "ABSTRACT_READ"):
            errors.append(f"{sid}: READ_FULL contradicts machine_extraction_status={mstat}")
        if not is_v1 and mstat == "NOT_APPLICABLE" and estat in ("READ_FULL", "READ_PARTIAL"):
            errors.append(f"{sid}: schema {schema_version} forbids {estat} with machine_extraction_status=NOT_APPLICABLE")
        if estat == "READ_FULL" and astat in ("UNAVAILABLE", "PAYWALLED", "FULL_TEXT_UNAVAILABLE"):
            errors.append(f"{sid}: READ_FULL contradicts access_status={astat}")
        total_p = src.get("total_pages")
        pages_r = src.get("pages_read") or []
        if total_p is not None and (type(total_p) is not int or total_p <= 0):
            errors.append(f"{sid}: invalid total_pages '{total_p}' (must be positive integer)")
        elif isinstance(total_p, int) and total_p > 0:
            bad_pr = [p for p in pages_r if type(p) is not int or p < 1 or p > total_p]
            if bad_pr:
                errors.append(f"{sid}: pages_read contains out-of-range page(s) for total_pages={total_p}: {bad_pr[:5]}")
            if estat in ("READ_FULL", "READ_PARTIAL") and not pages_r:
                errors.append(f"{sid}: {estat} with total_pages={total_p} requires non-empty pages_read")
        elif is_paginated_source(src) and total_p is None and estat in ("READ_FULL", "READ_PARTIAL"):
            warnings.append(f"{sid}: paginated source missing total_pages; cannot verify full page coverage")

        if project_root is not None and local_rel and local_rel.lower().endswith(".pdf"):
            try:
                lp_pdf = C.safe_resolve_within(project_root, local_rel, allow_missing=False)
                if lp_pdf.is_file():
                    pdf_meta = C.read_pdf_metadata_optional(lp_pdf)
                    actual_pgs = pdf_meta.get("page_count")
                    if pdf_meta.get("extraction_status") != "EXTRACTION_UNAVAILABLE" and type(actual_pgs) is int and actual_pgs > 0:
                        src["_actual_pdf_pages"] = actual_pgs
                        if type(total_p) is int and total_p > 0 and total_p != actual_pgs:
                            errors.append(
                                f"{sid}: declared total_pages={total_p} does not match actual PDF page_count={actual_pgs} for {local_rel}"
                            )
            except Exception:
                pass

        # Source authority & origin invariants (Local-First policy)
        if (sorig == "AI_GENERATED_ARTIFACT" or src.get("generated_by_ai")) and srole == "PRIMARY_USER_MATERIAL":
            errors.append(f"{sid}: AI_GENERATED_ARTIFACT cannot be promoted to PRIMARY_USER_MATERIAL")
        if sorig == "LOCAL_USER_PROVIDED":
            if str(src.get("downloaded_from_url") or "").strip():
                errors.append(f"{sid}: LOCAL_USER_PROVIDED contradicts non-empty downloaded_from_url")
            if vstat == "ONLINE_VERIFIED":
                errors.append(f"{sid}: LOCAL_USER_PROVIDED cannot have verification_status=ONLINE_VERIFIED")
            if not local_rel:
                errors.append(f"{sid}: LOCAL_USER_PROVIDED requires non-empty local_path")
            elif C.is_external_cache_path(local_rel):
                errors.append(f"{sid}: cached external path '{local_rel}' cannot claim source_origin=LOCAL_USER_PROVIDED")
            elif (
                project_root is not None
                and vstat not in ("LOCAL_VERIFIED", "PARTIALLY_VERIFIED", "REJECTED", "UNAVAILABLE")
            ):
                try:
                    lp = C.safe_resolve_within(project_root, local_rel, allow_missing=False)
                except Exception as exc:
                    errors.append(f"{sid}: LOCAL_USER_PROVIDED local_path invalid/missing ({exc})")
                else:
                    if not lp.is_file():
                        errors.append(f"{sid}: LOCAL_USER_PROVIDED local_path is not a file: {local_rel}")
                    elif chash and C.sha256_file(lp) != chash:
                        errors.append(f"{sid}: content_hash mismatch for {local_rel}")
        if sorig == "USER_DESIGNATED_PRIMARY_EXTERNAL" and src.get("user_designated_primary") is not True:
            errors.append(f"{sid}: USER_DESIGNATED_PRIMARY_EXTERNAL requires user_designated_primary=true")
        if sorig == "EXTERNAL_DOWNLOADED_LOCAL" and srole == "PRIMARY_USER_MATERIAL" and src.get("user_designated_primary") is not True:
            errors.append(f"{sid}: EXTERNAL_DOWNLOADED_LOCAL cannot be PRIMARY_USER_MATERIAL without user_designated_primary=true")
        if local_rel and C.is_external_cache_path(local_rel) and srole == "PRIMARY_USER_MATERIAL" and src.get("user_designated_primary") is not True:
            errors.append(f"{sid}: cached external document '{local_rel}' retains external origin and requires user_designated_primary=true for PRIMARY_USER_MATERIAL")
        if sorig == "EXTERNAL_REMOTE" and srole == "PRIMARY_USER_MATERIAL" and src.get("user_designated_primary") is not True:
            errors.append(f"{sid}: EXTERNAL_REMOTE cannot be PRIMARY_USER_MATERIAL without user_designated_primary=true")

        if is_safety_override_source(src):
            safety_override_source_ids.append(str(sid))
            warnings.append(f"{sid}: SAFETY_OVERRIDE_REQUIRED active; verified electrical/safety constraints override unsafe local guidance")
        if cstatus != "NONE" or vstat == "CONFLICTING" or src.get("conflict_with"):
            conflict_records.append(
                {
                    "source_id": str(sid),
                    "source_role": srole,
                    "authority_scope": ascope,
                    "conflict_status": cstatus,
                    "conflict_with": list(src.get("conflict_with") or []),
                    "limitations": C.redact_sensitive_text(lims),
                }
            )

        # Personal path & live secret privacy checks across all textual fields
        for p_field, p_kind in C.scan_recursive_privacy(raw_src):
            if p_kind == "personal_path":
                errors.append(f"{sid}: personal filesystem path detected in {p_field}")
            else:
                errors.append(f"{sid}: possible live secret detected in {p_field}")

        elig = evaluate_source_eligibility(src, schema_version=schema_version, allow_legacy_v1_compat=allow_legacy_v1_compat)
        eligibility_by_id[str(sid)] = elig
        ed = elig["effective_depth"]
        tr = elig["tier"]
        effective_depth_counts[ed] = effective_depth_counts.get(ed, 0) + 1
        eligibility_counts[tr] = eligibility_counts.get(tr, 0) + 1
        for dr in elig["reasons"]:
            if "downgraded" in dr or "capped" in dr:
                warnings.append(dr)

    substantive_ids = sorted(sid for sid, e in eligibility_by_id.items() if e["substantive_eligible"])
    eligible_work_groups = group_independent_works([sources_by_id[sid] for sid in substantive_ids])
    outdated_ids = sorted(sid for sid, s in sources_by_id.items() if s.get("verification_status") == "OUTDATED")
    conflicting_ids = sorted(sid for sid, s in sources_by_id.items() if s.get("verification_status") == "CONFLICTING")
    rejected_ids = sorted(sid for sid, s in sources_by_id.items() if s.get("verification_status") == "REJECTED")
    unavailable_ids = sorted(sid for sid, s in sources_by_id.items() if s.get("verification_status") == "UNAVAILABLE")
    primary_source_ids = sorted(sid for sid, s in sources_by_id.items() if s.get("source_role") == "PRIMARY_USER_MATERIAL")
    supplementary_source_ids = sorted(sid for sid, s in sources_by_id.items() if str(s.get("source_role") or "").startswith("SUPPLEMENTARY_"))
    eff_plan = plan_state if isinstance(plan_state, dict) else _load_plan_state_optional((project_root / ".domain-kb") if project_root is not None else None)
    active_gaps_by_id: dict[str, dict[str, Any]] = {}
    plan_topics: set[str] = set()
    if isinstance(eff_plan, dict):
        for g in eff_plan.get("knowledge_gaps") or []:
            if isinstance(g, dict) and str(g.get("gap_id") or "").strip():
                active_gaps_by_id[str(g["gap_id"]).strip()] = g
        lf_plan = eff_plan.get("local_foundation") or {}
        for pt in list(eff_plan.get("required_core_topics") or []) + list(lf_plan.get("required_primary_topics") or []):
            nt = _norm_topic(str(pt))
            if nt:
                plan_topics.add(nt)

    pri_set = set(primary_source_ids)
    pri_topics = {
        _norm_topic(str(t))
        for psid in primary_source_ids
        for t in (sources_by_id[psid].get("relevant_topics") or [])
        if _norm_topic(str(t))
    }
    anchor_topics = pri_topics | plan_topics
    unlinked_supplementary_source_ids: list[str] = []
    resolved_gap_links: dict[str, list[str]] = {}
    invalid_gap_links: dict[str, list[str]] = {}

    for sid in supplementary_source_ids:
        s_rec = sources_by_id[sid]
        sup_topics = {_norm_topic(str(t)) for t in (s_rec.get("supported_local_topics") or []) if _norm_topic(str(t))}
        rel_topics = {_norm_topic(str(t)) for t in (s_rec.get("relevant_topics") or []) if _norm_topic(str(t))}
        src_topics = sup_topics | rel_topics
        gap_ids = [str(g).strip() for g in (s_rec.get("knowledge_gap_ids") or []) if str(g).strip()]

        valid_gids: list[str] = []
        bad_gids: list[str] = []
        for gid in gap_ids:
            if not isinstance(eff_plan, dict) or gid not in active_gaps_by_id:
                bad_gids.append(f"unknown_gap_id:{gid}")
                warnings.append(
                    f"{sid}: UNRESOLVED_GAP_ID - knowledge_gap_id '{gid}' does not resolve to any gap in active research-state.json"
                )
                continue
            gap_entry = active_gaps_by_id[gid]
            gap_topic = _norm_topic(str(gap_entry.get("topic") or ""))
            gap_pri_ids = {str(x).strip() for x in (gap_entry.get("primary_source_ids") or []) if str(x).strip()}
            gap_type_s = str(gap_entry.get("gap_type") or "")
            gap_on_scope = bool(
                (not anchor_topics)
                or (gap_topic and _topic_overlaps(gap_topic, anchor_topics))
                or (gap_type_s == "MISSING_PREREQUISITE" and bool(gap_pri_ids & pri_set))
            )
            src_matches_gap = bool(gap_topic and _topic_overlaps(gap_topic, src_topics))
            if not gap_on_scope:
                bad_gids.append(f"off_scope_gap:{gid}")
                warnings.append(
                    f"{sid}: OFF_SCOPE_GAP_LINK - gap '{gid}' (topic='{gap_entry.get('topic', '')}') is not anchored to active plan/primary topics"
                )
            elif not src_matches_gap:
                bad_gids.append(f"gap_topic_mismatch:{gid}")
                warnings.append(
                    f"{sid}: GAP_TOPIC_MISMATCH - gap '{gid}' expects topic '{gap_entry.get('topic', '')}' which does not match source topics"
                )
            else:
                valid_gids.append(gid)
        if valid_gids:
            resolved_gap_links[sid] = valid_gids
        if bad_gids:
            invalid_gap_links[sid] = bad_gids

        valid_gap_ok = bool(valid_gids)
        if anchor_topics:
            topic_ok = bool(
                _topic_overlaps_any(sup_topics, anchor_topics)
                if sup_topics
                else _topic_overlaps_any(rel_topics, anchor_topics)
            )
        else:
            topic_ok = False
        conf_pris = set(s_rec.get("conflict_with") or []) & pri_set
        has_real_conflict = bool(
            conf_pris
            and (
                str(s_rec.get("conflict_status") or "NONE") != "NONE"
                or str(s_rec.get("verification_status") or "") == "CONFLICTING"
                or is_safety_override_source(s_rec)
            )
        )
        conf_pri_topics = {
            _norm_topic(str(t))
            for psid in conf_pris
            for t in (sources_by_id.get(psid, {}).get("relevant_topics") or [])
            if _norm_topic(str(t))
        }
        conflict_pri_ok = bool(
            has_real_conflict
            and (
                is_safety_override_source(s_rec)
                or _topic_overlaps_any(sup_topics if sup_topics else rel_topics, conf_pri_topics)
            )
        )

        if primary_source_ids:
            linked_ok = valid_gap_ok or topic_ok or conflict_pri_ok
        elif plan_topics:
            linked_ok = valid_gap_ok or topic_ok
        elif bad_gids and not topic_ok:
            linked_ok = False
        else:
            linked_ok = True

        if not linked_ok:
            unlinked_supplementary_source_ids.append(sid)
            warnings.append(
                f"{sid}: OFF_TOPIC_EXTERNAL_DRIFT - supplementary source introduces unrelated topics without valid topic link or resolved knowledge_gap_ids"
            )

    work_groups_out = {
        **work_groups,
        "eligible_source_to_work": eligible_work_groups["source_to_work"],
        "eligible_work_to_sources": eligible_work_groups["work_to_sources"],
        "eligible_independent_work_count": eligible_work_groups["independent_work_count"],
        "all_declared_independent_work_count": work_groups["independent_work_count"],
    }

    return {
        "valid": len(errors) == 0,
        "schema_version": schema_version,
        "source_count": len(sources),
        "type_counts": type_counts,
        "role_counts": role_counts,
        "origin_counts": origin_counts,
        "status_counts": status_counts,
        "effective_depth_counts": effective_depth_counts,
        "eligibility_counts": eligibility_counts,
        "independent_work_count": eligible_work_groups["independent_work_count"],
        "all_declared_work_count": work_groups["independent_work_count"],
        "work_groups": work_groups_out,
        "substantive_verified_source_ids": substantive_ids,
        "primary_source_ids": primary_source_ids,
        "supplementary_source_ids": supplementary_source_ids,
        "unlinked_supplementary_source_ids": unlinked_supplementary_source_ids,
        "resolved_gap_links": resolved_gap_links,
        "invalid_gap_links": invalid_gap_links,
        "safety_override_source_ids": sorted(set(safety_override_source_ids)),
        "conflict_records": conflict_records,
        "outdated_source_ids": outdated_ids,
        "conflicting_source_ids": conflicting_ids,
        "rejected_source_ids": rejected_ids,
        "unavailable_source_ids": unavailable_ids,
        "sources_by_id": sources_by_id,
        "eligibility_by_id": eligibility_by_id,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def _normalize_page_spec_separators(spec: str) -> str:
    norm = unicodedata.normalize("NFC", spec).strip()
    norm = _NON_PAGE_LOCATOR_BOUNDARY_RE.split(norm, maxsplit=1)[0]
    norm = norm.split("(", 1)[0].strip().rstrip(".,;")
    norm = re.sub(r"(?i)(?:^|\b)(?:đến|den|tới|toi|to)(?:\b|$)", "-", norm)
    norm = norm.replace("–", "-").replace("—", "-")
    norm = re.sub(r"(?i)(?:^|\b)(?:và|va|and)(?:\b|$)", ",", norm)
    norm = norm.replace("&", ",")
    norm = re.sub(r"\s*-\s*", "-", norm)
    return norm.strip()


def _parse_page_locators_from_text(text: str) -> tuple[list[int], list[str]]:
    norm = unicodedata.normalize("NFC", text)
    pages: list[int] = []
    errs: list[str] = []
    for m in _PAGE_INTENT_PREFIX_RE.finditer(norm):
        raw_spec = (m.group("spec") or "").strip()
        spec = _normalize_page_spec_separators(raw_spec)
        if not spec:
            errs.append(f"unparseable empty page locator near {m.group(0).strip()!r}")
            continue
        pgs, p_errs = _parse_int_pages(spec)
        pages.extend(pgs)
        errs.extend(p_errs)
    return pages, errs


def _parse_int_pages(val: Any) -> tuple[list[int], list[str]]:
    pages: list[int] = []
    errs: list[str] = []
    if val is None or isinstance(val, bool):
        return pages, errs
    if isinstance(val, int):
        if val <= 0:
            errs.append(f"non-positive page number {val}")
        else:
            pages.append(val)
        return pages, errs
    if isinstance(val, list):
        for item in val:
            sp, se = _parse_int_pages(item)
            pages.extend(sp)
            errs.extend(se)
        return pages, errs
    if isinstance(val, str):
        parts = val.split(",")
        if not any(p.strip() for p in parts):
            errs.append("empty page reference")
            return pages, errs
        for part in parts:
            s = part.strip()
            if not s:
                continue
            if re.match(r"^-?\d+$", s):
                n = int(s)
                if n <= 0:
                    errs.append(f"non-positive page number {n}")
                else:
                    pages.append(n)
            elif re.match(r"^-?\d+\s*[-–]\s*-?\d+$", s):
                a_s, b_s = re.split(r"\s*[-–]\s*", s, maxsplit=1)
                a, b = int(a_s), int(b_s)
                if a <= 0 or b < a:
                    errs.append(f"invalid page range '{s}'")
                elif b - a > 2000:
                    errs.append(f"unreasonably large page range '{s}'")
                else:
                    pages.extend(range(a, b + 1))
            else:
                errs.append(f"unparseable page reference '{s}'")
        return pages, errs
    return pages, [f"unsupported page field type {type(val).__name__}"]


_SECTION_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:section|sec\.?|chapter|ch\.?|slide)\s+([A-Za-z0-9_.-]*[A-Za-z0-9_-])",
    re.I,
)


def _norm_section_label(val: str) -> str:
    s = C.fold_vietnamese(str(val or "")).strip().rstrip(".,;:")
    s = re.sub(r"^(?:section|sec\.?|chapter|ch\.?|slide)\s+", "", s).strip().rstrip(".,;:")
    return re.sub(r"\s+", " ", s)


def _section_matches_read(ref: str, sections_read: list[str]) -> bool:
    nr = _norm_section_label(ref)
    if not nr:
        return True
    for sr in sections_read:
        ns = _norm_section_label(sr)
        if not ns:
            continue
        if nr == ns:
            return True
        if re.search(rf"(?<![a-z0-9_.-]){re.escape(nr)}(?![a-z0-9_.-])", ns):
            return True
    return False


def _validate_evidence_location(loc: Any, src: dict[str, Any]) -> list[str]:
    """Validate claim locator strictly: reject null/placeholder/unparseable/out-of-range/unread pages & sections (R2-09, Finding 02, R1-16)."""
    errs: list[str] = []
    referenced_pages: list[int] = []
    referenced_sections: list[str] = []
    has_structured_page = False
    if loc is None or isinstance(loc, bool):
        return ["missing or null evidence location"]
    if isinstance(loc, str):
        s = loc.strip()
        if s.lower() in _PLACEHOLDER_LOCATORS:
            return [f"missing/placeholder evidence location {loc!r}"]
        pgs, p_errs = _parse_page_locators_from_text(s)
        errs.extend(p_errs)
        referenced_pages.extend(pgs)
        if not is_paginated_source(src):
            for sm in _SECTION_REF_RE.finditer(s):
                referenced_sections.append(sm.group(0).strip())
    elif isinstance(loc, dict):
        meaningful = 0
        for k, v in loc.items():
            kl = str(k).strip().lower()
            if v is None or isinstance(v, bool):
                continue
            if kl in ("page", "pages", "trang"):
                if isinstance(v, str):
                    nf = unicodedata.normalize("NFC", v)
                    if _PAGE_INTENT_PREFIX_RE.search(nf):
                        pgs, p_errs = _parse_page_locators_from_text(nf)
                    else:
                        pgs, p_errs = _parse_int_pages(_normalize_page_spec_separators(nf))
                else:
                    pgs, p_errs = _parse_int_pages(v)
                errs.extend(p_errs)
                if pgs:
                    referenced_pages.extend(pgs)
                    has_structured_page = True
                    meaningful += 1
            elif kl in _LOCATOR_KEYS:
                if isinstance(v, (list, dict, tuple, set)):
                    if not v:
                        errs.append(f"empty container in structured location key '{kl}'")
                    elif isinstance(v, (list, tuple, set)) and any(x is not None and str(x).strip().lower() not in _PLACEHOLDER_LOCATORS for x in v):
                        meaningful += 1
                        if kl in ("section", "chapter", "slide"):
                            referenced_sections.extend(str(x).strip() for x in v if x is not None and str(x).strip())
                    else:
                        errs.append(f"structured location container '{kl}' lacks non-empty values")
                else:
                    sv = str(v).strip()
                    if sv.lower() not in _PLACEHOLDER_LOCATORS:
                        meaningful += 1
                        if kl in ("section", "chapter", "slide"):
                            referenced_sections.append(sv)
                    else:
                        errs.append(f"placeholder value in structured location key '{kl}'")
        if meaningful == 0 and not errs:
            errs.append("structured location missing non-empty locator field")
    else:
        return [f"unsupported location type {type(loc).__name__}"]

    total_p = src.get("total_pages")
    pages_r = src.get("pages_read") or []
    pages_r_set = {p for p in pages_r if type(p) is int}
    if referenced_pages:
        if type(total_p) is int and total_p > 0:
            over = [p for p in referenced_pages if p > total_p]
            if over:
                errs.append(f"location page {over[0]} exceeds total_pages={total_p}")
        if pages_r_set:
            unread = [p for p in referenced_pages if p not in pages_r_set]
            if unread:
                errs.append(f"location page {unread[0]} not present in source pages_read")
        elif (type(total_p) is int and total_p > 0) or is_paginated_source(src):
            errs.append(f"location cites page {referenced_pages[0]} while source pages_read is empty")
    if referenced_sections and (not is_paginated_source(src) or not has_structured_page):
        est = str(src.get("extraction_status") or "")
        mst = str(src.get("machine_extraction_status") or "")
        secs_read = [str(x).strip() for x in (src.get("sections_read") or []) if str(x).strip()]
        if est == "READ_PARTIAL" or mst == "READ_PARTIAL":
            if not secs_read:
                errs.append(f"location section '{referenced_sections[0]}' cited while READ_PARTIAL source sections_read is empty")
            else:
                for sref in referenced_sections:
                    if not _section_matches_read(sref, secs_read):
                        errs.append(f"location section '{sref}' not present in source sections_read")
    return errs


def _normalize_rq_keys(raw_rq: str) -> list[str]:
    s = str(raw_rq or "").strip()
    if not s:
        return []
    keys: list[str] = []
    m = _RQ_ID_PREFIX_RE.match(s)
    if m:
        keys.append(re.sub(r"[-_]", "", m.group(1)).upper())
    full = re.sub(r"\s+", " ", C.fold_vietnamese(s)).strip()
    if full and full not in keys:
        keys.append(full)
    return keys


def _canonical_location_key(loc: Any) -> str:
    if isinstance(loc, dict):
        return json.dumps(loc, sort_keys=True, ensure_ascii=False)
    return re.sub(r"\s+", " ", C.fold_vietnamese(str(loc or ""))).strip()


def validate_claims_data(
    claims_data: Any,
    sources_by_id: dict[str, dict[str, Any]],
    eligibility_by_id: dict[str, dict[str, Any]],
    work_groups: dict[str, Any],
    *,
    kb_dir: Path | None = None,
    plan_state: dict[str, Any] | None = None,
    unlinked_supplementary_source_ids: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Mechanically validate claims.json provenance, evidence eligibility, deduplication, RQ coverage, and safety gates."""
    if not isinstance(claims_data, dict) or not isinstance(claims_data.get("claims"), list):
        return {
            "valid": False,
            "claim_count": 0,
            "supported_claim_count": 0,
            "supported_substantive_claim_count": 0,
            "distinct_supported_substantive_claim_count": 0,
            "distinct_completion_eligible_substantive_claim_count": 0,
            "duplicate_claim_ids": [],
            "off_topic_claim_ids": [],
            "misattributed_to_local_count": 0,
            "rq_to_distinct_claims": {},
            "completion_eligible_rq_to_distinct_claims": {},
            "ungrounded_claim_ids": [],
            "status_counts": {},
            "error_count": 1,
            "warning_count": 0,
            "errors": ["claims.json must be a JSON object with a 'claims' array"],
            "warnings": [],
            "claims_summary": [],
            "mechanical_checks_scope": MECHANICAL_CHECKS_SCOPE,
            "semantic_entailment_note": SEMANTIC_ENTAILMENT_NOTE,
        }

    errors: list[str] = []
    warnings: list[str] = []
    seen_claim_ids: set[str] = set()
    status_counts: dict[str, int] = {}
    claims_summary: list[dict[str, Any]] = []
    ungrounded_claim_ids: list[str] = []
    duplicate_claim_ids: list[str] = []
    off_topic_claim_ids: list[str] = []
    rq_to_distinct_claims: dict[str, list[str]] = {}
    completion_eligible_rq_to_distinct_claims: dict[str, list[str]] = {}
    seen_ev_sigs: dict[tuple[Any, ...], str] = {}
    seen_work_sigs: dict[tuple[Any, ...], str] = {}
    supported_claim_count = 0
    supported_substantive_claim_count = 0
    distinct_supported_substantive_claim_count = 0
    distinct_completion_eligible_substantive_claim_count = 0
    misattributed_to_local_count = 0
    conflicts_md_exists = bool(kb_dir and (kb_dir / "conflicts.md").is_file())
    eff_plan = plan_state if isinstance(plan_state, dict) else _load_plan_state_optional(kb_dir)
    active_gaps_by_id = {
        str(g.get("gap_id") or "").strip(): g
        for g in (eff_plan.get("knowledge_gaps") or [])
        if isinstance(g, dict) and str(g.get("gap_id") or "").strip()
    } if isinstance(eff_plan, dict) else {}
    active_gap_ids = set(active_gaps_by_id.keys())
    plan_anchor_topics: set[str] = set()
    if isinstance(eff_plan, dict):
        lf_plan = eff_plan.get("local_foundation") or {}
        for pt in list(eff_plan.get("required_core_topics") or []) + list(lf_plan.get("required_primary_topics") or []):
            nt = _norm_topic(str(pt))
            if nt:
                plan_anchor_topics.add(nt)
    for src_item in sources_by_id.values():
        if src_item.get("source_role") == "PRIMARY_USER_MATERIAL":
            for rt in src_item.get("relevant_topics") or []:
                nt = _norm_topic(str(rt))
                if nt:
                    plan_anchor_topics.add(nt)
    pri_sid_set = {sid for sid, src_item in sources_by_id.items() if src_item.get("source_role") == "PRIMARY_USER_MATERIAL"}
    unlinked_set = {str(s).strip() for s in (unlinked_supplementary_source_ids or ()) if str(s).strip()}

    for idx, clm in enumerate(claims_data["claims"]):
        if not isinstance(clm, dict):
            errors.append(f"claims[{idx}]: entry must be a JSON object")
            continue
        cid = str(clm.get("claim_id") or f"index:{idx}")
        if not CLAIM_ID_RE.match(cid):
            errors.append(f"{cid}: invalid claim_id syntax")
        elif cid in seen_claim_ids:
            errors.append(f"{cid}: duplicate claim_id")
        seen_claim_ids.add(cid)

        ccat = str(clm.get("claim_category") or "GENERAL_CONCEPT")
        if ccat not in CLAIM_CATEGORIES:
            errors.append(f"{cid}: invalid claim_category '{ccat}'")
        ctype = str(clm.get("claim_type") or "").strip().upper()
        if not ctype:
            ctype = "VERIFIED_FACT"
        elif ctype not in CLAIM_TYPES:
            errors.append(f"{cid}: unknown claim_type '{ctype}'")
        ctext = str(clm.get("claim_text") or clm.get("claim") or "").strip()
        if not ctext:
            errors.append(f"{cid}: empty claim_text")

        rq_ids = [str(r).strip() for r in (clm.get("research_question_ids") or clm.get("research_questions") or []) if str(r).strip()]
        sup_local_topics = [str(t).strip() for t in (clm.get("supported_local_topics") or []) if str(t).strip()]
        gap_ids = [str(g).strip() for g in (clm.get("knowledge_gap_ids") or []) if str(g).strip()]
        decl_pri_ids = [str(s).strip() for s in (clm.get("primary_source_ids") or []) if str(s).strip()]
        decl_sup_ids = [str(s).strip() for s in (clm.get("supplementary_source_ids") or []) if str(s).strip()]
        raw_dist_tag = clm.get("distinction_tag")
        dist_tag = raw_dist_tag.strip() if isinstance(raw_dist_tag, str) else ""

        # Normalize paired evidence OR flat source_ids + evidence_locations
        ev_items: list[dict[str, Any]] = []
        if "evidence" in clm:
            if not isinstance(clm["evidence"], list):
                errors.append(f"{cid}: evidence must be an array")
            else:
                for e in clm["evidence"]:
                    if isinstance(e, dict):
                        ev_items.append(e)
                    else:
                        errors.append(f"{cid}: evidence entry must be an object")
        if not ev_items and ("source_ids" in clm):
            sids = clm.get("source_ids") or []
            locs = clm.get("evidence_locations") or []
            s_lvl = str(clm.get("support_level") or clm.get("verification_status") or "UNVERIFIED")
            for i_s, sid in enumerate(sids):
                loc = locs[i_s] if i_s < len(locs) else None
                ev_items.append({"source_id": sid, "location": loc, "support_level": s_lvl})

        clm_errors: list[str] = []
        for p_field, p_kind in C.scan_recursive_privacy(clm):
            if p_kind == "personal_path":
                clm_errors.append(f"{cid}: personal filesystem path detected in {p_field}")
            else:
                clm_errors.append(f"{cid}: possible live secret detected in {p_field}")
        eligible_supporting_works: set[str] = set()
        supporting_source_ids: list[str] = []
        cited_sids: list[str] = []

        has_unresolved_gap = False
        if gap_ids:
            for gid in gap_ids:
                if eff_plan is None or gid not in active_gap_ids:
                    has_unresolved_gap = True
                    warnings.append(f"{cid}: UNRESOLVED_GAP_ID - claim references unknown knowledge_gap_id '{gid}'")
                else:
                    gap_entry = active_gaps_by_id[gid]
                    gap_topic = _norm_topic(str(gap_entry.get("topic") or ""))
                    gap_pri_ids = {str(x).strip() for x in (gap_entry.get("primary_source_ids") or []) if str(x).strip()}
                    gap_type_s = str(gap_entry.get("gap_type") or "")
                    gap_on_scope = bool(
                        (not plan_anchor_topics)
                        or (gap_topic and _topic_overlaps(gap_topic, plan_anchor_topics))
                        or (gap_type_s == "MISSING_PREREQUISITE" and bool(gap_pri_ids & pri_sid_set))
                    )
                    if not gap_on_scope:
                        has_unresolved_gap = True
                        warnings.append(f"{cid}: OFF_SCOPE_GAP_LINK - claim references off-scope gap '{gid}'")

        if "distinction_tag" in clm and raw_dist_tag is not None:
            if type(raw_dist_tag) is not str:
                clm_errors.append(
                    f"{cid}: distinction_tag must be a string (got {type(raw_dist_tag).__name__})"
                )
            elif not dist_tag or dist_tag not in C.LOCAL_FIRST_DISTINCTION_TAGS:
                clm_errors.append(
                    f"{cid}: invalid distinction_tag '{dist_tag}' (expected one of {C.LOCAL_FIRST_DISTINCTION_TAGS})"
                )

        if ctype not in CLAIM_TYPES:
            clm_errors.append(f"{cid}: invalid claim_type '{ctype}'")
        if not ev_items and ctype in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT"):
            clm_errors.append(f"{cid}: {ctype} has zero evidence entries")

        for psid in decl_pri_ids:
            if psid not in sources_by_id:
                clm_errors.append(f"{cid}: primary_source_ids references unknown source_id '{psid}'")
            elif not is_valid_primary_source(sources_by_id[psid]):
                clm_errors.append(f"{cid}: primary_source_ids contains non-primary source '{psid}' (role={sources_by_id[psid].get('source_role')})")
                misattributed_to_local_count += 1
        for ssid in decl_sup_ids:
            if ssid not in sources_by_id:
                clm_errors.append(f"{cid}: supplementary_source_ids references unknown source_id '{ssid}'")
            elif not str(sources_by_id[ssid].get("source_role") or "").startswith("SUPPLEMENTARY_"):
                clm_errors.append(
                    f"{cid}: supplementary_source_ids contains non-supplementary source '{ssid}' (role={sources_by_id[ssid].get('source_role')})"
                )

        all_primary_ev = bool(ev_items)
        for ev in ev_items:
            sid = str(ev.get("source_id") or "")
            cited_sids.append(sid)
            loc = ev.get("location")
            s_lvl = str(ev.get("support_level") or "UNVERIFIED").upper()
            ev_hash = str(ev.get("source_content_hash") or "").strip().lower()

            if s_lvl not in SUPPORT_LEVELS:
                clm_errors.append(f"{cid}: invalid support_level '{s_lvl}'")
            if sid not in sources_by_id:
                clm_errors.append(f"{cid}: unknown source_id '{sid}'")
                all_primary_ev = False
                continue

            src = sources_by_id[sid]
            elig = eligibility_by_id[sid]
            if not is_valid_primary_source(src):
                all_primary_ev = False

            for le in _validate_evidence_location(loc, src):
                clm_errors.append(f"{cid}/{sid}: {le}")

            # Hash staleness check (R1-16)
            live_hash = str(src.get("content_hash") or "").strip().lower()
            if ev_hash and live_hash and ev_hash != live_hash:
                clm_errors.append(f"{cid}/{sid}: stale source_content_hash ({ev_hash[:12]} != {live_hash[:12]})")

            # Support level consistency
            if s_lvl in ("UNSUPPORTED", "CONTRADICTED", "UNVERIFIED") and ctype in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT"):
                clm_errors.append(f"{cid}/{sid}: support_level '{s_lvl}' cannot back {ctype}")

            # Unsafe local/overridden instruction gate (R1-08: independent of claim_category!)
            if (
                ccat in SUBSTANTIVE_CLAIM_CATEGORIES
                and ctype in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT")
                and is_safety_override_source(src)
                and str(src.get("authority_scope") or "") != "SAFETY_CONSTRAINT"
            ):
                clm_errors.append(
                    f"{cid}/{sid}: unsafe overridden instruction cannot be marked {ctype} when safety override is active"
                )

            # Category vs Source Eligibility Matrix check
            allowed_cats = elig["allowed_claim_categories"]
            if ccat not in allowed_cats:
                clm_errors.append(
                    f"{cid}/{sid}: source tier '{elig['tier']}' ({src.get('source_type')}, {elig['effective_depth']}) "
                    f"not eligible for claim_category '{ccat}'"
                )
            elif ccat == "HISTORICAL_BACKGROUND" and src.get("verification_status") == "OUTDATED" and not src.get("historical_use_only"):
                clm_errors.append(f"{cid}/{sid}: OUTDATED source requires historical_use_only=true")
            elif ccat == "DISPUTED_CONFLICT":
                if ctype == "VERIFIED_FACT":
                    clm_errors.append(f"{cid}/{sid}: DISPUTED_CONFLICT claim cannot be labeled VERIFIED_FACT")
                if kb_dir is not None and not conflicts_md_exists:
                    warnings.append(f"{cid}/{sid}: DISPUTED_CONFLICT present while .domain-kb/conflicts.md is missing")
            else:
                if s_lvl in ("DIRECTLY_SUPPORTED", "PARTIALLY_SUPPORTED", "DERIVED"):
                    work_id = work_groups.get("source_to_work", {}).get(sid, sid)
                    eligible_supporting_works.add(work_id)
                    if sid not in supporting_source_ids:
                        supporting_source_ids.append(sid)

        if dist_tag == "[PRIMARY MATERIAL]" and ev_items and not all_primary_ev:
            clm_errors.append(f"{cid}: distinction_tag [PRIMARY MATERIAL] requires all cited evidence to have valid primary authority")
            misattributed_to_local_count += 1

        # Require at least one eligible supporting work for substantive verified claims
        if ccat in SUBSTANTIVE_CLAIM_CATEGORIES and ctype in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT") and not eligible_supporting_works:
            clm_errors.append(f"{cid}: no eligible supporting source work for {ccat}")

        if ccat in HIGH_RIGOR_CATEGORIES and len(eligible_supporting_works) == 1 and len(set(cited_sids)) > 1:
            warnings.append(f"{cid}: multiple cited IDs collapse to 1 independent work ({next(iter(eligible_supporting_works))})")

        has_adverse_support = any(
            str(e.get("support_level") or "").upper() in ("CONTRADICTED", "UNSUPPORTED", "UNVERIFIED")
            for e in ev_items
        )
        redacted_clm_errors = [C.redact_sensitive_text(e) for e in clm_errors]
        is_valid_claim = len(redacted_clm_errors) == 0
        errors.extend(redacted_clm_errors)
        is_dup = False
        dup_of: str | None = None
        completion_eligible = False

        if not is_valid_claim:
            st_label = "REJECTED_OR_INSUFFICIENT"
            is_supported = False
        elif ctype in ("UNVERIFIED", "HYPOTHESIS") or (
            ctype == "ASSUMPTION" and (not ev_items or has_adverse_support or not eligible_supporting_works)
        ) or (
            not ev_items and ctype != "PROJECT_POLICY"
        ) or (
            not eligible_supporting_works and ctype not in ("PROJECT_POLICY", "ASSUMPTION", "DISPUTED_CONFLICT")
        ):
            st_label = "UNGROUNDED_NONFACT"
            ungrounded_claim_ids.append(cid)
            is_supported = False
        elif ctype == "PROJECT_POLICY" and (not ev_items or not eligible_supporting_works):
            st_label = "POLICY_RECORDED"
            is_supported = False
        elif ctype == "DISPUTED_CONFLICT":
            st_label = "DISPUTED"
            ungrounded_claim_ids.append(cid)
            is_supported = False
        else:
            st_label = "SUPPORTED"
            supported_claim_count += 1
            is_supported = True
            if eligible_supporting_works and ccat in SUBSTANTIVE_CLAIM_CATEGORIES and ctype in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT", "INFERENCE"):
                norm_text = re.sub(r"\s+", " ", C.fold_vietnamese(ctext)).strip()
                ev_sig = (
                    norm_text,
                    tuple(
                        sorted(
                            (
                                str(e.get("source_id") or ""),
                                _canonical_location_key(e.get("location")),
                                str(e.get("support_level") or "").upper(),
                            )
                            for e in ev_items
                        )
                    ),
                )
                work_sig = (norm_text, tuple(sorted(eligible_supporting_works)))
                if ev_sig in seen_ev_sigs:
                    is_dup = True
                    dup_of = seen_ev_sigs[ev_sig]
                elif work_sig in seen_work_sigs:
                    is_dup = True
                    dup_of = seen_work_sigs[work_sig]
                else:
                    seen_ev_sigs[ev_sig] = cid
                    seen_work_sigs[work_sig] = cid

                if is_dup:
                    duplicate_claim_ids.append(cid)
                    warnings.append(f"{cid}: duplicate evidence/claim copy of {dup_of}; excluded from distinct coverage counts")
                else:
                    supported_substantive_claim_count += 1
                    distinct_supported_substantive_claim_count += 1
                    on_topic_supporting = [sid for sid in supporting_source_ids if sid not in unlinked_set]
                    completion_eligible = bool(on_topic_supporting) and not has_unresolved_gap
                    if not completion_eligible:
                        off_topic_claim_ids.append(cid)
                        warnings.append(
                            f"{cid}: relies solely on unlinked/off-topic supplementary source(s) or unresolved gap_id; excluded from completion coverage"
                        )
                    else:
                        distinct_completion_eligible_substantive_claim_count += 1
                    for rq_raw in rq_ids:
                        for rq_k in _normalize_rq_keys(rq_raw):
                            rq_to_distinct_claims.setdefault(rq_k, [])
                            if cid not in rq_to_distinct_claims[rq_k]:
                                rq_to_distinct_claims[rq_k].append(cid)
                            if completion_eligible:
                                completion_eligible_rq_to_distinct_claims.setdefault(rq_k, [])
                                if cid not in completion_eligible_rq_to_distinct_claims[rq_k]:
                                    completion_eligible_rq_to_distinct_claims[rq_k].append(cid)

        status_counts[st_label] = status_counts.get(st_label, 0) + 1
        claims_summary.append(
            {
                "claim_id": cid,
                "claim_category": ccat,
                "claim_type": ctype,
                "claim_text": C.redact_sensitive_text(ctext),
                "eligible": is_supported,
                "completion_eligible": completion_eligible,
                "claim_status": st_label,
                "is_duplicate_evidence": is_dup,
                "duplicate_of": dup_of,
                "research_question_ids": rq_ids,
                "supported_local_topics": sup_local_topics,
                "knowledge_gap_ids": gap_ids,
                "primary_source_ids": decl_pri_ids,
                "supplementary_source_ids": decl_sup_ids,
                "supporting_source_ids": list(supporting_source_ids),
                "distinction_tag": dist_tag,
                "independent_work_count": len(eligible_supporting_works),
                "cited_source_ids": cited_sids,
                "errors": redacted_clm_errors,
            }
        )

    return {
        "valid": len(errors) == 0,
        "claim_count": len(claims_data["claims"]),
        "supported_claim_count": supported_claim_count,
        "supported_substantive_claim_count": supported_substantive_claim_count,
        "distinct_supported_substantive_claim_count": distinct_supported_substantive_claim_count,
        "distinct_completion_eligible_substantive_claim_count": distinct_completion_eligible_substantive_claim_count,
        "duplicate_claim_ids": duplicate_claim_ids,
        "off_topic_claim_ids": off_topic_claim_ids,
        "misattributed_to_local_count": misattributed_to_local_count,
        "rq_to_distinct_claims": rq_to_distinct_claims,
        "completion_eligible_rq_to_distinct_claims": completion_eligible_rq_to_distinct_claims,
        "ungrounded_claim_ids": ungrounded_claim_ids,
        "status_counts": status_counts,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "claims_summary": claims_summary,
        "mechanical_checks_scope": MECHANICAL_CHECKS_SCOPE,
        "semantic_entailment_note": SEMANTIC_ENTAILMENT_NOTE,
    }


def evaluate_dimensions_and_readiness(
    reg_res: dict[str, Any],
    claims_res: dict[str, Any] | None = None,
    *,
    skill_validation_valid: bool | None = None,
    checked_skills: int | None = None,
    project_root_checked: bool = True,
) -> tuple[dict[str, str], str]:
    """Compute all 10 separate evidence dimensions and conservative readiness state."""
    src_cnt = int(reg_res.get("source_count", 0))
    valid_reg = bool(reg_res.get("valid", False))
    subs_cnt = len(reg_res.get("substantive_verified_source_ids", []))
    outdated_cnt = len(reg_res.get("outdated_source_ids", []))
    conflicting_cnt = len(reg_res.get("conflicting_source_ids", []))
    unavail_cnt = len(reg_res.get("unavailable_source_ids", []))
    sources_by_id = reg_res.get("sources_by_id", {})
    elig_by_id = reg_res.get("eligibility_by_id", {})

    structural_validity = "PASS" if valid_reg and (skill_validation_valid is not False) else "FAIL"

    if src_cnt == 0:
        source_accessibility = "UNKNOWN"
    elif unavail_cnt == src_cnt:
        source_accessibility = "UNAVAILABLE"
    elif unavail_cnt > 0 or any(s.get("access_status") in ("PAYWALLED", "FULL_TEXT_UNAVAILABLE", "OFFLINE_UNCHECKED") for s in sources_by_id.values()):
        source_accessibility = "PARTIAL"
    else:
        source_accessibility = "PASS"

    if src_cnt == 0:
        source_authenticity = "UNKNOWN"
    elif not valid_reg:
        source_authenticity = "FAIL"
    elif not project_root_checked and any(s.get("verification_status") == "LOCAL_VERIFIED" for s in sources_by_id.values()):
        source_authenticity = "DECLARED_LOCAL_UNHASHED"
    elif subs_cnt > 0 and all(
        sources_by_id[sid].get("verification_status") == "LOCAL_VERIFIED"
        for sid in reg_res.get("substantive_verified_source_ids", [])
    ):
        source_authenticity = "HASH_MATCHED_LOCAL"
    else:
        source_authenticity = "DECLARED_PROVENANCE_ONLY"

    depths = {e.get("effective_depth") for e in elig_by_id.values()}
    if src_cnt == 0:
        extraction_depth = "NOT_ASSESSED"
    elif subs_cnt == 0:
        if "EXTRACTED_UNREVIEWED" in depths:
            extraction_depth = "EXTRACTED_UNREVIEWED"
        elif "OCR_REQUIRED" in depths:
            extraction_depth = "OCR_REQUIRED"
        elif "ABSTRACT_REVIEWED" in depths:
            extraction_depth = "ABSTRACT_ONLY"
        else:
            extraction_depth = "METADATA_ONLY"
    elif depths <= {"FULL_REVIEWED"}:
        extraction_depth = "FULL"
    else:
        extraction_depth = "PARTIAL"

    unlinked_set = set(reg_res.get("unlinked_supplementary_source_ids") or [])
    on_topic_subs_cnt = len([sid for sid in reg_res.get("substantive_verified_source_ids", []) if sid not in unlinked_set])
    if src_cnt == 0 or subs_cnt == 0 or on_topic_subs_cnt == 0:
        evidence_sufficiency = "INSUFFICIENT"
    elif outdated_cnt > 0 or conflicting_cnt > 0 or unavail_cnt > 0:
        evidence_sufficiency = "PARTIAL"
    else:
        evidence_sufficiency = "PASS"

    supported_cnt = int(claims_res.get("supported_claim_count", 0)) if claims_res else 0
    raw_sub_cnt = int(claims_res.get("distinct_supported_substantive_claim_count", 0)) if claims_res else 0
    comp_sub_cnt = int(claims_res.get("distinct_completion_eligible_substantive_claim_count", 0)) if claims_res else 0
    ungrounded_cnt = len(claims_res.get("ungrounded_claim_ids", [])) if claims_res else 0
    only_non_substantive_facts = bool(
        claims_res
        and comp_sub_cnt == 0
        and any(
            c.get("eligible") and c.get("claim_category") in ("BIBLIOGRAPHIC", "OVERVIEW")
            for c in claims_res.get("claims_summary", [])
        )
    )
    if claims_res is None:
        claim_grounding = "NOT_ASSESSED"
    elif (
        not claims_res.get("valid", False)
        or (claims_res.get("claim_count", 0) > 0 and (supported_cnt == 0 or comp_sub_cnt == 0))
        or (raw_sub_cnt > 0 and comp_sub_cnt == 0)
        or only_non_substantive_facts
    ):
        claim_grounding = "INSUFFICIENT"
    elif claims_res.get("claim_count", 0) == 0:
        claim_grounding = "NOT_ASSESSED"
    elif ungrounded_cnt > 0 or bool(claims_res.get("off_topic_claim_ids")):
        claim_grounding = "PARTIAL_WITH_UNGROUNDED"
    else:
        claim_grounding = "MECHANICALLY_VERIFIED"

    if conflicting_cnt > 0 or bool(reg_res.get("conflict_records")):
        conflict_status = "CONFLICT_PRESENT"
    elif src_cnt == 0:
        conflict_status = "NOT_ASSESSED"
    else:
        conflict_status = "NO_CONFLICT_DECLARED"

    active_versions = [
        str(s.get("version") or "").strip().lower()
        for s in sources_by_id.values()
        if s.get("verification_status") not in ("OUTDATED", "REJECTED", "UNAVAILABLE")
    ]
    if src_cnt == 0:
        freshness = "UNKNOWN"
    elif outdated_cnt == src_cnt:
        freshness = "OUTDATED"
    elif outdated_cnt > 0:
        freshness = "MIXED_WITH_OUTDATED"
    elif any(v in _UNPINNED_VERSIONS for v in active_versions):
        freshness = "UNPINNED_VERSIONS"
    else:
        freshness = "DECLARED_PINNED_NO_LIVE_CHECK"

    if skill_validation_valid is False or structural_validity == "FAIL":
        knowledge_quality = "FAIL"
    elif checked_skills == 0:
        knowledge_quality = "NOT_ASSESSED"
    elif subs_cnt == 0 or claim_grounding == "INSUFFICIENT":
        knowledge_quality = "INSUFFICIENT"
    elif claim_grounding == "MECHANICALLY_VERIFIED" and extraction_depth in ("FULL", "PARTIAL") and conflict_status == "NO_CONFLICT_DECLARED":
        knowledge_quality = "PASS_MECHANICAL"
    else:
        knowledge_quality = "PARTIAL"

    # Readiness rollup (conservative, non-compensatory)
    if (
        structural_validity == "FAIL"
        or subs_cnt == 0
        or on_topic_subs_cnt == 0
        or claim_grounding == "INSUFFICIENT"
        or (claims_res is not None and not claims_res.get("valid", False))
        or skill_validation_valid is False
    ):
        readiness = "NOT_READY"
    elif checked_skills == 0:
        readiness = "NOT_ASSESSED"
    elif (
        claim_grounding in ("NOT_ASSESSED", "PARTIAL_WITH_UNGROUNDED")
        or extraction_depth in ("PARTIAL", "EXTRACTED_UNREVIEWED", "METADATA_ONLY", "ABSTRACT_ONLY", "OCR_REQUIRED")
        or conflict_status == "CONFLICT_PRESENT"
        or freshness in ("UNKNOWN", "OUTDATED", "MIXED_WITH_OUTDATED", "UNPINNED_VERSIONS")
        or source_accessibility != "PASS"
        or "LEGACY_FULL_UNSPECIFIED" in depths
        or "LEGACY_PARTIAL_UNSPECIFIED" in depths
        or not project_root_checked
    ):
        readiness = "READY_WITH_LIMITATIONS"
    else:
        readiness = "READY"

    dims = {
        "structural_validity": structural_validity,
        "source_accessibility": source_accessibility,
        "source_authenticity": source_authenticity,
        "extraction_depth": extraction_depth,
        "evidence_sufficiency": evidence_sufficiency,
        "claim_grounding": claim_grounding,
        "conflict_status": conflict_status,
        "freshness": freshness,
        "knowledge_quality": knowledge_quality,
        "readiness": readiness,
    }
    return dims, readiness


def load_registry_and_claims(
    kb_dir: Path,
    project_root: Path | None = None,
    *,
    plan_state: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[str]]:
    """Safely load and validate source-registry.json and optional claims.json without swallowing errors."""
    errors: list[str] = []
    reg_res: dict[str, Any] | None = None
    claims_res: dict[str, Any] | None = None
    eff_plan = plan_state if isinstance(plan_state, dict) else _load_plan_state_optional(kb_dir)
    reg_path = kb_dir / "source-registry.json"
    if os.path.lexists(reg_path):
        if C.is_reparse_point(reg_path) or not reg_path.is_file():
            errors.append("Unsafe source-registry.json (symlink/reparse or non-file)")
            return None, None, errors
        try:
            reg_data = json.loads(reg_path.read_text(encoding="utf-8"))
            reg_res = validate_source_registry_data(reg_data, project_root=project_root, plan_state=eff_plan)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"Corrupt or unreadable source-registry.json: {exc}")
            return None, None, errors

    claims_path = kb_dir / "claims.json"
    if os.path.lexists(claims_path):
        if C.is_reparse_point(claims_path) or not claims_path.is_file():
            errors.append("Unsafe claims.json (symlink/reparse or non-file)")
        elif reg_res is None:
            errors.append("claims.json present without source-registry.json")
        else:
            try:
                cdata = json.loads(claims_path.read_text(encoding="utf-8"))
                claims_res = validate_claims_data(
                    cdata,
                    reg_res["sources_by_id"],
                    reg_res["eligibility_by_id"],
                    reg_res["work_groups"],
                    kb_dir=kb_dir,
                    plan_state=eff_plan,
                    unlinked_supplementary_source_ids=reg_res.get("unlinked_supplementary_source_ids", []),
                )
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                errors.append(f"Corrupt or unreadable claims.json: {exc}")
    return reg_res, claims_res, errors
