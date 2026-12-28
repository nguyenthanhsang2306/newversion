"""Leakage-free claim-level evidence verification supporting 8 V5.2 statuses and trace records (<25 KB, stdlib)."""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any

V52_CLAIM_STATUSES: tuple[str, ...] = (
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "CONTRADICTED",
    "INSUFFICIENT_EVIDENCE",
    "SOURCE_UNAVAILABLE",
    "DERIVED",
    "ASSUMPTION",
    "UNVERIFIED",
)

LEGACY_TO_V52_STATUS: dict[str, str] = {
    "DIRECTLY_SUPPORTED": "SUPPORTED",
    "PARTIALLY_SUPPORTED": "PARTIALLY_SUPPORTED",
    "CONTRADICTED": "CONTRADICTED",
    "DERIVED": "DERIVED",
    "UNSUPPORTED": "UNVERIFIED",
    "UNVERIFIED": "UNVERIFIED",
    "INFERRED": "PARTIALLY_SUPPORTED",
}

# Exact-case SI scale map: m != M, u != m!
_UNIT_SCALE: dict[str, tuple[str, float]] = {
    "uV": ("V", 1e-6), "mV": ("V", 1e-3), "V": ("V", 1.0), "kV": ("V", 1e3),
    "nA": ("A", 1e-9), "uA": ("A", 1e-6), "mA": ("A", 1e-3), "A": ("A", 1.0),
    "mOhm": ("Ohm", 1e-3), "Ohm": ("Ohm", 1.0), "kOhm": ("Ohm", 1e3), "MOhm": ("Ohm", 1e6), "GOhm": ("Ohm", 1e9),
    "mHz": ("Hz", 1e-3), "Hz": ("Hz", 1.0), "kHz": ("Hz", 1e3), "MHz": ("Hz", 1e6), "GHz": ("Hz", 1e9),
    "ps": ("s", 1e-12), "ns": ("s", 1e-9), "us": ("s", 1e-6), "ms": ("s", 1e-3), "s": ("s", 1.0),
    "%": ("%", 1.0),
}

# Matched case-sensitively after normalizing micro signs (U+00B5, U+03BC) -> 'u' and Omega -> 'Ohm'.
_NUM_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(-?\d+(?:\.\d+)?)\s*(uV|mV|kV|V|nA|uA|mA|A|MHz|mHz|kHz|GHz|Hz|mOhm|kOhm|MOhm|GOhm|Ohm|ps|ns|us|ms|s)\b"
)

_BROAD_SCOPE_RE = re.compile(
    r"\b(?:across\s+all\s+benchmarks|all\s+benchmarks|every\s+dataset|universally|with\s+statistical\s+significance)\b",
    re.I,
)
_NARROW_SOURCE_RE = re.compile(r"\b(?:on\s+seed\s+\d+|seed\s*=\s*\d+|single\s+seed|n\s*=\s*1)\b", re.I)
_SECONDARY_ORIGIN_IN_SOURCE_RE = re.compile(
    r"\b(?:following|introduced\s+by|proposed\s+by|adapted\s+from|cited\s+from)\s+([A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\))",
    re.I,
)
_INVENTION_IN_CLAIM_RE = re.compile(
    r"\b([A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\))\s+(?:introduced|invented|proposed|originated|created)\b",
    re.I,
)
_QUOTED_SPAN_RE = re.compile(r"['\"]([^'\"]{12,240})['\"]")
_NEG_TOKEN_RE = re.compile(
    r"\b(?:not|no|never|without|cannot|can't|lacks?|absent|disabled?|none|unsafe|forbidden)\b|(?<![A-Za-z])(?:không(?:\s+(?:có|hỗ\s+trợ|được))?|chưa|thiếu|cấm)(?![A-Za-z])",
    re.I,
)
_AFFIRM_SAFE_RE = re.compile(
    r"(?<!not\s)(?<!no\s)(?<!without\s)\b(?:5v\s+ok|5v\s+tolerant|is\s+safe|allowed|without\s+level\s+shifter)\b",
    re.I,
)
_WARN_UNSAFE_RE = re.compile(
    r"\b(?:3\.3v\s+max|not\s+5v\s+tolerant|not\s+tolerant|no\s+safety|unsafe|hazard|forbidden|must\s+use|requires?\s+level\s+shifter|damage)\b",
    re.I,
)
_PERIODIC_CTX_RE = re.compile(r"\b(?:clock|period|freq(?:uency)?|cycle|oscillator|pwm|baud|fclk)\b", re.I)
_ASSUMPTION_PHRASE_RE = re.compile(r"^\s*(?:assuming|assume|suppose|hypothetically|giả\s+sử|nếu\s+giả\s+định)\b", re.I)
_ATTR_WORDS = ("voltage", "current", "resistance", "frequency", "period", "power", "capacitance", "speed")
_CONTENT_STOPWORDS = frozenset({
    "the", "is", "are", "was", "were", "has", "have", "had", "with", "without", "not", "no", "for", "and",
    "or", "that", "this", "from", "into", "across", "only", "can", "may", "all", "on", "in", "at", "to", "of",
})


def _normalize_units(text: str) -> str:
    return (text or "").replace("\u00b5", "u").replace("\u03bc", "u").replace("\u2126", "Ohm").replace("\u03a9", "Ohm")


def extract_quantities(text: str) -> list[dict[str, Any]]:
    norm = _normalize_units(text)
    out: list[dict[str, Any]] = []
    for m in _NUM_UNIT_RE.finditer(norm):
        val = float(m.group(1))
        raw_u = m.group(2)
        dim, mult = _UNIT_SCALE[raw_u]
        ctx_win = norm[max(0, m.start() - 40) : m.end() + 20].lower()
        attrs = {aw for aw in _ATTR_WORDS if aw in ctx_win}
        out.append({"raw": m.group(0), "value": val, "unit": raw_u, "dim": dim, "si_value": val * mult, "attrs": attrs})
    for m in re.finditer(r"(-?\d+(?:\.\d+)?)\s*%", norm):
        tok = m.group(0)
        if not any(x["raw"] == tok for x in out):
            val = float(m.group(1))
            out.append({"raw": tok, "value": val, "unit": "%", "dim": "%", "si_value": val, "attrs": set()})
    return out


def _norm_ws(text: str) -> str:
    return " ".join((text or "").lower().split())


def _polarity_conflict(claim_text: str, source_text: str) -> bool:
    c_negs = len(_NEG_TOKEN_RE.findall(claim_text))
    s_negs = len(_NEG_TOKEN_RE.findall(source_text))
    if (c_negs % 2) == (s_negs % 2):
        return False
    c_words = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(claim_text)) if len(w) >= 2 and w not in _CONTENT_STOPWORDS} - {"includes", "include", "has", "supported"}
    s_words = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(source_text)) if len(w) >= 2 and w not in _CONTENT_STOPWORDS} - {"includes", "include", "has", "supported"}
    if not c_words or not s_words:
        return False
    overlap = len(c_words & s_words) / float(min(len(c_words), len(s_words)))
    return overlap >= 0.45


def _texts_conflict(primary_text: str, external_text: str) -> bool:
    if not external_text.strip():
        return False
    if _polarity_conflict(primary_text, external_text):
        return True
    if not primary_text.strip():
        return bool(_AFFIRM_SAFE_RE.search(external_text))
    pri_qs = extract_quantities(primary_text)
    ext_qs = extract_quantities(external_text)
    for eq in ext_qs:
        same_dim = [pq for pq in pri_qs if pq["dim"] == eq["dim"]]
        if same_dim and not any(math.isclose(pq["si_value"], eq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for pq in same_dim):
            return True
    p_warn, p_safe = bool(_WARN_UNSAFE_RE.search(primary_text)), bool(_AFFIRM_SAFE_RE.search(primary_text))
    e_warn, e_safe = bool(_WARN_UNSAFE_RE.search(external_text)), bool(_AFFIRM_SAFE_RE.search(external_text))
    return (p_warn and not p_safe and e_safe) or (p_safe and e_warn and not e_safe)


def audit_claim_against_evidence(
    *,
    claim_id: str,
    claim_text: str,
    source_id: str = "",
    locator: str = "",
    source_text: str = "",
    source_hash: str = "",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit one claim strictly from evidence text & structural metadata (zero eval-label leakage)."""
    meta = dict(metadata or {})
    actual_sha = hashlib.sha256(source_text.encode("utf-8")).hexdigest().lower() if source_text else ""
    rev_hash = actual_sha[:16] if actual_sha else (source_hash or "")

    def _rec(status: str, method: str, reason: str, evidence: str = "") -> dict[str, Any]:
        assert status in V52_CLAIM_STATUSES
        return {
            "claim_id": claim_id,
            "source_id": source_id or None,
            "locator": locator or None,
            "relevant_evidence": evidence[:240],
            "source_revision_hash": rev_hash or None,
            "verification_method": method,
            "verification_status": status,
            "semantic_entailment_verified": False,
            "reason": reason,
        }

    if source_hash and source_text:
        sh = source_hash.strip().lower()
        if len(sh) < 12 or not actual_sha.startswith(sh):
            return _rec("SOURCE_UNAVAILABLE", "source_hash_integrity_check", "Provided source_hash does not match source_text SHA-256")

    if meta.get("drift_detected") or meta.get("extraction_status") in ("OCR_REQUIRED", "UNREADABLE"):
        return _rec("SOURCE_UNAVAILABLE", "source_availability_check", "Source unreadable (OCR_REQUIRED) or drifted since index build")

    if meta.get("retracted"):
        return _rec("CONTRADICTED", "retraction_notice_check", "Source has active retraction notice")

    pri_safety_txt = str(meta.get("primary_text") or source_text or "")
    ext_safety_txt = str(meta.get("external_text") or "")
    if meta.get("safety_critical") and (
        meta.get("hazard")
        or meta.get("conflict_detected")
        or (meta.get("sta_slack_ns") is not None and float(meta["sta_slack_ns"]) < 0)
        or (ext_safety_txt and _texts_conflict(pri_safety_txt, ext_safety_txt))
        or (ext_safety_txt and _polarity_conflict(claim_text, pri_safety_txt))
    ):
        return _rec("CONTRADICTED", "safety_and_conflict_check", "Conflicting or unsafe engineering claim / timing violation", pri_safety_txt or source_text)

    if meta.get("target_rev") and meta.get("doc_rev") and str(meta["target_rev"]).lower() != str(meta["doc_rev"]).lower():
        return _rec("CONTRADICTED", "board_revision_check", f"Board revision mismatch: target={meta['target_rev']} vs doc={meta['doc_rev']}")

    if meta.get("schematic_present") is False and (
        meta.get("require_symbolic_pins") or re.search(r"\b(?:GPIO\d+|PA\d+|PB\d+|PC\d+)\b", claim_text, re.I)
    ):
        return _rec("INSUFFICIENT_EVIDENCE", "schematic_availability_gate", "Missing schematic/board revision; pinout must remain symbolic")

    total_pages = meta.get("total_pages")
    claimed_page = meta.get("claimed_page")
    if isinstance(total_pages, int) and isinstance(claimed_page, int) and (claimed_page < 1 or claimed_page > total_pages):
        return _rec("INSUFFICIENT_EVIDENCE", "page_bounds_check", f"Claimed page {claimed_page} outside valid bounds 1..{total_pages}")

    avail_secs = meta.get("available_sections")
    claimed_loc = meta.get("claimed_locator") or locator
    if isinstance(avail_secs, list) and claimed_loc:
        if not any(_norm_ws(str(s)) == _norm_ws(str(claimed_loc)) for s in avail_secs):
            return _rec("INSUFFICIENT_EVIDENCE", "section_locator_check", f"Locator '{claimed_loc}' absent from source sections")

    if meta.get("has_sample_size") is False or (meta.get("n_runs") == 1 and re.search(r"\b(?:zero\s+variance|significant|std)\b", claim_text, re.I)):
        return _rec("INSUFFICIENT_EVIDENCE", "statistical_rigor_check", "Missing sample size / seed count / uncertainty evidence")

    if meta.get("is_assumption") or str(meta.get("claim_type") or "").upper() == "ASSUMPTION" or (not source_text and _ASSUMPTION_PHRASE_RE.search(claim_text or "")):
        return _rec("ASSUMPTION", "assumption_classification", "Unverified explicit assumption or design premise")

    if meta.get("full_text_read") is False:
        return _rec("UNVERIFIED", "unread_full_text_check", "URL/metadata existence never verifies unread full-text entailment")

    if meta.get("url") or meta.get("http_status") is not None:
        if not source_text:
            return _rec("UNVERIFIED", "url_not_entailment_check", "URL/HTTP 200 without retrieved source text never verifies claim")

    # Polarity contradiction check before lexical overlap
    if source_text and claim_text and _polarity_conflict(claim_text, source_text):
        return _rec("CONTRADICTED", "polarity_negation_check", "Opposite assertion polarity between claim and source text", source_text)

    # Exact quotation verification
    quotes_to_check: list[str] = [str(meta["quote"])] if meta.get("quote") else [qm.group(1) for qm in _QUOTED_SPAN_RE.finditer(claim_text or "")]
    if quotes_to_check and source_text:
        src_norm = _norm_ws(source_text)
        for q_cand in quotes_to_check:
            if _norm_ws(q_cand) not in src_norm:
                return _rec("CONTRADICTED", "exact_quote_check", f"Quoted text '{q_cand[:60]}' does not match source text", source_text)

    # Full multi-quantity + SI case-sensitive + attribute-dimension verification (never early-return on 1st match!)
    derived_hit: tuple[str, str] | None = None
    if source_text and claim_text:
        src_qs = extract_quantities(source_text)
        clm_qs = extract_quantities(claim_text)
        periodic_ok = bool(_PERIODIC_CTX_RE.search(claim_text) and _PERIODIC_CTX_RE.search(source_text))
        if src_qs and clm_qs:
            for cq in clm_qs:
                same_dim = [sq for sq in src_qs if sq["dim"] == cq["dim"]]
                if same_dim:
                    if not any(math.isclose(sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in same_dim):
                        return _rec("CONTRADICTED", "numerical_unit_check", f"Numeric/unit mismatch: claim '{cq['raw']}' vs source {[s['raw'] for s in same_dim]}", source_text)
                    continue
                # Check attribute-matched dimension clash (e.g. Output voltage 5 V vs Output voltage 5 A)
                same_attr = [sq for sq in src_qs if cq["attrs"] and sq["attrs"] and (cq["attrs"] & sq["attrs"])]
                if same_attr:
                    if periodic_ok and cq["dim"] == "Hz" and any(sq["dim"] == "s" and sq["si_value"] > 0 and math.isclose(1.0 / sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in same_attr):
                        derived_hit = ("physical_unit_derivation", f"Valid T->f derivation for {cq['raw']}")
                        continue
                    if periodic_ok and cq["dim"] == "s" and any(sq["dim"] == "Hz" and sq["si_value"] > 0 and math.isclose(1.0 / sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in same_attr):
                        derived_hit = ("physical_unit_derivation", f"Valid f->T derivation for {cq['raw']}")
                        continue
                    return _rec("CONTRADICTED", "dimension_mismatch_check", f"Dimension clash for {sorted(cq['attrs'])}: {cq['unit']} vs {[s['unit'] for s in same_attr]}", source_text)
                if periodic_ok and cq["dim"] == "Hz":
                    if any(sq["dim"] == "s" and sq["si_value"] > 0 and math.isclose(1.0 / sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in src_qs):
                        derived_hit = ("physical_unit_derivation", f"Valid T->f derivation for {cq['raw']}")
                        continue
                elif periodic_ok and cq["dim"] == "s":
                    if any(sq["dim"] == "Hz" and sq["si_value"] > 0 and math.isclose(1.0 / sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in src_qs):
                        derived_hit = ("physical_unit_derivation", f"Valid f->T derivation for {cq['raw']}")
                        continue
            if derived_hit is not None:
                return _rec("DERIVED", derived_hit[0], derived_hit[1], source_text)

    if source_text and _BROAD_SCOPE_RE.search(claim_text or ""):
        if _NARROW_SOURCE_RE.search(source_text) or not _BROAD_SCOPE_RE.search(source_text):
            return _rec("PARTIALLY_SUPPORTED", "scope_overclaim_check", "Claim generalizes beyond narrow dataset/seed evidence in source", source_text)

    if source_text and claim_text:
        m_orig = _SECONDARY_ORIGIN_IN_SOURCE_RE.search(source_text)
        m_inv = _INVENTION_IN_CLAIM_RE.search(claim_text)
        if m_orig and m_inv and _norm_ws(m_orig.group(1)) != _norm_ws(m_inv.group(1)):
            return _rec("PARTIALLY_SUPPORTED", "secondary_citation_check", f"Source attributes origin to {m_orig.group(1)}, whereas claim credits {m_inv.group(1)}", source_text)

    if not source_text:
        return _rec("UNVERIFIED", "missing_source_text", "No primary source text available")

    c_toks = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(claim_text)) if len(w) >= 3}
    s_toks = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(source_text)) if len(w) >= 3}
    overlap = (len(c_toks & s_toks) / len(c_toks)) if c_toks else 0.0
    if overlap < 0.35:
        return _rec("INSUFFICIENT_EVIDENCE", "lexical_evidence_check", f"Low claim-to-source overlap ({overlap:.2f})", source_text)

    if meta.get("safety_critical") and not quotes_to_check and not extract_quantities(claim_text):
        return _rec("PARTIALLY_SUPPORTED", "safety_critical_strict_check", "Safety-critical claim without exact quote/quantity proof cannot be auto-promoted", source_text)

    if _norm_ws(claim_text) in _norm_ws(source_text) or overlap >= 0.70:
        return _rec("SUPPORTED", "structural_and_lexical_match", "Locator, units, polarity, and key tokens align mechanically with source", source_text)

    return _rec("PARTIALLY_SUPPORTED", "lexical_evidence_check", "Partial lexical overlap; requires human/agent semantic verification", source_text)


def audit_claims_batch(items: list[dict[str, Any]]) -> dict[str, Any]:
    records = [
        audit_claim_against_evidence(
            claim_id=str(it.get("claim_id") or f"CLM-{idx+1:03d}"),
            claim_text=str(it.get("claim_text") or ""),
            source_id=str(it.get("source_id") or ""),
            locator=str(it.get("locator") or ""),
            source_text=str(it.get("source_text") or ""),
            source_hash=str(it.get("source_hash") or ""),
            metadata=it.get("metadata") if isinstance(it.get("metadata"), dict) else None,
        )
        for idx, it in enumerate(items)
    ]
    counts: dict[str, int] = {}
    for r in records:
        st = r["verification_status"]
        counts[st] = counts.get(st, 0) + 1
    return {
        "total_claims": len(records),
        "status_counts": counts,
        "semantic_entailment_verified": False,
        "records": records,
    }
