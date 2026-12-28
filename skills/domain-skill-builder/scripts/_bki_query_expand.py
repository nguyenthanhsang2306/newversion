"""Contextual query expansion, safety-preserving dedup guards, and contained retrieval cache (<20 KB, stdlib)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _bki_authority as _ba  # noqa: E402
import _common as C  # noqa: E402
import git_privacy as GP  # noqa: E402

MAX_MEM_ENTRIES = 128
MAX_DISK_ENTRIES = 256
_CANDIDATE_FIELDS: tuple[str, ...] = ("chunk_id", "match_mode", "lexical_score")

# Unambiguous technical acronyms only ("pin" removed; "lora"/"sta" context-gated below).
_ACRONYM_AND_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    "bwt": ("backward", "transfer"),
    "fwt": ("forward", "transfer"),
    "opi": ("octal", "psram", "spi"),
    "psram": ("ram", "octal", "memory"),
    "dma": ("direct", "memory", "access"),
    "adc": ("analog", "digital", "converter"),
    "uart": ("serial", "baud"),
    "spi": ("serial", "peripheral"),
    "i2c": ("sccb", "pullup"),
    "cdc": ("clock", "domain", "crossing"),
    "bms": ("battery", "protection", "overcurrent"),
    "peft": ("lora", "adapter", "vram"),
}

_LORA_RADIO_RE = re.compile(r"\b(?:radio|wireless|sx1262|sx1276|lorawan|chirp|sub-?ghz|868\s*mhz|915\s*mhz|rf|transceiver)\b")
_STA_WIFI_RE = re.compile(r"\b(?:wifi|wi-?fi|wlan|ap/sta|station|softap|dhcp|ssid)\b")

_PHRASE_SYNONYMS: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (re.compile(r"\bnguon\s+cap\b"), ("voltage", "supply", "power")),
    (re.compile(r"\bdien\s+ap\b"), ("voltage",)),
    (re.compile(r"\bdong\s+dien\b"), ("current",)),
    (re.compile(r"\bqua\s+dong\b"), ("overcurrent", "overload", "protection")),
    (re.compile(r"\bbao\s+ve\b"), ("protection",)),
    (re.compile(r"\bchuyen\s+doi\b"), ("converter",)),
    (re.compile(r"\btoi\s+da\b"), ("maximum", "max")),
    (re.compile(r"\bcam\s+bien\b"), ("sensor",)),
    (re.compile(r"\bdau\s+ra\b"), ("output",)),
    (re.compile(r"\bxung\s+nhip\b"), ("clock",)),
    (re.compile(r"\bpin\s+(?:lithium|sac|lipo|18650|cr123a|cell)\b"), ("battery", "cell")),
)

_POLARITY_RE = re.compile(
    r"\b(?:not|no|never|without|cannot|can't|forbidden|unsafe|max|must|only|khong|cam|bat)\b",
    re.I,
)
_SPEC_TOKEN_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:uA|mA|A|mV|V|GHz|MHz|kHz|Hz|ms|us|ns|s|kOhm|MOhm|Ohm|%|-bit)|rev\s*[A-Za-z0-9.]+|\bv\d+(?:\.\d+)?)",
    re.I,
)

_IN_MEM_CACHE: dict[str, dict[str, Any]] = {}


def expand_query_terms_with_meta(match_words: list[str], q_fold: str) -> tuple[list[str], set[str]]:
    """Return context-safe expansion terms plus subset originating from matched VI multi-word phrases."""
    orig = set(match_words)
    expanded: list[str] = []
    phrase_terms: set[str] = set()
    seen = set(orig)

    for pat, syns in _PHRASE_SYNONYMS:
        if pat.search(q_fold):
            for s in syns:
                phrase_terms.add(s)
                if s not in seen:
                    seen.add(s)
                    expanded.append(s)

    for w in match_words:
        syns: tuple[str, ...] = _ACRONYM_AND_SYNONYM_MAP.get(w, ())
        if not syns and w == "lora" and not _LORA_RADIO_RE.search(q_fold):
            syns = ("low", "rank", "adapter", "peft")
        elif not syns and w == "sta" and not _STA_WIFI_RE.search(q_fold):
            syns = ("static", "timing", "analysis")
        for syn in syns:
            if syn not in seen:
                seen.add(syn)
                expanded.append(syn)
    return expanded, phrase_terms


def expand_query_terms(match_words: list[str], q_fold: str) -> list[str]:
    terms, _ = expand_query_terms_with_meta(match_words, q_fold)
    return terms


def passes_expanded_quorum(
    orig_hits: int,
    syn_hits: int,
    orig_len: int,
    exp_len: int,
    *,
    phrase_syn_hits: int = 0,
) -> bool:
    """Require strict synonym quorum so single generic words never cause false expansion hits."""
    if syn_hits < 1:
        return False
    if phrase_syn_hits >= 1 and (orig_hits + syn_hits >= 2 or orig_len <= 2):
        return True
    if orig_len == 1 and exp_len >= 2:
        return syn_hits >= 2 or orig_hits >= 1
    if orig_len >= 2:
        return (orig_hits + syn_hits) >= 2
    return True


def can_merge_supplementary_near_dup(
    cand_raw: str,
    prev_raw: str,
    cand: dict[str, Any],
    prev: dict[str, Any],
) -> bool:
    """Refuse merging supplementary near-duplicates when safety, polarity, numbers, or revisions differ."""
    if cand.get("has_safety_warning") or prev.get("has_safety_warning"):
        return False
    if str(cand.get("conflict_status") or "NONE") != "NONE" or str(prev.get("conflict_status") or "NONE") != "NONE":
        return False
    if cand.get("evidence_posture") == "CONFLICTING" or prev.get("evidence_posture") == "CONFLICTING":
        return False
    if sorted(_POLARITY_RE.findall(C.fold_vietnamese(cand_raw))) != sorted(_POLARITY_RE.findall(C.fold_vietnamese(prev_raw))):
        return False
    c_specs = sorted(s.lower().strip() for s in _SPEC_TOKEN_RE.findall(cand_raw))
    p_specs = sorted(s.lower().strip() for s in _SPEC_TOKEN_RE.findall(prev_raw))
    if c_specs != p_specs:
        return False
    return True


def _hash_if_regular(path: Path) -> str:
    if not os.path.lexists(path):
        return "MISSING"
    if C.is_reparse_point(path) or not path.is_file():
        return "UNREADABLE"
    try:
        return C.sha256_file(path)
    except OSError:
        return "UNREADABLE"


def compute_kb_live_fingerprint(
    project_root: Path,
    kb_dir: Path,
    active_gen: str,
    *,
    reg_res: dict[str, Any] | None = None,
    reg_sha: str | None = None,
) -> dict[str, str]:
    """Compute live SHA-256 fingerprint from validated registry snapshot, cited sources, and all indexed KB MDs."""
    eff_reg_sha = reg_sha if reg_sha is not None else _hash_if_regular(kb_dir / "source-registry.json")
    source_hashes: list[str] = []
    if reg_res is not None and isinstance(reg_res.get("sources_by_id"), dict):
        for sid, src in sorted(reg_res["sources_by_id"].items()):
            lp = str(src.get("local_path") or "").strip()
            if lp:
                cand = C.safe_resolve_within(project_root, lp, allow_missing=True)
                if cand is not None and cand.is_file() and not C.is_reparse_point(cand):
                    source_hashes.append(f"{sid}:{lp}:{C.sha256_file(cand)}")
                else:
                    source_hashes.append(f"{sid}:{lp}:MISSING")

    md_hashes: list[str] = []
    skip_dirs = C.KB_RUNTIME_DIRS | {"cache"}
    for cur_root, dirnames, filenames in os.walk(kb_dir, topdown=True, followlinks=False):
        wr = Path(cur_root)
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs and not C.is_reparse_point(wr / d))
        for fn in sorted(filenames):
            fp = wr / fn
            if C.is_reparse_point(fp) or C.is_sensitive_filename(fn):
                continue
            if wr == kb_dir and (fn.lower() in _ba._SKIP_MD_NAMES or fn in C.KB_RUNTIME_FILES):
                continue
            if fp.suffix.lower() == ".md" and fp.is_file():
                rel = fp.relative_to(kb_dir).as_posix()
                md_hashes.append(f"{rel}:{_hash_if_regular(fp)}")

    artifact_hashes = {
        "kb.sqlite": _hash_if_regular(kb_dir / "kb.sqlite"),
        "index.json": _hash_if_regular(kb_dir / "index.json"),
        "claims.json": _hash_if_regular(kb_dir / "claims.json"),
    }

    combined = hashlib.sha256(
        json.dumps(
            {
                "gen": active_gen,
                "reg_sha": eff_reg_sha,
                "artifacts": artifact_hashes,
                "sources": source_hashes,
                "markdown": md_hashes,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest().lower()
    return {
        "index_generation_id": active_gen,
        "registry_sha256": eff_reg_sha,
        "live_fingerprint": combined,
    }


def make_cache_key(
    *,
    kb_dir: Path,
    query: str,
    scope: str,
    limit: int,
    intent: str,
    backend: str,
    fingerprint: dict[str, str],
) -> str:
    payload = json.dumps(
        {
            "kb": str(kb_dir.resolve()),
            "q": query,
            "scope": scope,
            "limit": limit,
            "intent": intent,
            "backend": backend,
            "fp": fingerprint["live_fingerprint"],
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest().lower()


def resolve_safe_cache_path(project_root: Path, kb_dir: Path, cache_path: Path | None) -> Path:
    """Contain retrieval cache strictly inside <project_root>/.domain-kb/cache/retrieval/ (zero protected overwrite)."""
    cache_root = C.safe_resolve_within(project_root, kb_dir / "cache" / "retrieval", allow_missing=True, refuse_hardlink=True)
    target = (cache_root / "retrieval_cache.json") if cache_path is None else cache_path
    resolved = C.safe_resolve_within(cache_root, target, allow_missing=True, refuse_hardlink=True)
    if C.has_reparse_ancestor(resolved, stop_at=project_root):
        raise ValueError(f"Reparse ancestor refused in cache path: {resolved}")
    if resolved.name in C.KB_PROTECTED_SYSTEM_FILES or resolved.suffix.lower() != ".json":
        raise ValueError(f"Disallowed retrieval cache filename: {resolved.name}")
    return resolved


def _normalize_candidate_refs(candidates: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    out: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            return None
        cid = item.get("chunk_id")
        if not isinstance(cid, str) or not cid:
            return None
        mm = item.get("match_mode")
        ls = item.get("lexical_score")
        if not isinstance(mm, str) or not isinstance(ls, (int, float)) or isinstance(ls, bool):
            return None
        out.append({"chunk_id": cid, "match_mode": mm, "lexical_score": float(ls)})
    return out


def lookup_retrieval_cache(
    cache_key: str,
    fingerprint: dict[str, str],
    *,
    project_root: Path | None = None,
    kb_dir: Path | None = None,
    cache_path: Path | None = None,
    use_disk: bool = False,
) -> list[dict[str, Any]] | None:
    if fingerprint["registry_sha256"] == "UNREADABLE":
        return None
    if (use_disk or cache_path is not None) and project_root is not None and kb_dir is not None:
        safe_p = resolve_safe_cache_path(project_root, kb_dir, cache_path)
        if safe_p.is_file():
            try:
                disk = json.loads(safe_p.read_text(encoding="utf-8"))
                if not isinstance(disk, dict) or not isinstance(disk.get("entries"), dict):
                    _IN_MEM_CACHE.pop(cache_key, None)
                    return None
                ent = disk["entries"].get(cache_key)
                if isinstance(ent, dict) and ent.get("live_fingerprint") == fingerprint["live_fingerprint"]:
                    refs = _normalize_candidate_refs(ent.get("candidate_refs") or [])
                    if refs is not None:
                        return copy.deepcopy(refs)
            except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
                _IN_MEM_CACHE.pop(cache_key, None)
                return None
    mem_ent = _IN_MEM_CACHE.get(cache_key)
    if isinstance(mem_ent, dict) and mem_ent.get("live_fingerprint") == fingerprint["live_fingerprint"]:
        refs = _normalize_candidate_refs(mem_ent.get("candidate_refs") or [])
        if refs is not None:
            return copy.deepcopy(refs)
    return None


def store_retrieval_cache(
    cache_key: str,
    fingerprint: dict[str, str],
    candidates: list[dict[str, Any]],
    *,
    project_root: Path,
    kb_dir: Path,
    kb_rel: str = ".domain-kb",
    cache_path: Path | None = None,
    use_disk: bool = False,
    allow_unexcluded: bool = False,
) -> None:
    if fingerprint["registry_sha256"] == "UNREADABLE":
        return
    refs = _normalize_candidate_refs(candidates)
    if refs is None:
        return
    rec = {"live_fingerprint": fingerprint["live_fingerprint"], "candidate_refs": refs}
    if len(_IN_MEM_CACHE) >= MAX_MEM_ENTRIES and cache_key not in _IN_MEM_CACHE:
        _IN_MEM_CACHE.pop(next(iter(_IN_MEM_CACHE)))
    _IN_MEM_CACHE[cache_key] = copy.deepcopy(rec)

    if use_disk or cache_path is not None:
        safe_p = resolve_safe_cache_path(project_root, kb_dir, cache_path)
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        with C.kb_file_lock(kb_dir, project_root, ".ret_cache.lock", allow_stale_reclaim=True):
            entries: dict[str, Any] = {}
            if safe_p.is_file():
                try:
                    loaded = json.loads(safe_p.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict) and isinstance(loaded.get("entries"), dict):
                        entries = {
                            k: v for k, v in loaded["entries"].items()
                            if isinstance(v, dict) and v.get("live_fingerprint") == fingerprint["live_fingerprint"]
                        }
                except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                    entries = {}
            entries[cache_key] = copy.deepcopy(rec)
            while len(entries) > MAX_DISK_ENTRIES:
                entries.pop(next(iter(entries)))
            C.atomic_write_json(safe_p, {"schema_version": "1.0.0", "entries": entries}, project_root=project_root)


def dedup_supplementary_with_dropped(
    ranked: list[dict[str, Any]],
    intent: str,
    *,
    word_re: Any,
    source_id_find_re: Any,
) -> tuple[list[dict[str, Any]], int, dict[str, list[dict[str, Any]]]]:
    """Dedup equivalent external sources while refusing near-dup collapse on safety/polarity/spec diffs."""
    if intent in ("CITATION_QUERY", "SOURCE_LOOKUP"):
        return ranked, 0, {}
    kept: list[dict[str, Any]] = []
    seen_work_keys: dict[tuple[str, ...], tuple[str, str, dict[str, Any]]] = {}
    seen_body_keys: dict[tuple[str, str], tuple[str, str, dict[str, Any]]] = {}
    kept_supp: list[tuple[str, str, set[str], str, dict[str, Any]]] = []
    dropped_by_winner: dict[str, list[dict[str, Any]]] = {}
    dropped = 0
    for c in ranked:
        srole = str(c.get("source_role") or "")
        if c.get("is_metadata_only") or not srole.startswith("SUPPLEMENTARY_"):
            kept.append(c)
            continue
        ctype = str(c.get("chunk_type") or "concept")
        cworks = tuple(sorted(str(w) for w in (c.get("canonical_work_ids") or []) if w))
        raw_c = str(c.get("_body") or c.get("snippet") or "")
        norm_body = source_id_find_re.sub("", raw_c)
        norm_body = re.sub(r"\s+", " ", C.fold_vietnamese(norm_body)).strip()
        body_key = (C.sha256_bytes(norm_body.encode("utf-8"))[:16], ctype)
        work_key = (ctype, *cworks) if cworks else ()
        tok_set = set(word_re.findall(norm_body))

        win_tuple = seen_work_keys.get(work_key) if work_key else None
        if win_tuple is None:
            win_tuple = seen_body_keys.get(body_key)
        winner_cid: str | None = None
        if win_tuple is not None:
            w_cid, w_raw, w_c = win_tuple
            if can_merge_supplementary_near_dup(raw_c, w_raw, c, w_c):
                winner_cid = w_cid
        if not winner_cid and len(tok_set) >= 6:
            for prev_cid, prev_type, prev_set, prev_raw, prev_c in kept_supp:
                if prev_type == ctype:
                    union_sz = len(tok_set | prev_set)
                    if union_sz and (len(tok_set & prev_set) / float(union_sz)) >= 0.85:
                        if can_merge_supplementary_near_dup(raw_c, prev_raw, c, prev_c):
                            winner_cid = prev_cid
                            break
        if winner_cid:
            dropped += 1
            dropped_by_winner.setdefault(winner_cid, []).append(c)
            continue
        cid = str(c.get("chunk_id") or "")
        rec_t = (cid, raw_c, c)
        if work_key:
            seen_work_keys[work_key] = rec_t
        seen_body_keys[body_key] = rec_t
        kept_supp.append((cid, ctype, tok_set, raw_c, c))
        kept.append(c)
    return kept, dropped, dropped_by_winner


def clear_in_memory_cache() -> None:
    _IN_MEM_CACHE.clear()
