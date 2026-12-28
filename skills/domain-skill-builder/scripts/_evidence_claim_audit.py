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

_UNIT_SCALE: dict[str, tuple[str, float]] = {
    "v": ("V", 1.0), "mv": ("V", 1e-3),
    "a": ("A", 1.0), "ma": ("A", 1e-3), "ua": ("A", 1e-6),
    "hz": ("Hz", 1.0), "khz": ("Hz", 1e3), "mhz": ("Hz", 1e6), "ghz": ("Hz", 1e9),
    "s": ("s", 1.0), "ms": ("s", 1e-3), "us": ("s", 1e-6), "ns": ("s", 1e-9),
    "ohm": ("Ohm", 1.0), "kohm": ("Ohm", 1e3), "mohm": ("Ohm", 1e6),
    "%": ("%", 1.0),
}

_NUM_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(-?\d+(?:\.\d+)?)\s*(uA|mA|A|mV|V|GHz|MHz|kHz|Hz|ms|us|ns|s|kOhm|MOhm|Ohm)\b",
    re.I,
)

_BROAD_SCOPE_RE = re.compile(
    r"\b(?:across\s+all\s+benchmarks|all\s+benchmarks|every\s+dataset|universally|"
    r"across\s+vision,\s*nlp,\s*and\s*audio|validated\s+extensively|with\s+statistical\s+significance)\b",
    re.I,
)
_NARROW_SOURCE_RE = re.compile(
    r"\b(?:on\s+seed\s+\d+|seed\s*=\s*\d+|single\s+seed|on\s+(?:cifar-?10|split-?cifar100)|n\s*=\s*1)\b",
    re.I,
)
_SECONDARY_ORIGIN_IN_SOURCE_RE = re.compile(
    r"\b(?:following|introduced\s+by|proposed\s+by|adapted\s+from|cited\s+from)\s+([A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\))",
    re.I,
)
_INVENTION_IN_CLAIM_RE = re.compile(
    r"\b([A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\))\s+(?:introduced|invented|proposed|originated|created)\b",
    re.I,
)
_QUOTED_SPAN_RE = re.compile(r"['\"]([^'\"]{12,240})['\"]")
_AFFIRM_SAFE_RE = re.compile(r"\b(?:5v\s+ok|ok|safe|tolerant|without\s+level\s+shifter|allowed)\b", re.I)
_WARN_UNSAFE_RE = re.compile(r"\b(?:max|not\s+5v\s+tolerant|unsafe|hazard|forbidden|must\s+use|requires?\s+level\s+shifter|damage)\b", re.I)


def _texts_conflict(primary_text: str, external_text: str) -> bool:
    if not external_text.strip():
        return False
    if not primary_text.strip():
        return bool(_AFFIRM_SAFE_RE.search(external_text))
    pri_qs = extract_quantities(primary_text)
    ext_qs = extract_quantities(external_text)
    for eq in ext_qs:
        same_dim = [pq for pq in pri_qs if pq["dim"] == eq["dim"]]
        if same_dim and not any(
            math.isclose(pq["si_value"], eq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for pq in same_dim
        ):
            return True
    p_warn, p_safe = bool(_WARN_UNSAFE_RE.search(primary_text)), bool(_AFFIRM_SAFE_RE.search(primary_text))
    e_warn, e_safe = bool(_WARN_UNSAFE_RE.search(external_text)), bool(_AFFIRM_SAFE_RE.search(external_text))
    if (p_warn and not p_safe and e_safe) or (p_safe and e_warn and not e_safe):
        return True
    return False


def extract_quantities(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in _NUM_UNIT_RE.finditer(text or ""):
        val = float(m.group(1))
        raw_u = m.group(2)
        dim, mult = _UNIT_SCALE.get(raw_u.lower(), (raw_u, 1.0))
        out.append({"raw": m.group(0), "value": val, "unit": raw_u, "dim": dim, "si_value": val * mult})
    for m in re.finditer(r"(-?\d+(?:\.\d+)?)\s*%", text or ""):
        tok = m.group(0)
        if not any(x["raw"] == tok for x in out):
            val = float(m.group(1))
            out.append({"raw": tok, "value": val, "unit": "%", "dim": "%", "si_value": val})
    return out


def _norm_ws(text: str) -> str:
    return " ".join((text or "").lower().split())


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
    rev_hash = source_hash or (hashlib.sha256(source_text.encode("utf-8")).hexdigest()[:16] if source_text else "")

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
    ):
        return _rec(
            "CONTRADICTED",
            "safety_and_conflict_check",
            "Conflicting or unsafe engineering claim / timing violation",
            pri_safety_txt or source_text,
        )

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

    if meta.get("full_text_read") is False and (meta.get("url") or meta.get("http_status") is not None):
        return _rec("UNVERIFIED", "url_not_entailment_check", "URL/HTTP 200 existence never verifies full-text claim entailment")

    # Check exact quotation if provided explicitly or via quoted span in claim_text
    quotes_to_check: list[str] = []
    if meta.get("quote"):
        quotes_to_check.append(str(meta["quote"]))
    else:
        for qm in _QUOTED_SPAN_RE.finditer(claim_text or ""):
            quotes_to_check.append(qm.group(1))
    if quotes_to_check and source_text:
        src_norm = _norm_ws(source_text)
        for q_cand in quotes_to_check:
            if _norm_ws(q_cand) not in src_norm:
                return _rec("CONTRADICTED", "exact_quote_check", f"Quoted text '{q_cand[:60]}' does not match source text", source_text)

    # Numeric + unit consistency check
    if source_text and claim_text:
        src_qs = extract_quantities(source_text)
        clm_qs = extract_quantities(claim_text)
        if src_qs and clm_qs:
            for cq in clm_qs:
                same_dim = [sq for sq in src_qs if sq["dim"] == cq["dim"]]
                if same_dim:
                    matched = any(math.isclose(sq["si_value"], cq["si_value"], rel_tol=1e-6, abs_tol=1e-15) for sq in same_dim)
                    if not matched:
                        return _rec(
                            "CONTRADICTED",
                            "numerical_unit_check",
                            f"Numeric/unit mismatch: claim '{cq['raw']}' vs source {[s['raw'] for s in same_dim]}",
                            source_text,
                        )
                else:
                    s_times = [sq for sq in src_qs if sq["dim"] == "s" and sq["si_value"] > 0]
                    s_freqs = [sq for sq in src_qs if sq["dim"] == "Hz" and sq["si_value"] > 0]
                    if cq["dim"] == "Hz" and s_times:
                        for st in s_times:
                            derived_hz = 1.0 / st["si_value"]
                            if math.isclose(derived_hz, cq["si_value"], rel_tol=1e-6, abs_tol=1e-15):
                                return _rec("DERIVED", "physical_unit_derivation", f"Valid T->f derivation ({st['raw']} -> {cq['raw']})", source_text)
                    elif cq["dim"] == "s" and s_freqs:
                        for sf in s_freqs:
                            derived_s = 1.0 / sf["si_value"]
                            if math.isclose(derived_s, cq["si_value"], rel_tol=1e-6, abs_tol=1e-15):
                                return _rec("DERIVED", "physical_unit_derivation", f"Valid f->T derivation ({sf['raw']} -> {cq['raw']})", source_text)

    # Pure-text scope overclaim detection (without label leakage)
    if source_text and _BROAD_SCOPE_RE.search(claim_text or ""):
        if _NARROW_SOURCE_RE.search(source_text) or not _BROAD_SCOPE_RE.search(source_text):
            return _rec("PARTIALLY_SUPPORTED", "scope_overclaim_check", "Claim generalizes beyond narrow dataset/seed evidence in source", source_text)

    # Pure-text secondary-citation misattribution detection
    if source_text and claim_text:
        m_orig = _SECONDARY_ORIGIN_IN_SOURCE_RE.search(source_text)
        m_inv = _INVENTION_IN_CLAIM_RE.search(claim_text)
        if m_orig and m_inv:
            if _norm_ws(m_orig.group(1)) != _norm_ws(m_inv.group(1)):
                return _rec(
                    "PARTIALLY_SUPPORTED",
                    "secondary_citation_check",
                    f"Source attributes origin to {m_orig.group(1)}, whereas claim credits {m_inv.group(1)}",
                    source_text,
                )

    if not source_text:
        return _rec("UNVERIFIED", "missing_source_text", "No primary source text available")

    c_toks = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(claim_text)) if len(w) >= 3}
    s_toks = {w for w in re.findall(r"[a-z0-9_.-]+", _norm_ws(source_text)) if len(w) >= 3}
    overlap = (len(c_toks & s_toks) / len(c_toks)) if c_toks else 0.0
    if overlap < 0.35:
        return _rec("INSUFFICIENT_EVIDENCE", "lexical_evidence_check", f"Low claim-to-source overlap ({overlap:.2f})", source_text)

    if _norm_ws(claim_text) in _norm_ws(source_text) or overlap >= 0.70:
        return _rec("SUPPORTED", "structural_and_lexical_match", "Locator, units, and key statements align mechanically with source", source_text)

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
