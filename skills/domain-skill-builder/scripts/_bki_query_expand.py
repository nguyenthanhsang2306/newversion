"""Curated Vietnamese/technical query expansion, duplicate suppression, and hash-invalidated retrieval cache (<20 KB, stdlib)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _common as C  # noqa: E402

# Curated unambiguous technical acronym table (single-syllable VI words excluded to avoid false hits).
_ACRONYM_AND_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    "bwt": ("backward", "transfer"),
    "fwt": ("forward", "transfer"),
    "sta": ("static", "timing", "analysis"),
    "opi": ("octal", "psram", "spi"),
    "psram": ("ram", "octal", "memory"),
    "dma": ("direct", "memory", "access"),
    "adc": ("analog", "digital", "converter"),
    "uart": ("serial", "baud"),
    "spi": ("serial", "peripheral"),
    "i2c": ("sccb", "pullup"),
    "cdc": ("clock", "domain", "crossing"),
    "bms": ("battery", "protection", "overcurrent"),
    "lora": ("low", "rank", "adapter", "peft"),
    "peft": ("lora", "adapter", "vram"),
    "pin": ("battery", "cell"),
}

_BIGRAM_SYNONYMS: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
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
)

_IN_MEM_CACHE: dict[str, dict[str, Any]] = {}


def expand_query_terms(match_words: list[str], q_fold: str) -> list[str]:
    """Return auxiliary domain/VI-normalized expansion terms excluding original tokens."""
    orig = set(match_words)
    expanded: list[str] = []
    seen = set(orig)

    for pat, syns in _BIGRAM_SYNONYMS:
        if pat.search(q_fold):
            for s in syns:
                if s not in seen:
                    seen.add(s)
                    expanded.append(s)

    for w in match_words:
        for syn in _ACRONYM_AND_SYNONYM_MAP.get(w, ()):
            if syn not in seen:
                seen.add(syn)
                expanded.append(syn)
    return expanded


def passes_expanded_quorum(orig_hits: int, syn_hits: int, orig_len: int, exp_len: int) -> bool:
    """Require strict synonym quorum to suppress single-token spurious expansion matches."""
    if syn_hits < 1:
        return False
    if orig_len == 1 and exp_len >= 2:
        return syn_hits >= 2 or orig_hits >= 1
    if orig_len >= 2:
        return (orig_hits + syn_hits) >= 2
    return True


def _has_reparse_in_chain(path: Path) -> bool:
    cur = path
    while True:
        if os.path.lexists(cur) and C.is_reparse_point(cur):
            return True
        if cur.parent == cur:
            break
        cur = cur.parent
    return False


def _hash_if_regular(path: Path) -> str:
    if not os.path.lexists(path):
        return "MISSING"
    if C.is_reparse_point(path) or not path.is_file():
        return "UNREADABLE"
    try:
        return C.sha256_file(path)
    except OSError:
        return "UNREADABLE"


def compute_kb_live_fingerprint(project_root: Path, kb_dir: Path, active_gen: str) -> dict[str, str]:
    """Compute live SHA-256 fingerprint across KB artifacts, source-registry, cited local sources, and topics."""
    reg_p = kb_dir / "source-registry.json"
    reg_sha = "MISSING"
    source_hashes: list[str] = []
    if os.path.lexists(reg_p) and not C.is_reparse_point(reg_p) and reg_p.is_file():
        try:
            raw = reg_p.read_bytes()
            reg_sha = hashlib.sha256(raw).hexdigest().lower()
            reg_obj = json.loads(raw.decode("utf-8"))
            for src in reg_obj.get("sources") or []:
                if not isinstance(src, dict):
                    continue
                lp = str(src.get("local_path") or "").strip()
                if lp:
                    cand = C.safe_resolve_within(project_root, lp, allow_missing=True)
                    if cand is not None and cand.is_file() and not C.is_reparse_point(cand):
                        source_hashes.append(f"{lp}:{C.sha256_file(cand)}")
                    else:
                        source_hashes.append(f"{lp}:MISSING")
        except Exception:
            reg_sha = "UNREADABLE"

    topics_hashes: list[str] = []
    topics_dir = kb_dir / "topics"
    if topics_dir.is_dir() and not C.is_reparse_point(topics_dir):
        for tp in sorted(topics_dir.rglob("*.md")):
            if tp.is_file() and not C.is_reparse_point(tp):
                rel_tp = tp.relative_to(topics_dir).as_posix()
                topics_hashes.append(f"{rel_tp}:{C.sha256_file(tp)}")

    artifact_hashes = {
        "kb.sqlite": _hash_if_regular(kb_dir / "kb.sqlite"),
        "index.json": _hash_if_regular(kb_dir / "index.json"),
        "claims.json": _hash_if_regular(kb_dir / "claims.json"),
    }

    combined = hashlib.sha256(
        json.dumps(
            {
                "gen": active_gen,
                "reg_sha": reg_sha,
                "artifacts": artifact_hashes,
                "sources": sorted(source_hashes),
                "topics": topics_hashes,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest().lower()
    return {
        "index_generation_id": active_gen,
        "registry_sha256": reg_sha,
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


def lookup_retrieval_cache(
    cache_key: str,
    fingerprint: dict[str, str],
    *,
    cache_path: Path | None = None,
) -> dict[str, Any] | None:
    if fingerprint["registry_sha256"] == "UNREADABLE":
        return None
    if cache_path is not None:
        if _has_reparse_in_chain(cache_path):
            return None
        if cache_path.is_file():
            try:
                disk = json.loads(cache_path.read_text(encoding="utf-8"))
                ent = disk.get("entries", {}).get(cache_key) if isinstance(disk, dict) else None
                if isinstance(ent, dict) and ent.get("live_fingerprint") == fingerprint["live_fingerprint"]:
                    resp = ent.get("response")
                    return copy.deepcopy(resp) if isinstance(resp, dict) else None
            except (OSError, json.JSONDecodeError):
                return None
    mem_ent = _IN_MEM_CACHE.get(cache_key)
    if isinstance(mem_ent, dict) and mem_ent.get("live_fingerprint") == fingerprint["live_fingerprint"]:
        resp = mem_ent.get("response")
        return copy.deepcopy(resp) if isinstance(resp, dict) else None
    return None


def store_retrieval_cache(
    cache_key: str,
    fingerprint: dict[str, str],
    response: dict[str, Any],
    *,
    cache_path: Path | None = None,
) -> None:
    if fingerprint["registry_sha256"] == "UNREADABLE":
        return
    if not response.get("safety_state_verified", True):
        return
    if response.get("answerability") == "INDEX_REBUILD_REQUIRED":
        return
    rec = {
        "live_fingerprint": fingerprint["live_fingerprint"],
        "response": copy.deepcopy(response),
    }
    _IN_MEM_CACHE[cache_key] = rec
    if cache_path is not None:
        if _has_reparse_in_chain(cache_path):
            raise ValueError(f"Unsafe reparse point in retrieval cache path: {cache_path}")
        disk: dict[str, Any] = {"schema_version": "1.0.0", "entries": {}}
        if cache_path.is_file():
            try:
                loaded = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("entries"), dict):
                    disk = loaded
            except (OSError, json.JSONDecodeError):
                pass
        # Evict stale fingerprints automatically before storing
        entries = {
            k: v for k, v in disk["entries"].items()
            if isinstance(v, dict) and v.get("live_fingerprint") == fingerprint["live_fingerprint"]
        }
        entries[cache_key] = copy.deepcopy(rec)
        disk["entries"] = entries
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(disk, indent=2, ensure_ascii=False) + "\n"
        fd, tmp_name = tempfile.mkstemp(prefix=".ret_cache_", suffix=".tmp", dir=str(cache_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
            os.replace(tmp_name, cache_path)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass


def clear_in_memory_cache() -> None:
    _IN_MEM_CACHE.clear()
