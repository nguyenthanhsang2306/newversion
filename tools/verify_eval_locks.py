"""Independent eval lock and schema integrity verifier for Personal AI Skills Library."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from sync_office_common import _assert_no_reparse_ancestors, _is_reparse_point, _lexical_abs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Immutable historical baseline SHA-256 locks (never auto-updated by update_release_metadata.py).
HISTORICAL_EVAL_BASELINE_SHA256: dict[str, str] = {
    "eval_91_prompts_unified.json": "06de48690220932c284f397ec0884d91ad6ee9da97ee89ac32f6a4c54f9c8ccb",
    "rc3_holdout_prompts.json": "6d6a01f89756cd1fbab6093304ed93e6b2b27397b1a5eec4c695dee493d7bedc",
    "V5_48_prompts.jsonl": "0767f5f08b8f2172d6a2f3fc7de022781c531e9b6bacd9606cffc6cff98d9c6a",
    "RC3_SUPPLEMENTARY_EVALS.json": "337d40b0c739a72ed46f1c934921b6f4a1133530bede1f53783d19fa4b591dbc",
    "RC3_LANGUAGE_POLICY_EVALS.json": "1c93a8eb9a965cef9197755b2d486ef5bd479f2baeda2397c4477205aead03fa",
    "DOMAIN_BUILDER_DISCOVERY_EVALS.json": "b1409a1af0c6afa6721657ff2222b9cbc00ba0e84174b02023cee82da0dc7d98",
    "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json": "44fb47ba1886aa544cc1079816b87c868b4d9f04850edd9274dc9464eea88b69",
    "V5_ROUTING_AND_ANDROID_EVALS.json": "f591d3b7f4242c03470843017cefd1cc7425c5d8bc92a88fd825a76ecb5a3444",
}

# Frozen holdout baseline SHA-256 lock (independent from aggregate CHECKSUMS.sha256).
REQUIRED_HOLDOUT_EVAL_SHA256: dict[str, str] = {
    "V51_ROUTING_HOLDOUT_EVALS.json": "eea872f8ac57fa7af26cf0218e28bf6fca28365097cc8406caae55cbffa87611",
}

# Frozen V5.2 effectiveness dev/holdout/rubric SHA-256 locks (stored under evals/v52/).
REQUIRED_V52_EVAL_SHA256: dict[str, str] = {
    "V52_EFFECTIVENESS_DEV_EVALS.json": "9ec65888e80b3b2843ce539a819df46225e426fb1349b15a2a98094d166e4c98",
    "V52_EFFECTIVENESS_HOLDOUT_EVALS.json": "a7fb7a708426e2a1c0f791b7135466b3d10514499ee9b6f330104602aac9cb81",
    "V52_SCORING_RUBRIC.json": "32a394f483bbf62b65e0f79dc6a52dd9f2647a9271381053fb92c43265f77858",
}

LEGACY_NO_SIDECAR_EVALS: frozenset[str] = frozenset(
    {
        "eval_91_prompts_unified.json",
        "rc3_holdout_prompts.json",
        "V5_48_prompts.jsonl",
    }
)

# Narrowly scoped retired-skill exemptions for immutable historical datasets only.
RETIRED_SKILLS: frozenset[str] = frozenset({"android-adb-device-ops"})
RETIRED_EVAL_PRIMARY_CASE_IDS: dict[str, frozenset[str]] = {
    "V5_ROUTING_AND_ANDROID_EVALS.json": frozenset({"RND-19", "RND-20", "RND-21", "RND-22", "RND-25"}),
    "V51_ROUTING_HOLDOUT_EVALS.json": frozenset(
        {"HLD-08", "HLD-18", "HLD-19", "HLD-20", "HLD-21", "HLD-22", "HLD-23", "HLD-24", "HLD-25"}
    ),
}
RETIRED_EVAL_NEGATIVE_CASE_IDS: dict[str, frozenset[str]] = {
    "V5_ROUTING_AND_ANDROID_EVALS.json": frozenset({"RND-23", "RND-24", "RND-28"}),
    "V51_ROUTING_HOLDOUT_EVALS.json": frozenset({"HLD-04", "HLD-26", "HLD-27", "HLD-28"}),
}
EXPECTED_EVAL_DATASET_INVENTORY: dict[str, dict[str, Any]] = {
    "DOMAIN_BUILDER_DISCOVERY_EVALS.json": {
        "count": 64,
        "id_set": frozenset(f"DB-{i:02d}" for i in range(1, 65)),
        "skill_fields": ("expected_primary", "expected_supporting"),
    },
    "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json": {
        "count": 40,
        "id_set": frozenset(f"RM-{i:02d}" for i in range(1, 41)),
        "skill_fields": (),
    },
    "eval_91_prompts_unified.json": {
        "count": 92,
        "id_set": frozenset(
            [f"H{i:02d}" for i in range(1, 7)]
            + [f"N{i:02d}" for i in range(1, 6)]
            + [f"R{i:02d}" for i in range(1, 5)]
            + [f"E{i:02d}" for i in range(1, 5)]
            + [f"A{i:02d}" for i in range(1, 4)]
            + [f"D{i:02d}" for i in range(1, 3)]
            + [f"G{i:02d}" for i in range(1, 4)]
            + [f"C{i:02d}" for i in range(1, 13)]
            + [f"V5-{i:02d}" for i in range(1, 54)]
        ),
        "skill_fields": (
            "expected_primary_v4_1",
            "expected_primary_v5_0",
            "expected_supporting_v5_0",
            "allowed_supporting_when_primary_null",
        ),
    },
    "rc3_holdout_prompts.json": {
        "count": 30,
        "id_set": frozenset(
            [f"VH-{i:02d}" for i in range(1, 9)]
            + [f"EN-{i:02d}" for i in range(1, 9)]
            + [f"MD-{i:02d}" for i in range(1, 9)]
            + [f"NG-{i:02d}" for i in range(1, 7)]
        ),
        "skill_fields": ("expected_primary", "expected_supporting"),
    },
    "RC3_LANGUAGE_POLICY_EVALS.json": {
        "count": 36,
        "id_set": frozenset(f"LANG-{i:02d}" for i in range(1, 37)),
        "skill_fields": ("expected_primary",),
    },
    "RC3_SUPPLEMENTARY_EVALS.json": {
        "count": 24,
        "id_set": frozenset(f"SUP-{i:02d}" for i in range(1, 25)),
        "skill_fields": ("expected_primary", "expected_supporting"),
    },
    "V5_48_prompts.jsonl": {
        "count": 53,
        "id_set": frozenset(f"V5-{i:02d}" for i in range(1, 54)),
        "skill_fields": ("expected_primary_skill", "expected_supporting_skills"),
    },
    "V5_ROUTING_AND_ANDROID_EVALS.json": {
        "count": 28,
        "id_set": frozenset(f"RND-{i:02d}" for i in range(1, 29)),
        "skill_fields": ("expected_primary", "negative_skills"),
    },
    "V51_ROUTING_HOLDOUT_EVALS.json": {
        "count": 28,
        "id_set": frozenset(f"HLD-{i:02d}" for i in range(1, 29)),
        "skill_fields": ("expected_primary", "negative_skills"),
    },
}

_LOCK_LINE_RE = re.compile(r"^([a-fA-F0-9]{64})  ([^\s/\\]+)$")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _norm_prompt(text: str) -> str:
    return " ".join(text.casefold().split())


def _load_eval_rows(fp: Path) -> list[dict[str, Any]]:
    if fp.suffix == ".jsonl":
        rows: list[dict[str, Any]] = []
        for idx, raw in enumerate(fp.read_text(encoding="utf-8").splitlines(), 1):
            if not raw.strip():
                continue
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ValueError(f"{fp.name}:L{idx} must be JSON object")
            rows.append(obj)
        if not rows:
            raise ValueError(f"{fp.name}: empty JSONL dataset")
        return rows
    data = json.loads(fp.read_text(encoding="utf-8"))
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = next(
            (data[k] for k in ("cases", "items", "prompts", "evals") if isinstance(data.get(k), list)),
            [],
        )
    else:
        raise ValueError(f"{fp.name}: unsupported JSON root type")
    if not rows:
        raise ValueError(f"{fp.name}: empty or missing eval rows list")
    return rows


def check_eval_locks(root: Path) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    _assert_no_reparse_ancestors(None, root_abs)
    evals_dir = root_abs / "evals"
    errors: list[str] = []
    if not os.path.lexists(evals_dir) or not evals_dir.is_dir():
        return {"passed": False, "status": "FAIL", "checked_datasets": 0, "checked_locks": 0, "historical_verified": 0, "errors": [f"Missing evals directory: {evals_dir}"]}
    _assert_no_reparse_ancestors(root_abs, evals_dir)

    datasets: dict[str, Path] = {}
    seen_stems: dict[str, str] = {}
    lock_files: dict[str, Path] = {}
    for entry in sorted(evals_dir.iterdir()):
        if _is_reparse_point(entry):
            errors.append(f"Reparse point refused in evals/: {entry.name}")
            continue
        if not entry.is_file():
            continue
        name = entry.name
        if name.endswith((".json.sha256", ".jsonl.sha256")):
            errors.append(f"Non-standard double-extension eval lock rejected: {name}")
            continue
        if name.endswith(".sha256"):
            lock_files[name] = entry
        elif name.endswith((".json", ".jsonl")):
            if entry.stem in seen_stems:
                errors.append(f"Duplicate eval dataset stem {entry.stem!r}: {seen_stems[entry.stem]} and {name}")
            seen_stems[entry.stem] = name
            datasets[name] = entry

    historical_verified = 0
    for hist_name, baseline_digest in sorted(HISTORICAL_EVAL_BASELINE_SHA256.items()):
        ds_path = datasets.get(hist_name)
        if ds_path is None:
            errors.append(f"Missing historical eval dataset: {hist_name}")
            continue
        actual_digest = _sha256_file(ds_path)
        if actual_digest != baseline_digest:
            errors.append(
                f"Historical eval baseline mismatch for {hist_name}: actual={actual_digest} != baseline={baseline_digest}"
            )
        else:
            historical_verified += 1

    holdout_verified = 0
    for hold_name, baseline_digest in sorted(REQUIRED_HOLDOUT_EVAL_SHA256.items()):
        ds_path = datasets.get(hold_name)
        if ds_path is None:
            errors.append(f"Missing holdout eval dataset: {hold_name}")
            continue
        actual_digest = _sha256_file(ds_path)
        if actual_digest != baseline_digest:
            errors.append(
                f"Holdout eval baseline mismatch for {hold_name}: actual={actual_digest} != baseline={baseline_digest}"
            )
        else:
            holdout_verified += 1

    claimed_datasets: dict[str, str] = {}
    for lock_name, lock_path in sorted(lock_files.items()):
        raw_lines = [ln for ln in lock_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(raw_lines) != 1:
            errors.append(f"Invalid lock format (expected 1 non-empty line): {lock_name}")
            continue
        m = _LOCK_LINE_RE.match(raw_lines[0])
        if not m:
            errors.append(f"Malformed SHA-256 lock line in {lock_name}: {raw_lines[0]!r}")
            continue
        lock_digest = m.group(1).lower()
        target_name = m.group(2)
        expected_lock_name = f"{Path(target_name).stem}.sha256"
        if lock_name != expected_lock_name:
            errors.append(f"Lock filename mismatch: {lock_name} points to {target_name} (expected {expected_lock_name})")
        if target_name in claimed_datasets:
            errors.append(f"Duplicate eval lock targeting {target_name}: {claimed_datasets[target_name]} and {lock_name}")
            continue
        claimed_datasets[target_name] = lock_name
        ds_path = datasets.get(target_name)
        if ds_path is None:
            errors.append(f"Orphaned eval lock {lock_name}: missing dataset {target_name}")
            continue
        actual_digest = _sha256_file(ds_path)
        if actual_digest != lock_digest:
            errors.append(f"Eval lock digest mismatch for {target_name} ({lock_name}): {actual_digest} != {lock_digest}")

    for ds_name in sorted(datasets):
        if ds_name in LEGACY_NO_SIDECAR_EVALS:
            continue
        expected_lock = f"{Path(ds_name).stem}.sha256"
        if expected_lock not in lock_files:
            errors.append(f"Missing eval lock sidecar {expected_lock} for {ds_name}")
        elif claimed_datasets.get(ds_name) != expected_lock:
            errors.append(f"Dataset {ds_name} not claimed by lock {expected_lock}")

    return {
        "passed": len(errors) == 0,
        "status": "PASS" if not errors else "FAIL",
        "checked_datasets": len(datasets),
        "checked_locks": len(lock_files),
        "historical_verified": historical_verified,
        "holdout_verified": holdout_verified,
        "errors": errors,
    }


def _check_skill_ref(
    val: Any,
    *,
    dataset_name: str,
    rid: str,
    field_name: str,
    skill_names: set[str] | None,
    allow_null: bool,
    allow_retired_ids: frozenset[str],
    errors: list[str],
    require_str_only: bool = False,
) -> set[str]:
    found: set[str] = set()
    if val is None:
        if not allow_null:
            errors.append(f"{dataset_name} ({rid}): null {field_name} on positive case")
        return found
    if isinstance(val, str):
        s = val.strip()
        if not s:
            if not allow_null:
                errors.append(f"{dataset_name} ({rid}): empty {field_name} string on positive case")
            return found
        if skill_names is not None and val not in skill_names:
            if not (val in RETIRED_SKILLS and rid in allow_retired_ids):
                errors.append(f"{dataset_name} ({rid}): unknown {field_name} {val!r}")
        found.add(val)
        return found
    if isinstance(val, list):
        if require_str_only:
            errors.append(f"{dataset_name} ({rid}): holdout {field_name} must be string or null")
            return found
        for item in val:
            if not isinstance(item, str) or not item.strip():
                errors.append(f"{dataset_name} ({rid}): {field_name} element must be non-empty str, got {item!r}")
                continue
            if skill_names is not None and item not in skill_names:
                if not (item in RETIRED_SKILLS and rid in allow_retired_ids):
                    errors.append(f"{dataset_name} ({rid}): unknown {field_name} {item!r}")
            found.add(item)
        return found
    errors.append(f"{dataset_name} ({rid}): {field_name} has invalid type {type(val).__name__}")
    return found


def _load_manifest_skill_names(root_abs: Path, errors: list[str]) -> set[str] | None:
    manifest_dir = root_abs / "manifests"
    manifest_p = manifest_dir / "skills-manifest.json"
    try:
        if os.path.lexists(manifest_dir):
            _assert_no_reparse_ancestors(root_abs, manifest_dir)
    except (OSError, RuntimeError, ValueError) as exc:
        errors.append(f"Unsafe manifests directory for eval schema check: {exc}")
        return None
    if not os.path.lexists(manifest_p):
        errors.append(f"Missing manifest for eval schema check: {manifest_p}")
        return None
    if _is_reparse_point(manifest_p) or not manifest_p.is_file():
        errors.append(f"Unsafe or non-file manifest for eval schema check: {manifest_p}")
        return None
    try:
        mdata = json.loads(manifest_p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Malformed manifest for eval schema check: {exc}")
        return None
    if not isinstance(mdata, dict) or not isinstance(mdata.get("skills"), list) or not mdata["skills"]:
        errors.append("Manifest skills list is missing or empty")
        return None
    names: set[str] = set()
    for idx, entry in enumerate(mdata["skills"]):
        if not isinstance(entry, dict) or not isinstance(entry.get("skill_name"), str) or not entry["skill_name"].strip():
            errors.append(f"Malformed skill entry at manifest index {idx}")
            continue
        names.add(entry["skill_name"])
    if not names:
        errors.append("Manifest contains zero valid skill_name entries")
        return None
    reintroduced = sorted(RETIRED_SKILLS & names)
    if reintroduced:
        errors.append(f"Manifest must not reintroduce retired skill(s): {reintroduced}")
    return names


def check_eval_schemas(root: Path) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    evals_dir = root_abs / "evals"
    errors: list[str] = []
    try:
        _assert_no_reparse_ancestors(None, root_abs)
    except (OSError, RuntimeError, ValueError) as exc:
        return {"passed": False, "status": "FAIL", "checked_datasets": 0, "errors": [f"Unsafe workspace root: {exc}"]}
    if not os.path.lexists(evals_dir) or not evals_dir.is_dir():
        return {"passed": False, "status": "FAIL", "checked_datasets": 0, "errors": [f"Missing evals directory: {evals_dir}"]}
    try:
        _assert_no_reparse_ancestors(root_abs, evals_dir)
    except (OSError, RuntimeError, ValueError) as exc:
        return {"passed": False, "status": "FAIL", "checked_datasets": 0, "errors": [f"Unsafe evals directory: {exc}"]}

    skill_names = _load_manifest_skill_names(root_abs, errors)

    for req_name in sorted(EXPECTED_EVAL_DATASET_INVENTORY):
        req_p = evals_dir / req_name
        if not os.path.lexists(req_p):
            errors.append(f"Missing required eval dataset: {req_name}")
        elif _is_reparse_point(req_p) or not req_p.is_file():
            errors.append(f"Unsafe or non-file required eval dataset: {req_name}")

    prompts_by_file: dict[str, set[str]] = {}
    checked = 0
    for fp in sorted(evals_dir.iterdir()):
        if fp.suffix not in (".json", ".jsonl"):
            continue
        if _is_reparse_point(fp):
            errors.append(f"Reparse point eval dataset refused: {fp.name}")
            continue
        if not fp.is_file():
            continue
        checked += 1
        try:
            rows = _load_eval_rows(fp)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{fp.name}: {exc}")
            continue
        inv = EXPECTED_EVAL_DATASET_INVENTORY.get(fp.name)
        is_v51_holdout = fp.name == "V51_ROUTING_HOLDOUT_EVALS.json"
        if fp.suffix == ".json":
            raw_obj = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(raw_obj, dict) and isinstance(raw_obj.get("total"), int) and raw_obj["total"] != len(rows):
                errors.append(f"{fp.name}: total={raw_obj['total']} != actual rows={len(rows)}")
            if is_v51_holdout:
                if not isinstance(raw_obj, dict):
                    errors.append(f"{fp.name}: root must be JSON object with metadata and cases")
                else:
                    if raw_obj.get("dataset_id") != "V51_ROUTING_HOLDOUT_EVALS":
                        errors.append(f"{fp.name}: invalid dataset_id {raw_obj.get('dataset_id')!r}")
                    if raw_obj.get("evaluation_status") != "LOCKED_OFFLINE_ONLY":
                        errors.append(f"{fp.name}: evaluation_status must be 'LOCKED_OFFLINE_ONLY'")
                    if raw_obj.get("blind_holdout") is not False:
                        errors.append(f"{fp.name}: blind_holdout must be strict bool False")
                    disj = raw_obj.get("disjoint_from")
                    if not isinstance(disj, list) or not all(h in disj for h in HISTORICAL_EVAL_BASELINE_SHA256):
                        errors.append(f"{fp.name}: disjoint_from must include all historical eval datasets")
                    if len(rows) != 28:
                        errors.append(f"{fp.name}: expected 28 holdout rows, got {len(rows)}")
        if inv is not None and len(rows) != inv["count"]:
            errors.append(f"{fp.name}: expected {inv['count']} rows, got {len(rows)}")

        seen_ids: set[str] = set()
        file_prompts: set[str] = set()
        require_routing_fields = fp.name in ("V5_ROUTING_AND_ANDROID_EVALS.json", "V51_ROUTING_HOLDOUT_EVALS.json")
        pri_retired_ids = RETIRED_EVAL_PRIMARY_CASE_IDS.get(fp.name, frozenset())
        neg_retired_ids = RETIRED_EVAL_NEGATIVE_CASE_IDS.get(fp.name, frozenset())
        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                errors.append(f"{fp.name}[{idx}]: row is not an object")
                continue
            rid_raw = row.get("id")
            if not isinstance(rid_raw, str) or not rid_raw.strip():
                errors.append(f"{fp.name}[{idx}]: missing or non-string id {rid_raw!r}")
                rid = ""
            elif rid_raw != rid_raw.strip():
                errors.append(f"{fp.name}[{idx}]: whitespace-padded id {rid_raw!r}")
                rid = rid_raw.strip()
            else:
                rid = rid_raw
                if rid in seen_ids:
                    errors.append(f"{fp.name}: duplicate id {rid!r}")
                else:
                    seen_ids.add(rid)
            prompt_txt = next((row.get(k) for k in ("prompt", "query", "input_prompt") if isinstance(row.get(k), str)), "")
            np = _norm_prompt(prompt_txt)
            if not np:
                errors.append(f"{fp.name}[{idx}] ({rid}): missing non-empty prompt")
            elif np in file_prompts:
                errors.append(f"{fp.name}: duplicate prompt at row {idx} ({rid})")
            else:
                file_prompts.add(np)
            if "is_negative" in row and type(row.get("is_negative")) is not bool:
                errors.append(f"{fp.name} ({rid}): is_negative must be bool")
            if is_v51_holdout:
                for bfield in ("builder_expected", "restraint_expected"):
                    if type(row.get(bfield)) is not bool:
                        errors.append(f"{fp.name} ({rid}): {bfield} must be strict bool")
                if row.get("language") not in ("en", "vi"):
                    errors.append(f"{fp.name} ({rid}): language must be 'en' or 'vi'")
                rc = row.get("routing_cluster")
                if not isinstance(rc, str) or not rc.strip():
                    errors.append(f"{fp.name} ({rid}): missing non-empty routing_cluster")
            is_neg_case = (
                row.get("is_negative") is True
                or row.get("is_policy_restraint_only") is True
                or row.get("test_type") in ("negative", "privacy_safety")
            )
            is_neg_allowed = is_neg_case or (not is_v51_holdout and row.get("restraint_expected") is True)
            if require_routing_fields and "expected_primary" not in row:
                errors.append(f"{fp.name} ({rid}): missing expected_primary")

            if fp.name == "V5_48_prompts.jsonl":
                if "expected_primary_skill" not in row:
                    errors.append(f"{fp.name} ({rid}): missing expected_primary_skill")
                elif not is_neg_allowed and not (isinstance(row.get("expected_primary_skill"), str) and row["expected_primary_skill"].strip()):
                    errors.append(f"{fp.name} ({rid}): positive case requires non-empty expected_primary_skill")
            elif fp.name == "eval_91_prompts_unified.json":
                if "expected_primary_v5_0" not in row:
                    errors.append(f"{fp.name} ({rid}): missing expected_primary_v5_0")
                elif not is_neg_allowed:
                    ep50 = row.get("expected_primary_v5_0")
                    if not (isinstance(ep50, list) and any(isinstance(x, str) and x.strip() for x in ep50)):
                        errors.append(f"{fp.name} ({rid}): positive case requires non-empty expected_primary_v5_0")
            elif inv is not None and "expected_primary" in inv.get("skill_fields", ()):
                if "expected_primary" not in row:
                    errors.append(f"{fp.name} ({rid}): missing expected_primary")

            exp_set: set[str] = set()
            if "expected_primary" in row:
                exp_val = row.get("expected_primary")
                if is_v51_holdout and is_neg_case and exp_val is not None:
                    errors.append(f"{fp.name} ({rid}): negative case must have expected_primary=null")
                else:
                    exp_set = _check_skill_ref(
                        exp_val,
                        dataset_name=fp.name,
                        rid=rid,
                        field_name="expected_primary",
                        skill_names=skill_names,
                        allow_null=is_neg_allowed,
                        allow_retired_ids=pri_retired_ids,
                        errors=errors,
                        require_str_only=is_v51_holdout,
                    )
                    if isinstance(exp_val, list) and not exp_val and not is_neg_allowed:
                        errors.append(f"{fp.name} ({rid}): empty expected_primary list on positive case")

            for extra_field in (
                "expected_supporting",
                "expected_primary_skill",
                "expected_supporting_skills",
                "expected_primary_v4_1",
                "expected_primary_v5_0",
                "expected_supporting_v5_0",
                "allowed_supporting_when_primary_null",
            ):
                if extra_field in row:
                    _check_skill_ref(
                        row.get(extra_field),
                        dataset_name=fp.name,
                        rid=rid,
                        field_name=extra_field,
                        skill_names=skill_names,
                        allow_null=True,
                        allow_retired_ids=frozenset(),
                        errors=errors,
                    )

            if require_routing_fields and "negative_skills" not in row:
                errors.append(f"{fp.name} ({rid}): missing negative_skills")
            if "negative_skills" in row:
                neg_list = row.get("negative_skills")
                if not isinstance(neg_list, list):
                    errors.append(f"{fp.name} ({rid}): negative_skills must be a list, got {type(neg_list).__name__}")
                else:
                    if is_v51_holdout and not neg_list:
                        errors.append(f"{fp.name} ({rid}): holdout negative_skills must be non-empty")
                    for neg in neg_list:
                        if not isinstance(neg, str) or not neg.strip():
                            errors.append(f"{fp.name} ({rid}): negative_skills item must be non-empty str, got {neg!r}")
                        elif skill_names is not None and neg not in skill_names:
                            if not (neg in RETIRED_SKILLS and rid in neg_retired_ids):
                                errors.append(f"{fp.name} ({rid}): unknown negative_skill {neg!r}")
                    if exp_set & {n for n in neg_list if isinstance(n, str)}:
                        errors.append(f"{fp.name} ({rid}): expected_primary overlaps negative_skills")
        if inv is not None and "id_set" in inv and seen_ids != inv["id_set"]:
            missing_ids = sorted(inv["id_set"] - seen_ids)
            extra_ids = sorted(seen_ids - inv["id_set"])
            errors.append(f"{fp.name}: expected exact ID set mismatch missing={missing_ids[:5]} extra={extra_ids[:5]}")
        prompts_by_file[fp.name] = file_prompts

    # Enforce prompt disjointness for V5.1 routing and V5.1.1 holdout suites vs prior sets.
    disjoint_checks = (
        ("V5_ROUTING_AND_ANDROID_EVALS.json", ("eval_91_prompts_unified.json", "rc3_holdout_prompts.json", "V5_48_prompts.jsonl", "RC3_SUPPLEMENTARY_EVALS.json", "RC3_LANGUAGE_POLICY_EVALS.json", "DOMAIN_BUILDER_DISCOVERY_EVALS.json", "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json")),
        ("V51_ROUTING_HOLDOUT_EVALS.json", tuple(HISTORICAL_EVAL_BASELINE_SHA256.keys())),
    )
    for target_name, priors in disjoint_checks:
        if target_name not in prompts_by_file:
            continue
        prior_union: set[str] = set()
        for pn in priors:
            prior_union.update(prompts_by_file.get(pn, set()))
        overlap = prompts_by_file[target_name] & prior_union
        if overlap:
            errors.append(f"{target_name}: {len(overlap)} prompt(s) overlap historical sets")

    return {
        "passed": len(errors) == 0,
        "status": "PASS" if not errors else "FAIL",
        "checked_datasets": checked,
        "errors": errors,
    }


def check_v52_eval_locks(root: Path) -> dict[str, Any]:
    """Verify SHA-256 locks and sidecars for V5.2 evaluation suite under evals/v52/ (if present or required)."""
    root_abs = _lexical_abs(root)
    v52_dir = root_abs / "evals" / "v52"
    errors: list[str] = []
    if not os.path.lexists(v52_dir):
        return {"passed": True, "status": "SKIPPED_NO_V52_DIR", "checked_files": 0, "errors": []}
    if _is_reparse_point(v52_dir) or not v52_dir.is_dir():
        return {"passed": False, "status": "FAIL", "checked_files": 0, "errors": [f"Unsafe evals/v52 directory: {v52_dir}"]}
    _assert_no_reparse_ancestors(root_abs, v52_dir)
    checked = 0
    for fname, exp_digest in sorted(REQUIRED_V52_EVAL_SHA256.items()):
        fp = v52_dir / fname
        lock_p = v52_dir / f"{Path(fname).stem}.sha256"
        if not fp.is_file() or _is_reparse_point(fp):
            errors.append(f"Missing or unsafe V5.2 eval file: evals/v52/{fname}")
            continue
        actual_digest = _sha256_file(fp)
        if actual_digest != exp_digest:
            errors.append(f"V5.2 eval digest mismatch for {fname}: actual={actual_digest} != expected={exp_digest}")
        if not lock_p.is_file() or _is_reparse_point(lock_p):
            errors.append(f"Missing or unsafe V5.2 eval sidecar lock: evals/v52/{lock_p.name}")
        else:
            raw_lines = [ln for ln in lock_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if len(raw_lines) != 1 or not _LOCK_LINE_RE.match(raw_lines[0]):
                errors.append(f"Malformed V5.2 lock file: {lock_p.name}")
            else:
                m = _LOCK_LINE_RE.match(raw_lines[0])
                assert m is not None
                if m.group(1).lower() != actual_digest or m.group(2) != fname:
                    errors.append(f"V5.2 lock mismatch in {lock_p.name}")
        checked += 1
    return {"passed": len(errors) == 0, "status": "PASS" if not errors else "FAIL", "checked_files": checked, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify independent eval SHA-256 locks and schemas.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root.")
    parser.add_argument("--check-locks", action="store_true", help="Check baseline hashes and .sha256 sidecars.")
    parser.add_argument("--check-schemas", action="store_true", help="Check eval JSON/JSONL schemas and disjointness.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)

    run_locks = args.check_locks or not args.check_schemas
    run_schemas = args.check_schemas or not args.check_locks
    root_abs = _lexical_abs(args.root)
    report: dict[str, Any] = {"root": str(root_abs)}
    passed = True
    if run_locks:
        res_locks = check_eval_locks(root_abs)
        report["eval_lock_integrity"] = res_locks
        passed = passed and bool(res_locks["passed"])
        res_v52 = check_v52_eval_locks(root_abs)
        report["v52_eval_lock_integrity"] = res_v52
        passed = passed and bool(res_v52["passed"])
    if run_schemas:
        res_schemas = check_eval_schemas(root_abs)
        report["eval_schema_validation"] = res_schemas
        passed = passed and bool(res_schemas["passed"])
    report["passed"] = passed
    report["status"] = "PASS" if passed else "FAIL"

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        if "eval_lock_integrity" in report:
            rl = report["eval_lock_integrity"]
            print(f"[{rl['status']}] eval_lock_integrity: datasets={rl['checked_datasets']} locks={rl['checked_locks']} historical={rl['historical_verified']}")
            for e in rl["errors"]:
                print(f"ERROR: {e}", file=sys.stderr)
        if "v52_eval_lock_integrity" in report:
            rv = report["v52_eval_lock_integrity"]
            print(f"[{rv['status']}] v52_eval_lock_integrity: files={rv['checked_files']}")
            for e in rv["errors"]:
                print(f"ERROR: {e}", file=sys.stderr)
        if "eval_schema_validation" in report:
            rs = report["eval_schema_validation"]
            print(f"[{rs['status']}] eval_schema_validation: datasets={rs['checked_datasets']}")
            for e in rs["errors"]:
                print(f"ERROR: {e}", file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
