"""Incremental change detection, three-way user/KB edit preservation, locking, backup, rollback, and recovery."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import git_privacy as GP  # noqa: E402

_TX_ID_RE = re.compile(r"^\d{8}T\d{6}-[a-f0-9]{8}$")
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
_SKIP_KB_DIRS = C.KB_RUNTIME_DIRS
_SKIP_KB_FILES = C.KB_RUNTIME_FILES
_LOCK_FILENAMES = frozenset({".tx.lock", ".index.lock", ".research-state.lock"})
_JOURNAL_PHASES = frozenset({"staging", "swapping", "committed", "rolled_back", "recovery_incomplete"})


def _strip_dot_slash(val: str) -> str:
    s = str(val).replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def _is_case_insensitive_fs() -> bool:
    return sys.platform == "win32"


def _fs_key(rel: str) -> str:
    norm = _strip_dot_slash(rel)
    return norm.lower() if _is_case_insensitive_fs() else norm


_PROTECTED_KB_PREFIX_NAMES = tuple(
    d + "/" for d in (_SKIP_KB_DIRS | frozenset({"backups", "_proposed", "conflicts", "reports", "extracts"}))
)


def _is_protected_kb_rel(rel: str) -> bool:
    fk = _fs_key(rel)
    skip_files = {_fs_key(f) for f in _SKIP_KB_FILES}
    if fk in skip_files:
        return True
    return any(fk.startswith(_fs_key(p)) for p in _PROTECTED_KB_PREFIX_NAMES)


def _build_case_map(items: list[str] | set[str], label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in sorted(items):
        fk = _fs_key(raw)
        if fk in out and out[fk] != raw:
            raise ValueError(f"AMBIGUOUS_CANONICAL_PATH: {label} '{raw}' collides canonically with '{out[fk]}'")
        out[fk] = raw
    return out


def _safe_backups_dir(kb_dir: Path, project_root: Path | None = None) -> Path:
    bk_parent = kb_dir / "backups"
    stop_at = project_root if project_root is not None else kb_dir.parent
    if C.has_reparse_ancestor(bk_parent, stop_at=stop_at) or (os.path.lexists(bk_parent) and C.is_reparse_point(bk_parent)):
        raise ValueError("Unsafe symlink/reparse ancestor on .domain-kb/backups")
    return bk_parent


def _validate_proposed_dir(proposed_dir: Path) -> None:
    if C.is_reparse_point(proposed_dir) or not proposed_dir.is_dir():
        raise ValueError("Invalid or ReparsePoint proposed-dir")
    if C.has_reparse_ancestor(proposed_dir):
        raise ValueError("ReparsePoint ancestor refused for proposed-dir")


def _index_md_user_blocks_digest(kb_dir: Path) -> str | None:
    idx_p = kb_dir / "index.md"
    if not os.path.lexists(idx_p):
        return None
    if C.is_reparse_point(idx_p) or not idx_p.is_file():
        raise ValueError("Unsafe index.md reparse point or non-file")
    txt = idx_p.read_text(encoding="utf-8", errors="replace")
    default_notes_inner = "## User Notes (Preserved Across Rebuilds)\n\nAdd manual notes here."
    custom_notes: list[str] = []
    for blk in BKI._USER_NOTES_RE.findall(txt):
        inner = blk.replace("<!-- USER-NOTES:START -->", "").replace("<!-- USER-NOTES:END -->", "")
        inner_norm = inner.replace("\r\n", "\n").strip()
        if inner_norm and inner_norm != default_notes_inner:
            custom_notes.append(inner_norm)
    custom_maps: list[str] = []
    for blk in BKI._DOMAIN_MAPS_RE.findall(txt):
        inner = blk.replace("<!-- DOMAIN-MAPS:START -->", "").replace("<!-- DOMAIN-MAPS:END -->", "")
        inner_norm = inner.replace("\r\n", "\n").strip()
        if inner_norm:
            custom_maps.append(inner_norm)
    if not custom_notes and not custom_maps:
        return None
    payload = json.dumps({"notes": custom_notes, "maps": custom_maps}, ensure_ascii=False, sort_keys=True)
    return C.sha256_bytes(payload.encode("utf-8"))


def _new_tx_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = k32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            code = ctypes.c_ulong(0)
            ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok and code.value == 259)
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _try_reclaim_stale_lock(lock_path: Path) -> bool:
    """Return True if a dead/corrupt stale lockfile was safely removed."""
    try:
        raw = lock_path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return False
    pid: int | None = None
    if ":" in raw:
        try:
            pid = int(raw.split(":", 1)[0].strip())
        except ValueError:
            pid = None
    if pid is not None and _pid_is_alive(pid):
        return False
    try:
        lock_path.unlink()
        return True
    except OSError:
        return False


@contextmanager
def _tx_lock(kb_dir: Path, project_root: Path, *, allow_stale_reclaim: bool = False) -> Iterator[None]:
    """Exclusive lockfile preventing concurrent builder mutations (R2-05) with dead-PID reclaim for recover."""
    kb_dir.mkdir(parents=True, exist_ok=True)
    lock_path = C.safe_resolve_within(project_root, kb_dir / ".tx.lock", allow_missing=True, refuse_hardlink=True)
    fd: int | None = None
    acquired = False
    try:
        for attempt in range(2):
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                acquired = True
                break
            except FileExistsError as exc:
                if allow_stale_reclaim and attempt == 0 and _try_reclaim_stale_lock(lock_path):
                    continue
                raise RuntimeError("Concurrent transaction lock held (.domain-kb/.tx.lock)") from exc
        assert fd is not None
        os.write(fd, f"{os.getpid()}:{C.utc_now_iso()}\n".encode("utf-8"))
        os.close(fd)
        fd = None
        yield
    finally:
        if fd is not None:
            os.close(fd)
        if acquired and lock_path.exists():
            try:
                lock_path.unlink()
            except OSError:
                pass


def _assert_no_pending_tx(kb_dir: Path, *, project_root: Path | None = None) -> None:
    bk_parent = _safe_backups_dir(kb_dir, project_root=project_root)
    if not bk_parent.is_dir():
        return
    for child in sorted(bk_parent.iterdir()):
        if not child.is_dir() or C.is_reparse_point(child) or not _TX_ID_RE.match(child.name):
            continue
        jp = child / "journal.json"
        if C.has_reparse_ancestor(jp, stop_at=bk_parent) or not jp.is_file() or C.is_reparse_point(jp):
            continue
        j = json.loads(jp.read_text(encoding="utf-8"))
        if j.get("phase") in ("staging", "swapping", "recovery_incomplete"):
            raise RuntimeError(f"Pending or incomplete transaction '{child.name}' (phase={j.get('phase')}); run recover first")


def _conflict_diff_name(scope: str, rel: str, tx_id: str) -> str:
    safe_scope = re.sub(r"[^A-Za-z0-9_-]", "_", scope)
    safe_rel = re.sub(r"[^A-Za-z0-9_.-]", "_", rel.replace("/", "__"))
    digest8 = C.sha256_bytes(f"{scope}::{rel}".encode("utf-8"))[:8]
    return f"{safe_scope}__{safe_rel}__{digest8}__{tx_id}.conflict.diff"


def _scan_sources(project_root: Path) -> dict[str, dict[str, Any]]:
    sources: dict[str, dict[str, Any]] = {}
    for cur_root, dirnames, filenames in os.walk(project_root, topdown=True, followlinks=False):
        wr = Path(cur_root)
        dirnames[:] = sorted(
            d for d in dirnames if d not in C.DEFAULT_EXCLUDED_DIRS and not C.is_reparse_point(wr / d)
        )
        for fn in sorted(filenames):
            fp = wr / fn
            if C.is_reparse_point(fp) or C.is_sensitive_filename(fn):
                continue
            rel = C.normalize_rel_posix(fp, project_root)
            try:
                st = fp.stat()
                sources[rel] = {
                    "sha256": C.sha256_file(fp),
                    "size": int(st.st_size),
                    "mtime_epoch": int(st.st_mtime),
                }
            except OSError:
                continue
    return sources


def _scan_kb_files(kb_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not kb_dir.is_dir():
        return out
    skip_dirs_k = {_fs_key(d) for d in _SKIP_KB_DIRS}
    skip_files_k = {_fs_key(f) for f in _SKIP_KB_FILES}
    for cur_root, dirnames, filenames in os.walk(kb_dir, topdown=True, followlinks=False):
        wr = Path(cur_root)
        dirnames[:] = sorted(d for d in dirnames if _fs_key(d) not in skip_dirs_k and not C.is_reparse_point(wr / d))
        for fn in sorted(filenames):
            fp = wr / fn
            if C.is_reparse_point(fp):
                continue
            if wr == kb_dir and _fs_key(fn) in skip_files_k:
                continue
            out[fp.relative_to(kb_dir).as_posix()] = C.sha256_file(fp)
    return out


def _scan_skill_files(skill_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for cur_root, dirnames, filenames in os.walk(skill_dir, topdown=True, followlinks=False):
        wr = Path(cur_root)
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not C.is_reparse_point(wr / d))
        for fn in sorted(filenames):
            if fn.endswith(".pyc") or fn == C.BUILDER_META_FILENAME:
                continue
            fp = wr / fn
            if C.is_reparse_point(fp):
                raise ValueError(f"ReparsePoint refused inside skill {skill_dir.name}: {fn}")
            out[fp.relative_to(skill_dir).as_posix()] = C.sha256_file(fp)
    return out


def _validate_rel_key(rel: str, label: str) -> None:
    if not isinstance(rel, str) or not rel or "\\" in rel or ":" in rel or rel.startswith("/"):
        raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid relative path in {label}: {rel!r}")
    if PurePosixPath(rel).is_absolute() or Path(rel).is_absolute():
        raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: absolute path refused in {label}: {rel!r}")
    parts = rel.split("/")
    for seg in parts:
        if not seg or seg in (".", "..") or C._RESERVED_WIN_NAMES.match(seg) or seg.endswith((".", " ")):
            raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: unsafe segment '{seg}' in {label}: {rel!r}")


def _resolve_kb_rel_strict(project_root: Path, kb_dir: Path, rel: str, label: str) -> Path:
    """Guarantee relative path stays strictly inside canonical kb_dir/.domain-kb/ (R2-01, R2-07)."""
    _validate_rel_key(rel, label)
    resolved = C.safe_resolve_within(kb_dir, rel, allow_missing=True, refuse_hardlink=True)
    return C.resolve_kb_dir(project_root, resolved, allow_missing=True, allow_subdirs=True)


def _norm_root_kb_dir(project_root: Path, kb_rel: str = ".domain-kb", *, allow_missing: bool = False) -> tuple[Path, str]:
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=allow_missing, allow_subdirs=False)
    return kb_dir, C.normalize_rel_posix(kb_dir, project_root)


def _load_state(kb_dir: Path, project_root: Path) -> dict[str, Any]:
    sp = kb_dir / "state.json"
    if not os.path.lexists(sp):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: missing .domain-kb/state.json (run snapshot first)")
    if C.is_reparse_point(sp) or not sp.is_file():
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: unsafe state.json")
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid JSON ({type(exc).__name__})") from exc
    req = ("schema_version", "generator", "generation_id", "sources", "kb_files", "generated_skills")
    if not isinstance(data, dict) or any(k not in data for k in req):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: missing required state keys")
    if data.get("schema_version") != C.STATE_SCHEMA_VERSION or data.get("generator") != C.GENERATOR_ID:
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: foreign generator or schema_version")
    if not isinstance(data.get("generation_id"), str) or not _TX_ID_RE.match(data["generation_id"]):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid generation_id")
    if data.get("project_root_tag") != project_root.name:
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: project_root_tag mismatch (foreign state)")

    # Deep nested schema validation (R2-03).
    if not isinstance(data["sources"], dict):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: sources must be object")
    for rel, meta in data["sources"].items():
        _validate_rel_key(rel, "sources")
        if (
            not isinstance(meta, dict)
            or not isinstance(meta.get("sha256"), str)
            or not _SHA256_RE.match(meta["sha256"])
            or type(meta.get("size")) is not int
            or type(meta.get("mtime_epoch")) is not int
        ):
            raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid source record '{rel}'")

    if not isinstance(data["kb_files"], dict):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: kb_files must be object")
    for rel, digest in data["kb_files"].items():
        _validate_rel_key(rel, "kb_files")
        if not isinstance(digest, str) or not _SHA256_RE.match(digest):
            raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid kb_files hash '{rel}'")

    if not isinstance(data["generated_skills"], dict):
        raise ValueError("REFUSE_CORRUPT_OR_FOREIGN_STATE: generated_skills must be object")
    for sname, srec in data["generated_skills"].items():
        if not C.validate_skill_slug(sname) or not isinstance(srec, dict):
            raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid skill record '{sname}'")
        if not isinstance(srec.get("files"), dict) or not isinstance(srec.get("tree_sha256"), str) or not _SHA256_RE.match(srec["tree_sha256"]):
            raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: malformed generated_skills['{sname}']")
        for rel, digest in srec["files"].items():
            _validate_rel_key(rel, f"generated_skills.{sname}.files")
            if not isinstance(digest, str) or not _SHA256_RE.match(digest):
                raise ValueError(f"REFUSE_CORRUPT_OR_FOREIGN_STATE: invalid skill file hash '{sname}/{rel}'")

    return data


def _source_topic_map(kb_dir: Path, project_root: Path | None = None) -> dict[str, list[str]]:
    reg_path = kb_dir / "source-registry.json"
    mapping: dict[str, list[str]] = {}
    stop_at = project_root or kb_dir.parent
    if not os.path.lexists(reg_path) or C.is_reparse_point(reg_path) or C.has_reparse_ancestor(reg_path, stop_at=stop_at):
        return mapping
    if project_root is not None:
        reg_path = C.safe_resolve_within(project_root, reg_path, allow_missing=True)
    if not reg_path.is_file():
        return mapping
    try:
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        for s in reg.get("sources", []):
            if isinstance(s, dict) and s.get("local_path"):
                rel = _strip_dot_slash(str(s["local_path"]))
                topics_raw = list(s.get("relevant_topics") or []) + list(s.get("topics") or [])
                merged = set(mapping.get(rel, [])) | {str(t) for t in topics_raw if str(t).strip()}
                mapping[rel] = sorted(merged)
    except (OSError, json.JSONDecodeError):
        pass
    return mapping


def _extract_source_rel_paths(items: list[Any]) -> set[str]:
    paths: set[str] = set()
    for item in items:
        if isinstance(item, str):
            val = item
        elif isinstance(item, dict):
            val = str(item.get("rel_path") or item.get("path") or item.get("local_path") or "")
        else:
            val = ""
        norm = _strip_dot_slash(val.strip())
        if norm:
            paths.add(norm)
    return paths


def _infer_registry_role(src: dict[str, Any], schema_version: str = "2.0.0") -> str:
    norm = E.normalize_source_record(src, schema_version)
    role = str(norm.get("source_role") or "UNVERIFIED")
    if role == "PRIMARY_USER_MATERIAL" and not E.is_valid_primary_source(norm):
        return "UNVERIFIED"
    return role


def _find_stale_supplementary_mappings(
    kb_dir: Path,
    changed_local_paths: set[str],
    added_local_paths: set[str],
    live_sources: dict[str, dict[str, Any]],
    *,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Detect supplementary sources/claims invalidated by changed or new primary local materials."""
    reg_path = kb_dir / "source-registry.json"
    claims_path = kb_dir / "claims.json"
    stop_at = project_root or kb_dir.parent
    if (
        not os.path.lexists(reg_path)
        or C.is_reparse_point(reg_path)
        or C.has_reparse_ancestor(reg_path, stop_at=stop_at)
        or not reg_path.is_file()
    ):
        return {
            "primary_sources_changed": [],
            "stale_supplementary_mappings": [],
            "reassess_supplementary_sources": [],
        }
    if project_root is not None:
        reg_path = C.safe_resolve_within(project_root, reg_path, allow_missing=True)
    try:
        reg_data = json.loads(reg_path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {
            "primary_sources_changed": [],
            "stale_supplementary_mappings": [],
            "reassess_supplementary_sources": [],
        }
    reg_schema_version = str(reg_data.get("schema_version") or "2.0.0") if isinstance(reg_data, dict) else "2.0.0"
    sources = reg_data.get("sources") if isinstance(reg_data, dict) else []
    if not isinstance(sources, list):
        sources = []

    claims: list[dict[str, Any]] = []
    if (
        os.path.lexists(claims_path)
        and not C.is_reparse_point(claims_path)
        and not C.has_reparse_ancestor(claims_path, stop_at=stop_at)
        and claims_path.is_file()
    ):
        try:
            cp = C.safe_resolve_within(project_root, claims_path, allow_missing=True) if project_root is not None else claims_path
            cdata = json.loads(cp.read_text(encoding="utf-8", errors="replace"))
            if isinstance(cdata, dict) and isinstance(cdata.get("claims"), list):
                claims = [c for c in cdata["claims"] if isinstance(c, dict)]
        except Exception:
            claims = []

    live_norm: dict[str, str] = {}
    for k, v in (live_sources or {}).items():
        nk = _strip_dot_slash(str(k).strip())
        if isinstance(v, dict):
            live_norm[nk] = str(v.get("sha256") or v.get("content_hash") or "")
        elif isinstance(v, str):
            live_norm[nk] = v

    changed_primary_ids: set[str] = set()
    changed_primary_topics: set[str] = set()
    primary_sources_changed: list[dict[str, Any]] = []
    supplementary_sources: list[dict[str, Any]] = []

    for src in sources:
        if not isinstance(src, dict):
            continue
        sid = str(src.get("source_id") or "").strip()
        role = _infer_registry_role(src, reg_schema_version)
        loc = _strip_dot_slash(str(src.get("local_path") or "").strip())
        if role == "PRIMARY_USER_MATERIAL":
            reg_hash = str(src.get("content_hash") or "").strip()
            live_hash = live_norm.get(loc, "") if loc else ""
            is_changed = False
            reason = ""
            if loc and loc in changed_local_paths:
                is_changed = True
                reason = "changed_or_deleted_in_diff"
            elif loc and loc in live_norm and reg_hash and live_hash and live_hash != reg_hash:
                is_changed = True
                reason = "content_hash_diverged_from_registry"
            elif loc and live_norm and loc not in live_norm:
                is_changed = True
                reason = "primary_file_missing_on_disk"
            if is_changed:
                changed_primary_ids.add(sid)
                for t in list(src.get("relevant_topics") or []) + list(src.get("topics") or []):
                    ts = C.fold_vietnamese(str(t)).strip()
                    if ts:
                        changed_primary_topics.add(ts)
                primary_sources_changed.append({
                    "source_id": sid,
                    "local_path": loc,
                    "reason": reason,
                })
        elif role.startswith("SUPPLEMENTARY_"):
            supplementary_sources.append(src)

    stale_supplementary_mappings: list[dict[str, Any]] = []
    stale_sid_set: set[str] = set()
    for ss in supplementary_sources:
        sid = str(ss.get("source_id") or "").strip()
        linked_pids = {str(x).strip() for x in (ss.get("primary_source_ids") or []) if str(x).strip()}
        linked_topics = {
            C.fold_vietnamese(str(x)).strip()
            for x in (list(ss.get("supported_local_topics") or []) + list(ss.get("relevant_topics") or []) + list(ss.get("topics") or []))
            if str(x).strip()
        }
        hit_pids = sorted(linked_pids & changed_primary_ids)
        hit_topics = sorted(t for t in linked_topics if E._topic_overlaps(t, changed_primary_topics))

        affected_claims: list[str] = []
        for clm in claims:
            cid = str(clm.get("claim_id") or "").strip()
            ev_sids = {
                str(ev.get("source_id") or "").strip()
                for ev in (clm.get("evidence") or [])
                if isinstance(ev, dict)
            }
            clm_sup_sids = {str(x).strip() for x in (clm.get("supplementary_source_ids") or []) if str(x).strip()} | ev_sids
            clm_pri_sids = {str(x).strip() for x in (clm.get("primary_source_ids") or []) if str(x).strip()}
            clm_topics = {C.fold_vietnamese(str(x)).strip() for x in (clm.get("supported_local_topics") or []) if str(x).strip()}
            if sid in clm_sup_sids and (
                (clm_pri_sids & changed_primary_ids)
                or any(E._topic_overlaps(ct, changed_primary_topics) for ct in clm_topics)
                or bool(hit_pids)
                or bool(hit_topics)
            ):
                if cid:
                    affected_claims.append(cid)

        if hit_pids or hit_topics or affected_claims:
            stale_sid_set.add(sid)
            stale_supplementary_mappings.append({
                "source_id": sid,
                "source_role": _infer_registry_role(ss, reg_schema_version),
                "affected_primary_source_ids": hit_pids,
                "affected_local_topics": hit_topics,
                "affected_claim_ids": sorted(set(affected_claims)),
                "reason": "linked primary material changed; supplementary mapping invalidated pending re-verification",
            })

    added_local_non_cache = sorted(
        p for p in added_local_paths if not C.is_external_cache_path(p)
    )
    reassess_supplementary_sources: list[dict[str, Any]] = []
    if added_local_non_cache or changed_primary_ids:
        for ss in supplementary_sources:
            sid = str(ss.get("source_id") or "").strip()
            reasons: list[str] = []
            if sid in stale_sid_set:
                reasons.append("linked_primary_changed")
            if added_local_non_cache:
                reasons.append("new_local_document_added")
            if reasons:
                reassess_supplementary_sources.append({
                    "source_id": sid,
                    "source_role": _infer_registry_role(ss, reg_schema_version),
                    "added_local_paths": added_local_non_cache,
                    "reasons": reasons,
                })

    return {
        "primary_sources_changed": primary_sources_changed,
        "stale_supplementary_mappings": stale_supplementary_mappings,
        "reassess_supplementary_sources": reassess_supplementary_sources,
    }


def _find_stale_claims(
    kb_dir: Path,
    live_sources: dict[str, dict[str, Any]],
    *,
    project_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Detect claims whose cited source hashes/files diverge from registry or live local files (R1-16, R2-14)."""
    reg_path = kb_dir / "source-registry.json"
    claims_path = kb_dir / "claims.json"
    stop_at = project_root or kb_dir.parent
    if not os.path.lexists(reg_path) or not os.path.lexists(claims_path):
        return []
    if (
        C.is_reparse_point(reg_path)
        or C.is_reparse_point(claims_path)
        or C.has_reparse_ancestor(reg_path, stop_at=stop_at)
        or C.has_reparse_ancestor(claims_path, stop_at=stop_at)
        or not reg_path.is_file()
        or not claims_path.is_file()
    ):
        return []
    try:
        rp = C.safe_resolve_within(project_root, reg_path, allow_missing=True) if project_root is not None else reg_path
        cp = C.safe_resolve_within(project_root, claims_path, allow_missing=True) if project_root is not None else claims_path
        reg = json.loads(rp.read_text(encoding="utf-8"))
        claims_data = json.loads(cp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [{"claim_id": "__SCHEMA__", "source_id": "*", "reason": "corrupt_registry_or_claims"}]
    if not isinstance(reg, dict) or not isinstance(claims_data, dict):
        return [{"claim_id": "__SCHEMA__", "source_id": "*", "reason": "corrupt_registry_or_claims"}]
    src_by_id = {s.get("source_id"): s for s in reg.get("sources", []) if isinstance(s, dict) and s.get("source_id")}
    stale: list[dict[str, Any]] = []
    for clm in claims_data.get("claims", []):
        if not isinstance(clm, dict):
            continue
        cid = str(clm.get("claim_id") or "")
        ev_rows: list[tuple[str, str]] = []
        for ev in clm.get("evidence", []):
            if isinstance(ev, dict):
                ev_rows.append((str(ev.get("source_id") or ""), str(ev.get("source_content_hash") or "").lower()))
        if not ev_rows:
            for sid_raw in clm.get("source_ids", []):
                ev_rows.append((str(sid_raw or ""), ""))
        for sid, ev_h in ev_rows:
            src = src_by_id.get(sid)
            if not src:
                stale.append({"claim_id": cid, "source_id": sid, "reason": "missing_source"})
                continue
            reg_h = str(src.get("content_hash") or "").lower()
            lpath = _strip_dot_slash(str(src.get("local_path") or ""))
            if lpath:
                live_info = live_sources.get(lpath)
                if live_info is None:
                    stale.append({"claim_id": cid, "source_id": sid, "reason": "missing_local_file"})
                    continue
                live_h = str(live_info.get("sha256") or "").lower()
            else:
                live_h = reg_h
            if ev_h and ((reg_h and ev_h != reg_h) or (live_h and ev_h != live_h)):
                stale.append({"claim_id": cid, "source_id": sid, "reason": "source_hash_changed"})
            elif not ev_h and lpath and reg_h and live_h != reg_h:
                stale.append({"claim_id": cid, "source_id": sid, "reason": "source_hash_changed"})
    return stale


def _discover_builder_skills(
    project_root: Path,
    managed_skills: set[str],
    explicit: list[str] | None,
    *,
    adopt_new: bool = False,
) -> list[str]:
    skills_dir = project_root / ".agents" / "skills"
    if not skills_dir.is_dir():
        if explicit is not None and any(s.strip() for s in explicit):
            raise ValueError("Skills directory missing (.agents/skills) for requested explicit skills")
        return []
    central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}
    managed_low = {n.lower() for n in managed_skills}
    if explicit is not None:
        picked: list[str] = []
        for s in explicit:
            name = s.strip()
            if not name:
                continue
            if name.lower() in managed_low or name.lower() in central_low:
                raise ValueError(f"UNMANAGED_REFUSED: cannot claim central/managed skill '{name}'")
            sd = C.resolve_builder_skill_dir(project_root, name, allow_missing=False)
            if not sd.is_dir():
                raise ValueError(f"Skill directory missing: {name}")
            meta_p = sd / C.BUILDER_META_FILENAME
            if not meta_p.is_file():
                if not adopt_new:
                    raise ValueError(
                        f"UNMANAGED_REFUSED: '{name}' lacks {C.BUILDER_META_FILENAME}; pass --adopt-new to claim brand-new generated skills"
                    )
            else:
                if C.is_reparse_point(meta_p):
                    raise ValueError(f"ReparsePoint metadata refused for '{name}'")
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                if m.get("generator") != C.GENERATOR_ID or m.get("skill_name") != name:
                    raise ValueError(f"UNMANAGED_REFUSED: foreign ownership metadata in '{name}'")
            picked.append(name)
        return sorted(set(picked))
    owned: list[str] = []
    for child in sorted(skills_dir.iterdir()):
        if C.is_reparse_point(child) or not child.is_dir():
            continue
        if child.name.lower() in managed_low or child.name.lower() in central_low:
            continue
        meta_p = child / C.BUILDER_META_FILENAME
        if meta_p.is_file() and not C.is_reparse_point(meta_p):
            try:
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                if m.get("generator") == C.GENERATOR_ID and m.get("skill_name") == child.name:
                    owned.append(child.name)
            except (OSError, json.JSONDecodeError):
                continue
    return owned


def take_snapshot(
    project_root: Path,
    kb_rel: str = ".domain-kb",
    explicit_skills: list[str] | None = None,
    *,
    adopt_new: bool = False,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=True)
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    with _tx_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _assert_no_pending_tx(kb_dir, project_root=project_root)
        managed = C.read_installed_skills_ledger(project_root)
        skills = _discover_builder_skills(project_root, managed, explicit_skills, adopt_new=adopt_new)
        gen_id = _new_tx_id()

        gen_state: dict[str, Any] = {}
        for sname in skills:
            sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=False)
            files = _scan_skill_files(sd)
            meta = {
                "generator": C.GENERATOR_ID,
                "generator_version": C.GENERATOR_VERSION,
                "skill_name": sname,
                "kb_dir": C.normalize_rel_posix(kb_dir, project_root),
                "generation_id": gen_id,
                "updated_utc": C.utc_now_iso(),
            }
            C.atomic_write_json(sd / C.BUILDER_META_FILENAME, meta, project_root=project_root)
            gen_state[sname] = {
                "files": files,
                "tree_sha256": C.tree_sha256(sd, exclude_names=frozenset({C.BUILDER_META_FILENAME})),
                "generation_id": gen_id,
            }

        state = {
            "schema_version": C.STATE_SCHEMA_VERSION,
            "project_root_tag": project_root.name,
            "generator": C.GENERATOR_ID,
            "generator_version": C.GENERATOR_VERSION,
            "generation_id": gen_id,
            "updated_utc": C.utc_now_iso(),
            "sources": _scan_sources(project_root),
            "kb_files": _scan_kb_files(kb_dir),
            "generated_skills": gen_state,
        }
        C.atomic_write_json(kb_dir / "state.json", state, project_root=project_root)
        return {"status": "OK", "generation_id": gen_id, "sources": len(state["sources"]), "kb_files": len(state["kb_files"]), "generated_skills": skills}


def _classify_three_way(
    oh: str | None,
    lh: str | None,
    ph: str | None,
    *,
    topic_impacted: bool,
    has_proposed_dir: bool,
) -> str:
    if oh is None:
        return "SAFE_TO_UPDATE" if lh is None else "USER_MODIFIED_PRESERVE"
    if lh == oh:
        return "SAFE_TO_UPDATE"
    # Live file differs from recorded baseline (user modified or deleted).
    if has_proposed_dir:
        if ph is not None and ph != oh:
            return "CONFLICT_USER_AND_SOURCE"
        return "USER_MODIFIED_PRESERVE"
    return "CONFLICT_USER_AND_SOURCE" if topic_impacted else "USER_MODIFIED_PRESERVE"


def _diff_changes_internal(
    project_root: Path,
    kb_rel: str = ".domain-kb",
    *,
    proposed_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, dict[str, str]]]:
    if proposed_dir is not None:
        _validate_proposed_dir(proposed_dir)
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=False)
    state = _load_state(kb_dir, project_root)
    managed = C.read_installed_skills_ledger(project_root)
    live_sources = _scan_sources(project_root)
    old_sources = state["sources"]

    added = sorted(k for k in live_sources if k not in old_sources)
    deleted = sorted(k for k in old_sources if k not in live_sources)
    modified = sorted(k for k in live_sources if k in old_sources and live_sources[k]["sha256"] != old_sources[k]["sha256"])

    src_topics = _source_topic_map(kb_dir, project_root=project_root)
    changed_sources = sorted(set(added + deleted + modified))
    impacted_topics: set[str] = set()
    for cs in changed_sources:
        for t in src_topics.get(cs, []):
            impacted_topics.add(t)

    live_kb = _scan_kb_files(kb_dir)
    old_kb = state["kb_files"]
    kb_changed = sorted(k for k in set(live_kb) | set(old_kb) if live_kb.get(k) != old_kb.get(k))
    impacted_kb = sorted(
        {
            rel
            for rel in live_kb
            if any(C.fold_vietnamese(t) in C.fold_vietnamese(rel) for t in impacted_topics)
        }
    )

    has_prop = proposed_dir is not None
    kb_case_map = _build_case_map(set(live_kb) | set(old_kb), "kb_files")
    prop_kb_root = (proposed_dir / "kb") if proposed_dir else None
    prop_kb_hashes: dict[str, str] = {}
    if prop_kb_root and os.path.lexists(prop_kb_root):
        if C.is_reparse_point(prop_kb_root) or not prop_kb_root.is_dir():
            raise ValueError("Unsafe or invalid proposed kb/ directory")
        seen_kb_keys: dict[str, str] = {}
        for pf in sorted(prop_kb_root.rglob("*")):
            if C.is_reparse_point(pf) or C.has_reparse_ancestor(pf, stop_at=prop_kb_root):
                raise ValueError(f"ReparsePoint refused inside proposed/kb: {pf.name}")
            if pf.is_file():
                rel = pf.relative_to(prop_kb_root).as_posix()
                if _is_protected_kb_rel(rel):
                    continue
                fk = _fs_key(rel)
                if fk in seen_kb_keys:
                    raise ValueError(f"CASE_COLLISION_REFUSED: proposed/kb '{rel}' collides with '{seen_kb_keys[fk]}'")
                seen_kb_keys[fk] = rel
                canon_rel = kb_case_map.get(fk, rel)
                prop_kb_hashes[canon_rel] = C.sha256_file(pf)

    all_kb_rels = set(live_kb) | set(old_kb) | set(prop_kb_hashes)
    kb_file_statuses: dict[str, str] = {}
    for rel in sorted(all_kb_rels):
        oh = old_kb.get(rel)
        lh = live_kb.get(rel)
        ph = prop_kb_hashes.get(rel)
        t_imp = any(C.fold_vietnamese(t) in C.fold_vietnamese(rel) for t in impacted_topics)
        kb_file_statuses[rel] = _classify_three_way(oh, lh, ph, topic_impacted=t_imp, has_proposed_dir=has_prop)

    skill_file_statuses: dict[str, dict[str, str]] = {}
    live_skill_hashes_by_name: dict[str, dict[str, str]] = {}
    generation_drifts: list[str] = []
    unmanaged_refused: list[str] = []

    managed_low = {n.lower() for n in managed}
    central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}
    skills_root_live = project_root / ".agents" / "skills"
    live_skill_names: list[str] = []
    if skills_root_live.is_dir() and not C.is_reparse_point(skills_root_live):
        live_skill_names = sorted(d.name for d in skills_root_live.iterdir() if d.is_dir() and not C.is_reparse_point(d))
    skill_slug_case_map = _build_case_map(set(state["generated_skills"]) | set(live_skill_names), "skill_names")

    prop_skills_root = (proposed_dir / "skills") if proposed_dir else None
    prop_skill_dirs: dict[str, Path] = {}
    if prop_skills_root and os.path.lexists(prop_skills_root):
        if C.is_reparse_point(prop_skills_root) or not prop_skills_root.is_dir():
            raise ValueError("Unsafe or invalid proposed skills/ directory")
        seen_prop_skills: dict[str, str] = {}
        for sd_prop in sorted(prop_skills_root.iterdir()):
            if C.is_reparse_point(sd_prop):
                raise ValueError(f"ReparsePoint refused inside proposed/skills: {sd_prop.name}")
            if sd_prop.is_dir():
                sfk = _fs_key(sd_prop.name)
                if sfk in seen_prop_skills:
                    raise ValueError(f"CASE_COLLISION_REFUSED: proposed/skills '{sd_prop.name}' collides with '{seen_prop_skills[sfk]}'")
                seen_prop_skills[sfk] = sd_prop.name
                canon_sname = skill_slug_case_map.get(sfk, sd_prop.name)
                prop_skill_dirs[canon_sname] = sd_prop

    def _collect_prop_skill_hashes(prop_sd: Path | None, case_map: dict[str, str]) -> dict[str, str]:
        out_h: dict[str, str] = {}
        if prop_sd is None or not prop_sd.is_dir():
            return out_h
        seen_srels: dict[str, str] = {}
        for pf in sorted(prop_sd.rglob("*")):
            if C.is_reparse_point(pf) or C.has_reparse_ancestor(pf, stop_at=prop_sd):
                raise ValueError(f"ReparsePoint refused inside proposed skill: {pf.name}")
            if pf.is_file() and pf.name != C.BUILDER_META_FILENAME:
                srel = pf.relative_to(prop_sd).as_posix()
                fk = _fs_key(srel)
                if fk in seen_srels:
                    raise ValueError(f"CASE_COLLISION_REFUSED: proposed skill file '{srel}' collides with '{seen_srels[fk]}'")
                seen_srels[fk] = srel
                out_h[case_map.get(fk, srel)] = C.sha256_file(pf)
        return out_h

    for sname, srec in sorted(state["generated_skills"].items()):
        if sname.lower() in managed_low or sname.lower() in central_low:
            unmanaged_refused.append(sname)
            continue
        sd = project_root / ".agents" / "skills" / sname
        prop_skill_dir = prop_skill_dirs.get(sname)
        if not sd.is_dir() or C.is_reparse_point(sd):
            old_files_del: dict[str, str] = srec.get("files", {})
            del_case_map = _build_case_map(set(old_files_del), f"skill.{sname}.deleted")
            prop_s_hashes = _collect_prop_skill_hashes(prop_skill_dir, del_case_map)
            all_del_rels = set(old_files_del) | set(prop_s_hashes)
            live_skill_hashes_by_name[sname] = {}
            if all_del_rels and not sd.exists():
                fmap_del: dict[str, str] = {}
                for rel in sorted(all_del_rels):
                    oh = old_files_del.get(rel)
                    ph = prop_s_hashes.get(rel)
                    t_imp = any(C.fold_vietnamese(t) in C.fold_vietnamese(f"{sname}/{rel}") for t in impacted_topics)
                    fmap_del[rel] = _classify_three_way(oh, None, ph, topic_impacted=t_imp, has_proposed_dir=has_prop)
                skill_file_statuses[sname] = fmap_del
            else:
                skill_file_statuses[sname] = {"__DIR__": "MISSING_OR_UNSAFE"}
            continue
        meta_p = sd / C.BUILDER_META_FILENAME
        if meta_p.is_file() and not C.is_reparse_point(meta_p):
            try:
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                if m.get("generation_id") != state["generation_id"]:
                    generation_drifts.append(f"{sname}:{m.get('generation_id')}!={state['generation_id']}")
            except (OSError, json.JSONDecodeError):
                generation_drifts.append(f"{sname}:CORRUPT_META")
        else:
            generation_drifts.append(f"{sname}:MISSING_META")

        live_files = _scan_skill_files(sd)
        live_skill_hashes_by_name[sname] = live_files
        old_files: dict[str, str] = srec.get("files", {})
        srel_case_map = _build_case_map(set(live_files) | set(old_files), f"skill.{sname}")
        prop_s_hashes = _collect_prop_skill_hashes(prop_skill_dir, srel_case_map)
        all_rels = set(live_files) | set(old_files) | set(prop_s_hashes)

        fmap: dict[str, str] = {}
        for rel in sorted(all_rels):
            oh = old_files.get(rel)
            lh = live_files.get(rel)
            ph = prop_s_hashes.get(rel)
            t_imp = any(C.fold_vietnamese(t) in C.fold_vietnamese(f"{sname}/{rel}") for t in impacted_topics)
            fmap[rel] = _classify_three_way(oh, lh, ph, topic_impacted=t_imp, has_proposed_dir=has_prop)
        skill_file_statuses[sname] = fmap

    for prop_sname in sorted(prop_skill_dirs):
        if prop_sname in state["generated_skills"]:
            continue
        if prop_sname.lower() in managed_low or prop_sname.lower() in central_low or prop_sname in live_skill_names:
            if prop_sname not in unmanaged_refused:
                unmanaged_refused.append(prop_sname)

    skill_non_safe = any(st != "SAFE_TO_UPDATE" for fmap in skill_file_statuses.values() for st in fmap.values())
    kb_non_safe = any(st != "SAFE_TO_UPDATE" for st in kb_file_statuses.values())
    stale_claims = _find_stale_claims(kb_dir, live_sources, project_root=project_root)
    changed_local_paths = _extract_source_rel_paths(modified) | _extract_source_rel_paths(deleted)
    added_local_paths = _extract_source_rel_paths(added)
    sup_impact = _find_stale_supplementary_mappings(
        kb_dir, changed_local_paths, added_local_paths, live_sources, project_root=project_root
    )
    primary_sources_changed = sup_impact["primary_sources_changed"]
    stale_supplementary_mappings = sup_impact["stale_supplementary_mappings"]
    reassess_supplementary_sources = sup_impact["reassess_supplementary_sources"]
    diff_out = {
        "generation_id": state["generation_id"],
        "sources": {"added": added, "modified": modified, "deleted_stale": deleted},
        "impacted_topics": sorted(impacted_topics),
        "impacted_kb_files": impacted_kb,
        "stale_claims": stale_claims,
        "primary_sources_changed": primary_sources_changed,
        "stale_supplementary_mappings": stale_supplementary_mappings,
        "reassess_supplementary_sources": reassess_supplementary_sources,
        "kb_files_changed": kb_changed,
        "kb_files": kb_file_statuses,
        "generation_drifts": generation_drifts,
        "unmanaged_refused": unmanaged_refused,
        "skill_files": skill_file_statuses,
        "has_changes": bool(
            added
            or modified
            or deleted
            or kb_changed
            or kb_non_safe
            or skill_non_safe
            or generation_drifts
            or stale_claims
            or primary_sources_changed
            or stale_supplementary_mappings
            or reassess_supplementary_sources
        ),
    }
    return diff_out, live_kb, live_skill_hashes_by_name


def diff_changes(
    project_root: Path,
    kb_rel: str = ".domain-kb",
    *,
    proposed_dir: Path | None = None,
) -> dict[str, Any]:
    diff_out, _, _ = _diff_changes_internal(project_root, kb_rel, proposed_dir=proposed_dir)
    return diff_out


def _copy_dir_validated(
    src: Path,
    dst: Path,
    project_root: Path,
    *,
    exclude_dirs: frozenset[str] = frozenset(),
    use_sqlite_backup: bool = False,
) -> dict[str, str]:
    """Copy directory safely with per-file containment validation and SQLite Backup API (R2-01, R2-06)."""
    C.safe_resolve_within(project_root, dst, allow_missing=True, refuse_hardlink=True)
    dst.mkdir(parents=True, exist_ok=True)
    copied_hashes: dict[str, str] = {}
    for cur_root, dirnames, filenames in os.walk(src, topdown=True, followlinks=False):
        wr = Path(cur_root)
        rel_dir = wr.relative_to(src)
        dirnames[:] = sorted(d for d in dirnames if d not in exclude_dirs and d != "__pycache__" and not C.is_reparse_point(wr / d))
        for fn in sorted(filenames):
            if fn.endswith(".pyc") or fn in _LOCK_FILENAMES:
                continue
            fp = wr / fn
            if C.is_reparse_point(fp):
                raise ValueError(f"ReparsePoint refused during copy: {fp.name}")
            rel = (rel_dir / fn).as_posix() if str(rel_dir) != "." else fn
            target_f = C.safe_resolve_within(project_root, dst / rel, allow_missing=True, refuse_hardlink=True)
            if use_sqlite_backup and fn == "kb.sqlite" and str(rel_dir) == ".":
                BKI.backup_sqlite_safe(fp, target_f, project_root)
            else:
                C.atomic_write_bytes(target_f, fp.read_bytes(), project_root=project_root)
            copied_hashes[rel] = C.sha256_file(target_f)
    return copied_hashes


def _create_backup_unlocked(
    kb_dir: Path,
    project_root: Path,
    state: dict[str, Any],
    managed: set[str],
    *,
    for_tx: bool = False,
) -> dict[str, Any]:
    db_path = kb_dir / "kb.sqlite"
    if db_path.is_file():
        BKI.checkpoint_sqlite_if_exists(db_path, project_root=project_root)

    tx_id = _new_tx_id()
    kb_rel_norm = C.normalize_rel_posix(kb_dir, project_root)
    bk_root = C.resolve_kb_dir(project_root, f"{kb_rel_norm}/backups/{tx_id}", allow_missing=True)
    if bk_root.exists():
        raise RuntimeError(f"Backup tx_id collision: {tx_id}")
    bk_root.mkdir(parents=True, exist_ok=True)

    kb_before_files = _copy_dir_validated(
        kb_dir,
        bk_root / "kb",
        project_root,
        exclude_dirs=_SKIP_KB_DIRS,
        use_sqlite_backup=True,
    )
    rs_bk = bk_root / "kb" / "research-state.json"
    if rs_bk.is_file():
        rs_bk.unlink()
        kb_before_files.pop("research-state.json", None)
    kb_hash = C.tree_sha256(bk_root / "kb")

    managed_low = {n.lower() for n in managed}
    central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}
    backed_skills: dict[str, dict[str, Any]] = {}
    for sname in sorted(state["generated_skills"]):
        if sname.lower() in managed_low or sname.lower() in central_low:
            continue
        sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
        if sd.is_dir() and not C.is_reparse_point(sd):
            fhashes = _copy_dir_validated(sd, bk_root / "skills" / sname, project_root)
            backed_skills[sname] = {
                "tree_sha256": C.tree_sha256(bk_root / "skills" / sname),
                "files": fhashes,
            }

    kb_after_init: dict[str, str] = {}
    after_skills_init: dict[str, dict[str, Any]] = {}
    if not for_tx:
        # Standalone backup MUST record live post-backup hashes so rollback refuses post-backup user edits (R2-02).
        kb_after_init = _scan_kb_files(kb_dir)
        state_p = kb_dir / "state.json"
        if state_p.is_file() and not C.is_reparse_point(state_p):
            kb_after_init["state.json"] = C.sha256_file(state_p)
        for sname, sinfo in backed_skills.items():
            sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
            if sd.is_dir() and not C.is_reparse_point(sd):
                after_skills_init[sname] = {
                    "tree_sha256": C.tree_sha256(sd),
                    "files": _scan_skill_files(sd),
                }

    journal = {
        "schema_version": "2.0.0",
        "tx_id": tx_id,
        "tx_type": "apply_update" if for_tx else "backup",
        "phase": "staging" if for_tx else "committed",
        "project_root_tag": project_root.name,
        "generation_id": state["generation_id"],
        "created_utc": C.utc_now_iso(),
        "kb_tree_sha256": kb_hash,
        "kb_before_files": kb_before_files,
        "kb_after_files": kb_after_init,
        "index_md_user_blocks_sha256": (_index_md_user_blocks_digest(kb_dir) if not for_tx else None),
        "kb_created_files": [],
        "kb_touched_files": [],
        "kb_written_hashes": {},
        "backed_skills": backed_skills,
        "after_skills": after_skills_init,
        "created_skills": [],
        "touched_skills": {},
    }
    C.atomic_write_json(bk_root / "journal.json", journal, project_root=project_root)
    return {"status": "OK", "tx_id": tx_id, "kb_tree_sha256": kb_hash, "backed_skills": sorted(backed_skills)}


def create_backup(project_root: Path, kb_rel: str = ".domain-kb", *, allow_unexcluded: bool = False) -> dict[str, Any]:
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=False)
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    with _tx_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _assert_no_pending_tx(kb_dir, project_root=project_root)
        state = _load_state(kb_dir, project_root)
        managed = C.read_installed_skills_ledger(project_root)
        return _create_backup_unlocked(kb_dir, project_root, state, managed)


def _write_conflict_diff(conflict_path: Path, live_text: str, proposed_text: str, rel_label: str, project_root: Path) -> None:
    diff_lines = list(
        difflib.unified_diff(
            live_text.splitlines(True),
            proposed_text.splitlines(True),
            fromfile=f"live/{rel_label}",
            tofile=f"proposed/{rel_label}",
        )
    )
    C.atomic_write_text(conflict_path, "".join(diff_lines), project_root=project_root)


def _stage_proposed_tree(proposed_dir: Path, root_subdir: str) -> dict[str, bytes]:
    base = proposed_dir / root_subdir
    out: dict[str, bytes] = {}
    if not os.path.lexists(base):
        return out
    if C.is_reparse_point(base) or not base.is_dir():
        raise ValueError(f"ReparsePoint or invalid directory refused inside proposed/{root_subdir}")
    seen_keys: dict[str, str] = {}
    for cur_root, dirnames, filenames in os.walk(base, topdown=True, followlinks=False):
        wr = Path(cur_root)
        bad_dirs = [d for d in dirnames if d != "__pycache__" and C.is_reparse_point(wr / d)]
        if bad_dirs:
            raise ValueError(f"ReparsePoint directory refused inside proposed-dir: {bad_dirs[0]}")
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            fp = wr / fn
            if C.is_reparse_point(fp):
                raise ValueError(f"ReparsePoint refused inside proposed-dir: {fp.name}")
            rel = fp.relative_to(base).as_posix()
            fk = _fs_key(rel)
            if fk in seen_keys:
                raise ValueError(f"CASE_COLLISION_REFUSED: proposed/{root_subdir} '{rel}' collides with '{seen_keys[fk]}'")
            seen_keys[fk] = rel
            out[rel] = fp.read_bytes()
    return out


def apply_update(
    project_root: Path,
    proposed_dir: Path,
    kb_rel: str = ".domain-kb",
    *,
    dry_run: bool = False,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    kb_dir, kb_rel_norm = _norm_root_kb_dir(project_root, kb_rel, allow_missing=False)
    _validate_proposed_dir(proposed_dir)
    if not dry_run:
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)

    def _plan(state: dict[str, Any], managed: set[str]) -> dict[str, Any]:
        diff, classified_live_kb, classified_live_skills = _diff_changes_internal(
            project_root, kb_rel, proposed_dir=proposed_dir
        )
        # Refuse update on generation drift (R2-03).
        if diff["generation_drifts"]:
            raise ValueError(f"DRIFT_GENERATION_ID: reconcile drift before apply-update: {', '.join(diff['generation_drifts'])}")
        # Stage all proposed payloads ONCE into memory (R2-05).
        prop_skills_bytes = _stage_proposed_tree(proposed_dir, "skills")
        prop_kb_bytes = _stage_proposed_tree(proposed_dir, "kb")
        central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}
        managed_low = {n.lower() for n in managed}
        skills_root_live = project_root / ".agents" / "skills"
        live_skill_names: list[str] = []
        if skills_root_live.is_dir() and not C.is_reparse_point(skills_root_live):
            live_skill_names = sorted(d.name for d in skills_root_live.iterdir() if d.is_dir() and not C.is_reparse_point(d))
        skill_slug_case_map = _build_case_map(set(state["generated_skills"]) | set(live_skill_names), "plan.skills")
        gen_skill_keys = {_fs_key(k) for k in state["generated_skills"]}
        live_kb_scan = _scan_kb_files(kb_dir)
        kb_case_map = _build_case_map(set(state["kb_files"]) | set(live_kb_scan) | set(diff["kb_files"]), "plan.kb")

        planned_skill_writes: list[tuple[str, str, bytes, str | None]] = []
        planned_skill_conflicts: list[tuple[str, str, bytes]] = []
        planned_kb_writes: list[tuple[str, bytes, str | None]] = []
        planned_kb_conflicts: list[tuple[str, bytes]] = []
        created_skills: set[str] = set()
        actions: list[dict[str, str]] = []
        conflicts: list[str] = []
        preserved: list[str] = []
        updated: list[str] = []

        # Partition proposed skill payloads by canonical skill slug.
        by_skill: dict[str, dict[str, bytes]] = {}
        seen_prop_slugs: dict[str, str] = {}
        for rel, data in sorted(prop_skills_bytes.items()):
            parts = rel.split("/", 1)
            if len(parts) != 2:
                continue
            raw_sname, srel = parts
            if srel == C.BUILDER_META_FILENAME:
                continue
            sfk = _fs_key(raw_sname)
            if sfk in seen_prop_slugs and seen_prop_slugs[sfk] != raw_sname:
                raise ValueError(f"CASE_COLLISION_REFUSED: proposed skill '{raw_sname}' collides with '{seen_prop_slugs[sfk]}'")
            seen_prop_slugs[sfk] = raw_sname
            canon_sname = skill_slug_case_map.get(sfk, raw_sname)
            by_skill.setdefault(canon_sname, {})[srel] = data

        for sname, raw_file_map in sorted(by_skill.items()):
            if sname.lower() in managed_low or sname.lower() in central_low:
                raise ValueError(f"UNMANAGED_REFUSED: proposed update collides with central/managed skill '{sname}'")
            dest_skill = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
            if dest_skill.exists() and _fs_key(sname) not in gen_skill_keys:
                raise ValueError(f"UNMANAGED_REFUSED: existing skill '{sname}' is not owned by domain-skill-builder")
            skill_deleted_by_user = (_fs_key(sname) in gen_skill_keys) and (not dest_skill.exists())
            if not dest_skill.exists() and not skill_deleted_by_user:
                created_skills.add(sname)
            srel_case_map = _build_case_map(
                set(state["generated_skills"].get(sname, {}).get("files", {}))
                | set(_scan_skill_files(dest_skill) if dest_skill.is_dir() else {}),
                f"plan.skill.{sname}",
            )
            fstatuses = diff["skill_files"].get(sname, {})
            cls_skill_hashes = classified_live_skills.get(sname, {})
            for raw_srel, data in sorted(raw_file_map.items()):
                srel = srel_case_map.get(_fs_key(raw_srel), raw_srel)
                _validate_rel_key(srel, f"proposed.skills.{sname}")
                dst = C.safe_resolve_within(project_root, dest_skill / srel, allow_missing=True, refuse_hardlink=True)
                pre_hash = cls_skill_hashes.get(srel)
                cur_disk = C.sha256_file(dst) if dst.is_file() else None
                if cur_disk != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected on skill file during planning: {sname}/{srel}")
                st = fstatuses.get(srel, "USER_MODIFIED_PRESERVE" if skill_deleted_by_user else "SAFE_TO_UPDATE")
                if skill_deleted_by_user and st == "SAFE_TO_UPDATE":
                    st = "USER_MODIFIED_PRESERVE"
                target_label = f".agents/skills/{sname}/{srel}"
                actions.append({"target": target_label, "classification": st})
                if st == "USER_MODIFIED_PRESERVE":
                    preserved.append(target_label)
                elif st == "CONFLICT_USER_AND_SOURCE":
                    conflicts.append(target_label)
                    planned_skill_conflicts.append((sname, srel, data))
                else:
                    updated.append(target_label)
                    planned_skill_writes.append((sname, srel, data, pre_hash))

        # Three-way preservation on canonicalized & protected KB files (R2-04, R3-10, R1-26, R2-12, R2-13).
        for raw_krel, data in sorted(prop_kb_bytes.items()):
            krel = kb_case_map.get(_fs_key(raw_krel), raw_krel)
            if _is_protected_kb_rel(krel):
                continue
            _validate_rel_key(krel, "proposed.kb")
            dst = C.safe_resolve_within(project_root, kb_dir / krel, allow_missing=True, refuse_hardlink=True)
            pre_hash = classified_live_kb.get(krel)
            cur_disk = C.sha256_file(dst) if dst.is_file() else None
            if cur_disk != pre_hash:
                raise RuntimeError(f"CONCURRENT_MODIFICATION detected on KB file during planning: {krel}")
            st = diff["kb_files"].get(krel, "SAFE_TO_UPDATE")
            target_label = f"{C.normalize_rel_posix(kb_dir, project_root)}/{krel}"
            actions.append({"target": target_label, "classification": st})
            if st == "USER_MODIFIED_PRESERVE":
                preserved.append(target_label)
            elif st == "CONFLICT_USER_AND_SOURCE":
                conflicts.append(target_label)
                planned_kb_conflicts.append((krel, data))
            else:
                updated.append(target_label)
                planned_kb_writes.append((krel, data, pre_hash))

        return {
            "diff": diff,
            "actions": actions,
            "updated": updated,
            "preserved": preserved,
            "conflicts": conflicts,
            "created_skills": sorted(created_skills),
            "skill_writes": planned_skill_writes,
            "skill_conflicts": planned_skill_conflicts,
            "kb_writes": planned_kb_writes,
            "kb_conflicts": planned_kb_conflicts,
        }

    if dry_run:
        state = _load_state(kb_dir, project_root)
        managed = C.read_installed_skills_ledger(project_root)
        plan = _plan(state, managed)
        return {
            "status": "DRY_RUN",
            "updated": plan["updated"],
            "preserved": plan["preserved"],
            "conflicts": plan["conflicts"],
            "actions": plan["actions"],
        }

    with _tx_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _assert_no_pending_tx(kb_dir, project_root=project_root)
        state = _load_state(kb_dir, project_root)
        managed = C.read_installed_skills_ledger(project_root)
        plan = _plan(state, managed)

        bk = _create_backup_unlocked(kb_dir, project_root, state, managed, for_tx=True)
        tx_id = bk["tx_id"]
        bk_root = C.resolve_kb_dir(project_root, f"{kb_rel_norm}/backups/{tx_id}", allow_missing=False)
        journal_path = bk_root / "journal.json"
        journal = json.loads(journal_path.read_text(encoding="utf-8"))
        managed_low = {n.lower() for n in managed}
        central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}

        try:
            # Recheck live hashes BEFORE flipping phase to 'swapping' (R2-05: 0 writes on concurrent edit!).
            for krel, _data, pre_hash in plan["kb_writes"]:
                dst = _resolve_kb_rel_strict(project_root, kb_dir, krel, "plan.kb_writes")
                cur = C.sha256_file(dst) if dst.is_file() else None
                if cur != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected on KB file: {krel}")
            for sname, srel, _data, pre_hash in plan["skill_writes"]:
                dst = C.safe_resolve_within(project_root, C.resolve_builder_skill_dir(project_root, sname, allow_missing=True) / srel, allow_missing=True, refuse_hardlink=True)
                cur = C.sha256_file(dst) if dst.is_file() else None
                if cur != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected on skill file: {sname}/{srel}")

            journal["phase"] = "swapping"
            C.atomic_write_json(journal_path, journal, project_root=project_root)

            new_gen_id = _new_tx_id()
            conflict_dir = C.resolve_kb_dir(project_root, f"{kb_rel_norm}/conflicts", allow_missing=True)

            # Write-ahead journaled KB writes & conflicts (re-verify pre_hash before AND after journal write, R1-27, R2-13)
            kb_written_byte_hashes: dict[str, str] = {}
            for krel, data, pre_hash in plan["kb_writes"]:
                dst = _resolve_kb_rel_strict(project_root, kb_dir, krel, "apply.kb_writes")
                cur = C.sha256_file(dst) if dst.is_file() else None
                if cur != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected on KB file: {krel}")
                data_hash = C.sha256_bytes(data)
                if krel not in journal["kb_touched_files"]:
                    journal["kb_touched_files"].append(krel)
                if pre_hash is None and krel not in journal["kb_created_files"]:
                    journal["kb_created_files"].append(krel)
                journal["kb_written_hashes"][krel] = data_hash
                C.atomic_write_json(journal_path, journal, project_root=project_root)
                cur_post_j = C.sha256_file(dst) if dst.is_file() else None
                if cur_post_j != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected after journal on KB file: {krel}")
                C.atomic_write_bytes(dst, data, project_root=project_root)
                kb_written_byte_hashes[krel] = data_hash
            for krel, data in plan["kb_conflicts"]:
                dst = _resolve_kb_rel_strict(project_root, kb_dir, krel, "apply.kb_conflicts")
                live_txt = dst.read_text(encoding="utf-8", errors="replace") if dst.is_file() else ""
                prop_txt = data.decode("utf-8", errors="replace")
                diff_p = conflict_dir / _conflict_diff_name("kb", krel, tx_id)
                _write_conflict_diff(diff_p, live_txt, prop_txt, f"kb/{krel}", project_root)

            # Write-ahead journaled skill writes & conflicts (re-verify pre_hash before AND after journal write, R1-27, R2-13)
            touched_skills = sorted(
                {s for s, _, _, _ in plan["skill_writes"]} | {s for s, _, _ in plan["skill_conflicts"]}
            )
            written_skill_hashes: dict[str, dict[str, str]] = {}
            for sname, srel, data, pre_hash in plan["skill_writes"]:
                if sname.lower() in managed_low or sname.lower() in central_low:
                    raise ValueError(f"UNMANAGED_REFUSED: cannot write central/managed skill '{sname}'")
                sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
                sd.mkdir(parents=True, exist_ok=True)
                dst = C.safe_resolve_within(project_root, sd / srel, allow_missing=True, refuse_hardlink=True)
                cur = C.sha256_file(dst) if dst.is_file() else None
                if cur != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected on skill file: {sname}/{srel}")
                data_hash = C.sha256_bytes(data)
                srec_j = journal["touched_skills"].setdefault(
                    sname,
                    {"created": sname in plan["created_skills"], "created_files": [], "written_files": {}, "meta_written": False, "meta_hash": None},
                )
                if sname in plan["created_skills"] and sname not in journal["created_skills"]:
                    journal["created_skills"].append(sname)
                if pre_hash is None and srel not in srec_j.setdefault("created_files", []):
                    srec_j["created_files"].append(srel)
                srec_j["written_files"][srel] = data_hash
                C.atomic_write_json(journal_path, journal, project_root=project_root)
                cur_post_j = C.sha256_file(dst) if dst.is_file() else None
                if cur_post_j != pre_hash:
                    raise RuntimeError(f"CONCURRENT_MODIFICATION detected after journal on skill file: {sname}/{srel}")
                C.atomic_write_bytes(dst, data, project_root=project_root)
                written_skill_hashes.setdefault(sname, {})[srel] = data_hash
            for sname, srel, data in plan["skill_conflicts"]:
                sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
                dst = sd / srel
                live_txt = dst.read_text(encoding="utf-8", errors="replace") if dst.is_file() else ""
                prop_txt = data.decode("utf-8", errors="replace")
                diff_p = conflict_dir / _conflict_diff_name(sname, srel, tx_id)
                _write_conflict_diff(diff_p, live_txt, prop_txt, f"{sname}/{srel}", project_root)

            # Never touch metadata of skills that moved into managed/central ownership (R2-03).
            for sname in sorted(set(state["generated_skills"]) | set(touched_skills)):
                if sname.lower() in managed_low or sname.lower() in central_low:
                    continue
                sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
                if not sd.is_dir():
                    continue
                srec_j = journal["touched_skills"].setdefault(
                    sname,
                    {"created": sname in plan["created_skills"], "written_files": {}, "meta_written": False, "meta_hash": None},
                )
                meta = {
                    "generator": C.GENERATOR_ID,
                    "generator_version": C.GENERATOR_VERSION,
                    "skill_name": sname,
                    "kb_dir": C.normalize_rel_posix(kb_dir, project_root),
                    "generation_id": new_gen_id,
                    "updated_utc": C.utc_now_iso(),
                }
                meta_bytes = (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
                srec_j["meta_written"] = True
                srec_j["meta_hash"] = C.sha256_bytes(meta_bytes)
                C.atomic_write_json(journal_path, journal, project_root=project_root)
                meta_p = sd / C.BUILDER_META_FILENAME
                C.atomic_write_bytes(meta_p, meta_bytes, project_root=project_root)

            # Update baselines from staged payload hashes (R2-04, R1-27):
            new_kb_baseline = dict(state["kb_files"])
            for krel, bhash in kb_written_byte_hashes.items():
                new_kb_baseline[krel] = bhash

            new_gen_state: dict[str, Any] = {}
            after_skills_meta: dict[str, dict[str, Any]] = {}
            for sname in sorted(set(state["generated_skills"]) | set(touched_skills)):
                if sname.lower() in managed_low or sname.lower() in central_low:
                    continue
                sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
                if not sd.is_dir():
                    if sname in state["generated_skills"]:
                        new_gen_state[sname] = state["generated_skills"][sname]
                    continue
                prev_files = dict(state["generated_skills"].get(sname, {}).get("files", {}))
                for srel, shash in written_skill_hashes.get(sname, {}).items():
                    prev_files[srel] = shash
                new_gen_state[sname] = {
                    "files": prev_files,
                    "tree_sha256": C.tree_sha256(sd, exclude_names=frozenset({C.BUILDER_META_FILENAME})),
                    "generation_id": new_gen_id,
                }
                after_skills_meta[sname] = {
                    "tree_sha256": C.tree_sha256(sd),
                    "files": _scan_skill_files(sd),
                }

            if "state.json" not in journal["kb_touched_files"]:
                journal["kb_touched_files"].append("state.json")
            C.atomic_write_json(journal_path, journal, project_root=project_root)

            new_state = {
                "schema_version": C.STATE_SCHEMA_VERSION,
                "project_root_tag": project_root.name,
                "generator": C.GENERATOR_ID,
                "generator_version": C.GENERATOR_VERSION,
                "generation_id": new_gen_id,
                "updated_utc": C.utc_now_iso(),
                "sources": _scan_sources(project_root),
                "kb_files": new_kb_baseline,
                "generated_skills": new_gen_state,
            }
            state_bytes = (json.dumps(new_state, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            journal["kb_written_hashes"]["state.json"] = C.sha256_bytes(state_bytes)
            C.atomic_write_json(journal_path, journal, project_root=project_root)
            C.atomic_write_bytes(kb_dir / "state.json", state_bytes, project_root=project_root)

            kb_after_files = _scan_kb_files(kb_dir)
            kb_after_files["state.json"] = C.sha256_file(kb_dir / "state.json")
            journal["phase"] = "committed"
            journal["new_generation_id"] = new_gen_id
            journal["kb_after_files"] = kb_after_files
            journal["after_skills"] = after_skills_meta
            journal["index_md_user_blocks_sha256"] = _index_md_user_blocks_digest(kb_dir)
            C.atomic_write_json(journal_path, journal, project_root=project_root)
        except Exception:
            _rollback_tx_unlocked(project_root, kb_dir, tx_id, allow_swapping=True)
            raise

    return {"status": "COMMITTED", "tx_id": tx_id, "updated": plan["updated"], "preserved": plan["preserved"], "conflicts": plan["conflicts"]}


def _validate_journal(journal: Any, tx_id: str, project_root: Path, managed: set[str]) -> None:
    if not isinstance(journal, dict):
        raise ValueError("Corrupted backup journal")
    if journal.get("tx_id") != tx_id or journal.get("project_root_tag") != project_root.name:
        raise ValueError("Foreign or mismatched backup journal refused")
    if journal.get("phase") not in _JOURNAL_PHASES:
        raise ValueError(f"Invalid journal phase: {journal.get('phase')!r}")
    if journal.get("phase") == "rolled_back":
        raise ValueError(f"Transaction already rolled back: {tx_id}")
    central_low = {n.lower() for n in C.CENTRAL_V5_SKILL_NAMES}
    managed_low = {n.lower() for n in managed}
    all_skill_names = (
        list(journal.get("backed_skills", {}).keys())
        + list(journal.get("after_skills", {}).keys())
        + list(journal.get("created_skills", []))
        + list(journal.get("touched_skills", {}).keys())
    )
    for sname in all_skill_names:
        if not C.validate_skill_slug(sname) or sname.lower() in central_low or sname.lower() in managed_low:
            raise ValueError(f"Unsafe or central/managed skill entry in journal: '{sname}'")
    for label in ("kb_before_files", "kb_after_files", "kb_written_hashes"):
        mapping = journal.get(label, {})
        if not isinstance(mapping, dict):
            raise ValueError(f"Corrupted journal field '{label}'")
        for rel in mapping:
            _validate_rel_key(rel, f"journal.{label}")
    for label in ("kb_created_files", "kb_touched_files"):
        lst = journal.get(label, [])
        if not isinstance(lst, list):
            raise ValueError(f"Corrupted journal field '{label}'")
        for rel in lst:
            _validate_rel_key(rel, f"journal.{label}")
    for sk_label in ("backed_skills", "after_skills"):
        sk_map = journal.get(sk_label, {})
        if not isinstance(sk_map, dict):
            raise ValueError(f"Corrupted journal field '{sk_label}'")
        for sname, sinfo in sk_map.items():
            if isinstance(sinfo, dict):
                for rel in sinfo.get("files", {}):
                    _validate_rel_key(rel, f"journal.{sk_label}.{sname}.files")
    for sname, tinfo in journal.get("touched_skills", {}).items():
        if not isinstance(tinfo, dict):
            raise ValueError(f"Corrupted journal touched_skills['{sname}']")
        for rel in tinfo.get("written_files", {}):
            _validate_rel_key(rel, f"journal.touched_skills.{sname}.written_files")


def _rollback_tx_unlocked(
    project_root: Path,
    kb_dir: Path,
    tx_id: str,
    *,
    allow_swapping: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Preflight ALL backup/live hashes before mutating anything; swapping rollback is strictly journal-scoped (R2-01, R2-02, R2-05)."""
    if not _TX_ID_RE.match(tx_id):
        raise ValueError(f"Invalid tx_id: {tx_id}")
    kb_rel_norm = C.normalize_rel_posix(kb_dir, project_root)
    bk_root = C.resolve_kb_dir(project_root, f"{kb_rel_norm}/backups/{tx_id}", allow_missing=False)
    journal_path = bk_root / "journal.json"
    if not journal_path.is_file() or C.is_reparse_point(journal_path):
        raise ValueError("Missing or unsafe backup journal.json")
    journal = json.loads(journal_path.read_text(encoding="utf-8"))
    managed = C.read_installed_skills_ledger(project_root)
    _validate_journal(journal, tx_id, project_root, managed)
    phase = journal["phase"]
    if phase in ("swapping", "staging", "recovery_incomplete") and not allow_swapping:
        raise ValueError(f"Transaction '{tx_id}' is in phase '{phase}'; use recover command")

    # Staging phase performed ZERO live writes — mark rolled_back without touching any live file!
    if phase == "staging":
        journal["phase"] = "rolled_back"
        C.atomic_write_json(journal_path, journal, project_root=project_root)
        return {"status": "ROLLED_BACK", "tx_id": tx_id, "recovery_incomplete": False, "restored_skills": [], "removed_created_skills": [], "skipped_concurrent_edits": []}

    # 1. PREFLIGHT backup integrity (ZERO mutations yet!).
    bk_kb = bk_root / "kb"
    if not bk_kb.is_dir() or C.is_reparse_point(bk_kb):
        raise ValueError("Backup missing kb/ directory")
    if C.tree_sha256(bk_kb) != journal.get("kb_tree_sha256"):
        raise ValueError("Backup kb/ SHA-256 verification failed")

    backed_skills = journal.get("backed_skills", {})
    for sname, sinfo in sorted(backed_skills.items()):
        bk_s = bk_root / "skills" / sname
        expected_hash = sinfo["tree_sha256"] if isinstance(sinfo, dict) else sinfo
        if not bk_s.is_dir() or C.is_reparse_point(bk_s) or C.tree_sha256(bk_s) != expected_hash:
            raise ValueError(f"Backup skill '{sname}' SHA-256 mismatch")

    skipped_concurrent: list[str] = []
    removed_created: list[str] = []
    restored_skills: list[str] = []

    if phase in ("swapping", "recovery_incomplete"):
        # Strictly revert ONLY mutations recorded in write-ahead journal without overwriting concurrent user edits!
        kb_before = journal.get("kb_before_files", {})
        kb_written = journal.get("kb_written_hashes", {})
        kb_created_set = set(journal.get("kb_created_files", []))
        for rel in sorted(set(journal.get("kb_touched_files", [])) | kb_created_set):
            dst = _resolve_kb_rel_strict(project_root, kb_dir, rel, "rollback.swapping.kb")
            if rel in kb_created_set:
                if not dst.exists():
                    continue
                cur_h = C.sha256_file(dst) if dst.is_file() else None
                if cur_h is not None and kb_written.get(rel) == cur_h:
                    dst.unlink()
                else:
                    skipped_concurrent.append(f"{kb_rel_norm}/{rel}")
            else:
                bk_f = _resolve_kb_rel_strict(project_root, bk_kb, rel, "rollback.swapping.bk")
                before_h = kb_before.get(rel)
                cur_h = C.sha256_file(dst) if dst.is_file() else None
                if cur_h == before_h:
                    continue
                if cur_h is not None and kb_written.get(rel) == cur_h and bk_f.is_file():
                    if rel == "kb.sqlite":
                        BKI.backup_sqlite_safe(bk_f, dst, project_root)
                    else:
                        C.atomic_write_bytes(dst, bk_f.read_bytes(), project_root=project_root)
                else:
                    skipped_concurrent.append(f"{kb_rel_norm}/{rel}")

        for sname, tinfo in sorted(journal.get("touched_skills", {}).items()):
            sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
            if not sd.exists():
                continue
            if tinfo.get("created"):
                # Only remove created skill dir if every present file matches what this tx wrote.
                all_ours = True
                expected_map = dict(tinfo.get("written_files", {}))
                if tinfo.get("meta_written") and tinfo.get("meta_hash"):
                    expected_map[C.BUILDER_META_FILENAME] = tinfo["meta_hash"]
                for cur_root, dirnames, filenames in os.walk(sd, topdown=True, followlinks=False):
                    for fn in filenames:
                        fp = Path(cur_root) / fn
                        srel = fp.relative_to(sd).as_posix()
                        if expected_map.get(srel) != C.sha256_file(fp):
                            all_ours = False
                            break
                    if not all_ours:
                        break
                if all_ours:
                    shutil.rmtree(sd)
                    removed_created.append(sname)
                else:
                    skipped_concurrent.append(f".agents/skills/{sname}")
            else:
                bk_s = bk_root / "skills" / sname
                created_skill_files = set(tinfo.get("created_files", []))
                changed_any = False
                for srel, wh in sorted(tinfo.get("written_files", {}).items()):
                    dst_f = C.safe_resolve_within(project_root, sd / srel, allow_missing=True, refuse_hardlink=True)
                    if not dst_f.is_file():
                        continue
                    cur_h = C.sha256_file(dst_f)
                    bk_f = bk_s / srel
                    if srel in created_skill_files and not bk_f.is_file():
                        if cur_h == wh:
                            dst_f.unlink()
                            changed_any = True
                        else:
                            skipped_concurrent.append(f".agents/skills/{sname}/{srel}")
                    elif cur_h == wh and bk_f.is_file():
                        C.atomic_write_bytes(dst_f, bk_f.read_bytes(), project_root=project_root)
                        changed_any = True
                    elif cur_h != (C.sha256_file(bk_f) if bk_f.is_file() else None):
                        skipped_concurrent.append(f".agents/skills/{sname}/{srel}")
                if tinfo.get("meta_written"):
                    meta_p = sd / C.BUILDER_META_FILENAME
                    bk_meta = bk_s / C.BUILDER_META_FILENAME
                    if meta_p.is_file() and tinfo.get("meta_hash") == C.sha256_file(meta_p) and bk_meta.is_file():
                        C.atomic_write_bytes(meta_p, bk_meta.read_bytes(), project_root=project_root)
                        changed_any = True
                if changed_any:
                    restored_skills.append(sname)
    else:
        # 2. PREFLIGHT post-commit live modifications when committed unless explicit --force (R2-02, R1-28).
        if not force:
            for rel, after_h in journal.get("kb_after_files", {}).items():
                live_f = _resolve_kb_rel_strict(project_root, kb_dir, rel, "rollback.kb_after_files")
                cur_h = C.sha256_file(live_f) if live_f.is_file() else None
                if cur_h != after_h:
                    raise ValueError(f"POST_COMMIT_MODIFIED: KB file '{rel}' changed after tx {tx_id}; refusing destructive rollback")
            if "index_md_user_blocks_sha256" in journal:
                cur_idx_blocks = _index_md_user_blocks_digest(kb_dir)
                if cur_idx_blocks != journal["index_md_user_blocks_sha256"]:
                    raise ValueError(
                        f"POST_COMMIT_MODIFIED: KB index.md user blocks (USER-NOTES / DOMAIN-MAPS) changed after tx {tx_id}; refusing destructive rollback"
                    )
            for sname, ainfo in journal.get("after_skills", {}).items():
                sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
                if not sd.is_dir() or C.tree_sha256(sd) != ainfo["tree_sha256"]:
                    raise ValueError(f"POST_COMMIT_MODIFIED: skill '{sname}' changed after tx {tx_id}; refusing destructive rollback")

        # 3. Restore ONLY tracked KB files; unlink ONLY kb_created_files (never user-added files or _proposed/!).
        for rel in journal.get("kb_created_files", []):
            fp = _resolve_kb_rel_strict(project_root, kb_dir, rel, "rollback.kb_created_files")
            if fp.is_file() and not C.is_reparse_point(fp):
                fp.unlink()
        for pf in sorted(bk_kb.rglob("*")):
            if pf.is_file() and not C.is_reparse_point(pf):
                rel = pf.relative_to(bk_kb).as_posix()
                if Path(rel).name in _LOCK_FILENAMES:
                    continue
                dst = _resolve_kb_rel_strict(project_root, kb_dir, rel, "rollback.bk_kb")
                if rel == "kb.sqlite":
                    BKI.backup_sqlite_safe(pf, dst, project_root)
                else:
                    C.atomic_write_bytes(dst, pf.read_bytes(), project_root=project_root)

        # 4. Remove newly created skills ONLY if ownership metadata matches & preflight passed.
        for sname in sorted(journal.get("created_skills", [])):
            sd = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
            if not sd.exists():
                continue
            meta_p = sd / C.BUILDER_META_FILENAME
            if not meta_p.is_file() or C.is_reparse_point(meta_p):
                raise ValueError(f"Refusing to remove created skill '{sname}' without builder metadata")
            m = json.loads(meta_p.read_text(encoding="utf-8"))
            if m.get("generator") != C.GENERATOR_ID or m.get("skill_name") != sname:
                raise ValueError(f"Refusing to remove foreign skill '{sname}'")
            shutil.rmtree(sd)
            removed_created.append(sname)

        # 5. Restore backed-up builder-owned skills cleanly.
        for sname in sorted(backed_skills):
            bk_s = bk_root / "skills" / sname
            dst_s = C.resolve_builder_skill_dir(project_root, sname, allow_missing=True)
            if dst_s.exists():
                shutil.rmtree(dst_s)
            _copy_dir_validated(bk_s, dst_s, project_root)
            restored_skills.append(sname)

    incomplete = bool(skipped_concurrent)
    journal["phase"] = "recovery_incomplete" if incomplete else "rolled_back"
    C.atomic_write_json(journal_path, journal, project_root=project_root)
    return {
        "status": "RECOVERY_INCOMPLETE" if incomplete else "ROLLED_BACK",
        "tx_id": tx_id,
        "recovery_incomplete": incomplete,
        "restored_skills": restored_skills,
        "removed_created_skills": removed_created,
        "skipped_concurrent_edits": skipped_concurrent,
    }


def inspect_pending_tx(project_root: Path, kb_rel: str = ".domain-kb") -> dict[str, Any]:
    """Read-only inspection of pending or incomplete transactions without lock or privacy-bypass side effects."""
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=True)
    bk_parent = _safe_backups_dir(kb_dir, project_root=project_root)
    if not bk_parent.is_dir():
        return {"status": "NO_PENDING", "pending": []}
    pending: list[dict[str, str]] = []
    for child in sorted(bk_parent.iterdir()):
        if not child.is_dir() or C.is_reparse_point(child) or not _TX_ID_RE.match(child.name):
            continue
        jp = child / "journal.json"
        if C.has_reparse_ancestor(jp, stop_at=bk_parent) or not jp.is_file() or C.is_reparse_point(jp):
            continue
        j = json.loads(jp.read_text(encoding="utf-8"))
        ph = str(j.get("phase") or "")
        if ph in ("staging", "swapping", "recovery_incomplete"):
            pending.append({"tx_id": child.name, "phase": ph})
    return {"status": "PENDING" if pending else "NO_PENDING", "pending": pending}


def rollback_tx(
    project_root: Path,
    tx_id: str,
    kb_rel: str = ".domain-kb",
    *,
    force: bool = False,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=False)
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    with _tx_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        return _rollback_tx_unlocked(project_root, kb_dir, tx_id, allow_swapping=False, force=force)


def recover_interrupted(
    project_root: Path,
    kb_rel: str = ".domain-kb",
    *,
    break_stale_lock: bool = True,
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    kb_dir, _ = _norm_root_kb_dir(project_root, kb_rel, allow_missing=False)
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    with _tx_lock(kb_dir, project_root, allow_stale_reclaim=break_stale_lock):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        bk_parent = _safe_backups_dir(kb_dir, project_root=project_root)
        if not bk_parent.is_dir():
            return {"status": "NO_PENDING", "recovery_incomplete": False, "recovered": [], "incomplete": []}
        recovered: list[str] = []
        incomplete_txs: list[str] = []
        for child in sorted(bk_parent.iterdir()):
            if not child.is_dir() or C.is_reparse_point(child) or not _TX_ID_RE.match(child.name):
                continue
            jp = child / "journal.json"
            if C.has_reparse_ancestor(jp, stop_at=bk_parent) or not jp.is_file() or C.is_reparse_point(jp):
                continue
            j = json.loads(jp.read_text(encoding="utf-8"))
            if j.get("phase") in ("staging", "swapping", "recovery_incomplete"):
                rb = _rollback_tx_unlocked(project_root, kb_dir, child.name, allow_swapping=True)
                if rb.get("recovery_incomplete"):
                    incomplete_txs.append(child.name)
                else:
                    recovered.append(child.name)
        if incomplete_txs:
            status = "RECOVERY_INCOMPLETE"
        elif recovered:
            status = "RECOVERED"
        else:
            status = "NO_PENDING"
        return {"status": status, "recovery_incomplete": bool(incomplete_txs), "recovered": recovered, "incomplete": incomplete_txs}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Three-way incremental updater & backup manager for domain-skill-builder.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snapshot")
    p_snap.add_argument("--project-root", required=True)
    p_snap.add_argument("--kb-dir", default=".domain-kb")
    p_snap.add_argument("--skills", help="Comma-separated builder-owned skill names.")
    p_snap.add_argument("--adopt-new", action="store_true", help="Explicitly claim brand-new generated skill folders lacking metadata.")

    p_diff = sub.add_parser("diff")
    p_diff.add_argument("--project-root", required=True)
    p_diff.add_argument("--kb-dir", default=".domain-kb")
    p_diff.add_argument("--proposed-dir", help="Optional proposed update dir (containing skills/ and/or kb/).")
    p_diff.add_argument("--format", choices=("json", "compact"), default="json")

    p_bk = sub.add_parser("backup")
    p_bk.add_argument("--project-root", required=True)
    p_bk.add_argument("--kb-dir", default=".domain-kb")

    p_ap = sub.add_parser("apply-update")
    p_ap.add_argument("--project-root", required=True)
    p_ap.add_argument("--proposed-dir", required=True)
    p_ap.add_argument("--kb-dir", default=".domain-kb")
    p_ap.add_argument("--dry-run", action="store_true")

    p_rb = sub.add_parser("rollback")
    p_rb.add_argument("--project-root", required=True)
    p_rb.add_argument("--tx-id", required=True)
    p_rb.add_argument("--kb-dir", default=".domain-kb")
    p_rb.add_argument("--force", action="store_true", help="Explicitly overwrite post-commit changes when restoring a backup.")

    p_rec = sub.add_parser("recover")
    p_rec.add_argument("--project-root", required=True)
    p_rec.add_argument("--kb-dir", default=".domain-kb")
    p_rec.add_argument("--no-break-stale-lock", action="store_true", help="Do not reclaim a dead-PID .tx.lock file.")

    args = parser.parse_args(argv)
    try:
        root = C.resolve_project_root(args.project_root)
        if args.cmd == "snapshot":
            ex = args.skills.split(",") if args.skills else None
            res = take_snapshot(root, args.kb_dir, ex, adopt_new=args.adopt_new)
        elif args.cmd == "diff":
            prop = Path(os.path.abspath(args.proposed_dir)) if args.proposed_dir else None
            res = diff_changes(root, args.kb_dir, proposed_dir=prop)
            if args.format == "compact":
                lines = [
                    f"KB_DIFF gen={res['generation_id']} has_changes={res['has_changes']}",
                    f"SOURCES added={len(res['sources']['added'])} modified={len(res['sources']['modified'])} stale={len(res['sources']['deleted_stale'])}",
                    f"LOCAL_FIRST_DIFF primary_changed={len(res.get('primary_sources_changed', []))} stale_supp={len(res.get('stale_supplementary_mappings', []))} reassess_supp={len(res.get('reassess_supplementary_sources', []))}",
                    f"TOPICS_IMPACTED={','.join(res['impacted_topics']) or 'none'} DRIFTS={','.join(res['generation_drifts']) or 'none'}",
                ]
                for sn, fmap in res["skill_files"].items():
                    non_safe = [f"{k}={v}" for k, v in fmap.items() if v != "SAFE_TO_UPDATE"]
                    if non_safe:
                        lines.append(f"SKILL {sn}: {', '.join(non_safe)}")
                kb_non_safe = [f"{k}={v}" for k, v in res["kb_files"].items() if v != "SAFE_TO_UPDATE"]
                if kb_non_safe:
                    lines.append(f"KB: {', '.join(kb_non_safe[:15])}")
                print("\n".join(lines))
                return 0
        elif args.cmd == "backup":
            res = create_backup(root, args.kb_dir)
        elif args.cmd == "apply-update":
            prop = Path(os.path.abspath(args.proposed_dir))
            if C.is_reparse_point(prop):
                raise ValueError("ReparsePoint proposed-dir refused")
            res = apply_update(root, prop, args.kb_dir, dry_run=args.dry_run)
        elif args.cmd == "rollback":
            res = rollback_tx(root, args.tx_id, args.kb_dir, force=args.force)
        else:
            res = recover_interrupted(root, args.kb_dir, break_stale_lock=not args.no_break_stale_lock)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 1 if res.get("recovery_incomplete") else 0
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
