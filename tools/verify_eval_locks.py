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


def check_eval_schemas(root: Path) -> dict[str, Any]:
    root_abs = _lexical_abs(root)
    evals_dir = root_abs / "evals"
    errors: list[str] = []
    if not evals_dir.is_dir():
        return {"passed": False, "status": "FAIL", "checked_datasets": 0, "errors": [f"Missing evals directory: {evals_dir}"]}

    skill_names: set[str] | None = None
    manifest_p = root_abs / "manifests" / "skills-manifest.json"
    if manifest_p.is_file() and not _is_reparse_point(manifest_p):
        try:
            mdata = json.loads(manifest_p.read_text(encoding="utf-8"))
            skill_names = {s["skill_name"] for s in mdata.get("skills", []) if isinstance(s, dict) and "skill_name" in s}
        except (OSError, json.JSONDecodeError, KeyError) as exc:
            errors.append(f"Failed loading manifest for eval schema check: {exc}")

    prompts_by_file: dict[str, set[str]] = {}
    checked = 0
    for fp in sorted(evals_dir.iterdir()):
        if not fp.is_file() or fp.suffix not in (".json", ".jsonl") or _is_reparse_point(fp):
            continue
        checked += 1
        try:
            rows = _load_eval_rows(fp)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{fp.name}: {exc}")
            continue
        is_v51_holdout = fp.name == "V51_ROUTING_HOLDOUT_EVALS.json"
        if is_v51_holdout:
            root_obj = json.loads(fp.read_text(encoding="utf-8"))
            if not isinstance(root_obj, dict):
                errors.append(f"{fp.name}: root must be JSON object with metadata and cases")
            else:
                if root_obj.get("dataset_id") != "V51_ROUTING_HOLDOUT_EVALS":
                    errors.append(f"{fp.name}: invalid dataset_id {root_obj.get('dataset_id')!r}")
                if root_obj.get("evaluation_status") != "LOCKED_OFFLINE_ONLY":
                    errors.append(f"{fp.name}: evaluation_status must be 'LOCKED_OFFLINE_ONLY'")
                if root_obj.get("blind_holdout") is not False:
                    errors.append(f"{fp.name}: blind_holdout must be strict bool False")
                disj = root_obj.get("disjoint_from")
                if not isinstance(disj, list) or not all(h in disj for h in HISTORICAL_EVAL_BASELINE_SHA256):
                    errors.append(f"{fp.name}: disjoint_from must include all historical eval datasets")
                if len(rows) != 28:
                    errors.append(f"{fp.name}: expected 28 holdout rows, got {len(rows)}")
        seen_ids: set[str] = set()
        file_prompts: set[str] = set()
        require_routing_fields = fp.name in ("V5_ROUTING_AND_ANDROID_EVALS.json", "V51_ROUTING_HOLDOUT_EVALS.json")
        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                errors.append(f"{fp.name}[{idx}]: row is not an object")
                continue
            rid = row.get("id")
            if not isinstance(rid, str) or not rid.strip():
                errors.append(f"{fp.name}[{idx}]: missing or non-string id")
            elif rid in seen_ids:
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
            is_neg_case = row.get("is_negative") is True
            is_neg_allowed = is_neg_case or (not is_v51_holdout and row.get("restraint_expected") is True)
            if require_routing_fields and "expected_primary" not in row:
                errors.append(f"{fp.name} ({rid}): missing expected_primary")
            if "expected_primary" in row:
                exp = row.get("expected_primary")
                if exp is None:
                    if not is_neg_allowed:
                        errors.append(f"{fp.name} ({rid}): null expected_primary on positive case")
                elif is_v51_holdout and is_neg_case:
                    errors.append(f"{fp.name} ({rid}): negative case must have expected_primary=null")
                elif isinstance(exp, str):
                    if not exp.strip():
                        if not is_neg_allowed:
                            errors.append(f"{fp.name} ({rid}): empty expected_primary string on positive case")
                    elif skill_names is not None and exp not in skill_names:
                        if not (exp in RETIRED_SKILLS and rid in RETIRED_EVAL_PRIMARY_CASE_IDS.get(fp.name, frozenset())):
                            errors.append(f"{fp.name} ({rid}): unknown expected_primary {exp!r}")
                elif isinstance(exp, list):
                    if is_v51_holdout:
                        errors.append(f"{fp.name} ({rid}): holdout expected_primary must be string or null")
                    elif not exp and not is_neg_allowed:
                        errors.append(f"{fp.name} ({rid}): empty expected_primary list on positive case")
                    for sn in exp:
                        if not isinstance(sn, str) or not sn.strip():
                            errors.append(f"{fp.name} ({rid}): expected_primary element must be non-empty str")
                        elif skill_names is not None and sn not in skill_names:
                            if not (sn in RETIRED_SKILLS and rid in RETIRED_EVAL_PRIMARY_CASE_IDS.get(fp.name, frozenset())):
                                errors.append(f"{fp.name} ({rid}): unknown expected_primary {sn!r}")
                else:
                    errors.append(f"{fp.name} ({rid}): expected_primary has invalid type {type(exp).__name__}")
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
                            if not (neg in RETIRED_SKILLS and rid in RETIRED_EVAL_NEGATIVE_CASE_IDS.get(fp.name, frozenset())):
                                errors.append(f"{fp.name} ({rid}): unknown negative_skill {neg!r}")
                    exp_val = row.get("expected_primary")
                    exp_set = {exp_val} if isinstance(exp_val, str) else (set(exp_val) if isinstance(exp_val, list) else set())
                    if exp_set & {n for n in neg_list if isinstance(n, str)}:
                        errors.append(f"{fp.name} ({rid}): expected_primary overlaps negative_skills")
        if is_v51_holdout and seen_ids != {f"HLD-{i:02d}" for i in range(1, 29)}:
            errors.append(f"{fp.name}: expected exact ID set HLD-01..HLD-28")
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
        if "eval_schema_validation" in report:
            rs = report["eval_schema_validation"]
            print(f"[{rs['status']}] eval_schema_validation: datasets={rs['checked_datasets']}")
            for e in rs["errors"]:
                print(f"ERROR: {e}", file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
