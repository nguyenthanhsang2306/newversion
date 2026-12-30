"""V5.2 evaluation dataset SHA-256 lock and strict schema validator (<15 KB, stdlib)."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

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

REQUIRED_HOLDOUT_EVAL_SHA256: dict[str, str] = {
    "V51_ROUTING_HOLDOUT_EVALS.json": "eea872f8ac57fa7af26cf0218e28bf6fca28365097cc8406caae55cbffa87611",
}

LEGACY_NO_SIDECAR_EVALS: frozenset[str] = frozenset(
    {"eval_91_prompts_unified.json", "rc3_holdout_prompts.json", "V5_48_prompts.jsonl"}
)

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
    "DOMAIN_BUILDER_DISCOVERY_EVALS.json": {"count": 64, "id_set": frozenset(f"DB-{i:02d}" for i in range(1, 65)), "skill_fields": ("expected_primary", "expected_supporting")},
    "DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json": {"count": 40, "id_set": frozenset(f"RM-{i:02d}" for i in range(1, 41)), "skill_fields": ()},
    "eval_91_prompts_unified.json": {
        "count": 92,
        "id_set": frozenset([f"H{i:02d}" for i in range(1, 7)] + [f"N{i:02d}" for i in range(1, 6)] + [f"R{i:02d}" for i in range(1, 5)] + [f"E{i:02d}" for i in range(1, 5)] + [f"A{i:02d}" for i in range(1, 4)] + [f"D{i:02d}" for i in range(1, 3)] + [f"G{i:02d}" for i in range(1, 4)] + [f"C{i:02d}" for i in range(1, 13)] + [f"V5-{i:02d}" for i in range(1, 54)]),
        "skill_fields": ("expected_primary_v4_1", "expected_primary_v5_0", "expected_supporting_v5_0", "allowed_supporting_when_primary_null"),
    },
    "rc3_holdout_prompts.json": {
        "count": 30,
        "id_set": frozenset([f"VH-{i:02d}" for i in range(1, 9)] + [f"EN-{i:02d}" for i in range(1, 9)] + [f"MD-{i:02d}" for i in range(1, 9)] + [f"NG-{i:02d}" for i in range(1, 7)]),
        "skill_fields": ("expected_primary", "expected_supporting"),
    },
    "RC3_LANGUAGE_POLICY_EVALS.json": {"count": 36, "id_set": frozenset(f"LANG-{i:02d}" for i in range(1, 37)), "skill_fields": ("expected_primary",)},
    "RC3_SUPPLEMENTARY_EVALS.json": {"count": 24, "id_set": frozenset(f"SUP-{i:02d}" for i in range(1, 25)), "skill_fields": ("expected_primary", "expected_supporting")},
    "V5_48_prompts.jsonl": {"count": 53, "id_set": frozenset(f"V5-{i:02d}" for i in range(1, 54)), "skill_fields": ("expected_primary_skill", "expected_supporting_skills")},
    "V5_ROUTING_AND_ANDROID_EVALS.json": {"count": 28, "id_set": frozenset(f"RND-{i:02d}" for i in range(1, 29)), "skill_fields": ("expected_primary", "negative_skills")},
    "V51_ROUTING_HOLDOUT_EVALS.json": {"count": 28, "id_set": frozenset(f"HLD-{i:02d}" for i in range(1, 29)), "skill_fields": ("expected_primary", "negative_skills")},
}

REQUIRED_V52_EVAL_SHA256: dict[str, str] = {
    "V52_EFFECTIVENESS_DEV_EVALS.json": "9ec65888e80b3b2843ce539a819df46225e426fb1349b15a2a98094d166e4c98",
    "V52_EFFECTIVENESS_HOLDOUT_EVALS.json": "a7fb7a708426e2a1c0f791b7135466b3d10514499ee9b6f330104602aac9cb81",
    "V52_SCORING_RUBRIC.json": "32a394f483bbf62b65e0f79dc6a52dd9f2647a9271381053fb92c43265f77858",
    "V52_EVAL_ERRATA_AND_MANIFEST.json": "5779196f1d2fc0222538535ede6d809463ddec97cb2aa7fbed7e355f4ee381cb",
    "V52_CONFIRMATION_HOLDOUT_V2.json": "0704429d99249bd040893b667d617b91f2e78002eaab468b38813dd6ebf03ffc",
}

V52_EXPECTED_COUNTS: dict[str, tuple[int, str]] = {
    "V52_EFFECTIVENESS_DEV_EVALS.json": (140, "dev"),
    "V52_EFFECTIVENESS_HOLDOUT_EVALS.json": (60, "holdout"),
    "V52_CONFIRMATION_HOLDOUT_V2.json": (30, "confirmation_holdout_v2"),
}

_LOCK_LINE_RE = re.compile(r"^\s*([0-9a-fA-F]{64})\s+\*?([^\s/\\]+)\s*$")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def _is_v52_required(root_abs: Path, require_v52: bool | None) -> bool:
    if require_v52 is not None:
        return bool(require_v52)
    cs = root_abs / "CHECKSUMS.sha256"
    if cs.is_file():
        try:
            txt = cs.read_text(encoding="utf-8", errors="replace")
            if "evals/v52/" in txt:
                return True
        except OSError:
            pass
    v52_dir = root_abs / "evals" / "v52"
    return os.path.lexists(v52_dir)


def check_v52_eval_locks(
    root_abs: Path,
    *,
    is_reparse_fn: Any,
    assert_ancestors_fn: Any,
    require_v52: bool | None = None,
) -> dict[str, Any]:
    """Verify SHA-256 locks and sidecars for V5.2 evaluation files under evals/v52/ (fail-closed when required)."""
    v52_dir = root_abs / "evals" / "v52"
    errors: list[str] = []
    must_exist = _is_v52_required(root_abs, require_v52)
    if not os.path.lexists(v52_dir):
        if must_exist:
            return {
                "passed": False,
                "status": "FAIL",
                "checked_files": 0,
                "errors": [f"Missing required V5.2 eval directory: {v52_dir}"],
            }
        return {"passed": True, "status": "SKIPPED_NO_V52_DIR", "checked_files": 0, "errors": []}
    if is_reparse_fn(v52_dir) or not v52_dir.is_dir():
        return {"passed": False, "status": "FAIL", "checked_files": 0, "errors": [f"Unsafe evals/v52 directory: {v52_dir}"]}
    assert_ancestors_fn(root_abs, v52_dir)

    checked = 0
    for fname, exp_digest in sorted(REQUIRED_V52_EVAL_SHA256.items()):
        fp = v52_dir / fname
        lock_p = v52_dir / f"{Path(fname).stem}.sha256"
        if not fp.is_file() or is_reparse_fn(fp):
            errors.append(f"Missing or unsafe V5.2 eval file: evals/v52/{fname}")
            continue
        actual_digest = _sha256_file(fp)
        if actual_digest != exp_digest:
            errors.append(f"V5.2 eval digest mismatch for {fname}: actual={actual_digest} != expected={exp_digest}")
        if not lock_p.is_file() or is_reparse_fn(lock_p):
            errors.append(f"Missing or unsafe V5.2 eval sidecar lock: evals/v52/{lock_p.name}")
        else:
            raw_lines = [ln for ln in lock_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
            m = _LOCK_LINE_RE.match(raw_lines[0]) if len(raw_lines) == 1 else None
            if not m or m.group(1).lower() != actual_digest or m.group(2) != fname:
                errors.append(f"V5.2 lock mismatch in {lock_p.name}")
        checked += 1

    return {"passed": len(errors) == 0, "status": "PASS" if not errors else "FAIL", "checked_files": checked, "errors": errors}


def check_v52_eval_schemas(
    root_abs: Path,
    *,
    skill_names: set[str] | None,
    is_reparse_fn: Any,
    require_v52: bool | None = None,
) -> dict[str, Any]:
    """Validate V5.2 dataset schemas, unique IDs, split/count consistency, skill slugs, and errata manifest."""
    v52_dir = root_abs / "evals" / "v52"
    errors: list[str] = []
    must_exist = _is_v52_required(root_abs, require_v52)
    if not os.path.lexists(v52_dir):
        if must_exist:
            return {"passed": False, "status": "FAIL", "checked_datasets": 0, "errors": [f"Missing required evals/v52 directory"]}
        return {"passed": True, "status": "SKIPPED_NO_V52_DIR", "checked_datasets": 0, "errors": []}

    checked = 0
    seen_all_ids: set[str] = set()
    prompts_by_split: dict[str, set[str]] = {}
    for fname, (exp_total, exp_split) in sorted(V52_EXPECTED_COUNTS.items()):
        fp = v52_dir / fname
        if not fp.is_file() or is_reparse_fn(fp):
            errors.append(f"Missing or unsafe V5.2 dataset: evals/v52/{fname}")
            continue
        checked += 1
        try:
            doc = json.loads(fp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{fname}: invalid JSON ({exc})")
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("cases"), list):
            errors.append(f"{fname}: root must be object with 'cases' list")
            continue
        cases = doc["cases"]
        if doc.get("total") != exp_total or len(cases) != exp_total:
            errors.append(f"{fname}: expected total/len={exp_total}, got total={doc.get('total')} len={len(cases)}")
        if doc.get("split") != exp_split:
            errors.append(f"{fname}: split={doc.get('split')!r} != {exp_split!r}")
        prompts_by_split[fname] = set()
        seen_fams: set[str] = set()
        for idx, row in enumerate(cases):
            if not isinstance(row, dict):
                errors.append(f"{fname}[{idx}]: row must be dict")
                continue
            rid = row.get("id")
            if not isinstance(rid, str) or not rid.strip():
                errors.append(f"{fname}[{idx}]: missing id")
                continue
            if rid in seen_all_ids:
                errors.append(f"{fname} ({rid}): duplicate case id across V5.2 datasets")
            seen_all_ids.add(rid)
            if row.get("split") != exp_split:
                errors.append(f"{fname} ({rid}): row split {row.get('split')!r} != {exp_split!r}")
            pr = row.get("prompt")
            if not isinstance(pr, str) or not pr.strip():
                errors.append(f"{fname} ({rid}): missing non-empty prompt")
            else:
                prompts_by_split[fname].add(" ".join(pr.lower().split()))
            tf = row.get("task_family")
            if not isinstance(tf, str) or not tf.strip() or tf in seen_fams:
                errors.append(f"{fname} ({rid}): invalid/duplicate task_family {tf!r}")
            else:
                seen_fams.add(tf)
            ep = row.get("expected_primary")
            if ep is not None and (not isinstance(ep, str) or (skill_names is not None and ep not in skill_names)):
                errors.append(f"{fname} ({rid}): invalid expected_primary {ep!r}")
            acc = row.get("acceptable_primaries")
            if not isinstance(acc, list) or (ep is not None and not acc):
                errors.append(f"{fname} ({rid}): acceptable_primaries must be non-empty list when expected_primary is set")
            elif skill_names is not None:
                for a in acc:
                    if a is not None and (not isinstance(a, str) or a not in skill_names):
                        errors.append(f"{fname} ({rid}): unknown acceptable_primary {a!r}")
            for lf in ("expected_supporting", "negative_skills"):
                vals = row.get(lf)
                if not isinstance(vals, list):
                    errors.append(f"{fname} ({rid}): {lf} must be list")
                elif skill_names is not None:
                    for item in vals:
                        if not isinstance(item, str) or item not in skill_names:
                            errors.append(f"{fname} ({rid}): unknown {lf} item {item!r}")

    # Verify cross-split prompt disjointness across V5.2 files
    names_list = sorted(prompts_by_split)
    for i in range(len(names_list)):
        for j in range(i + 1, len(names_list)):
            ov = prompts_by_split[names_list[i]] & prompts_by_split[names_list[j]]
            if ov:
                errors.append(f"Prompt overlap between {names_list[i]} and {names_list[j]}: {len(ov)} prompt(s)")

    # Validate rubric, errata manifest linkage, and scoring_contract action taxonomy cleanly
    rub_p = v52_dir / "V52_SCORING_RUBRIC.json"
    if not rub_p.is_file() or is_reparse_fn(rub_p):
        errors.append("Missing V52_SCORING_RUBRIC.json")
    else:
        try:
            rub_doc = json.loads(rub_p.read_text(encoding="utf-8"))
            checked += 1
            if not isinstance(rub_doc, dict) or not rub_doc.get("schema_version"):
                errors.append("V52_SCORING_RUBRIC.json missing schema_version")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"V52_SCORING_RUBRIC.json invalid JSON: {exc}")

    err_p = v52_dir / "V52_EVAL_ERRATA_AND_MANIFEST.json"
    if not err_p.is_file() or is_reparse_fn(err_p):
        errors.append("Missing V52_EVAL_ERRATA_AND_MANIFEST.json")
    else:
        try:
            err_doc = json.loads(err_p.read_text(encoding="utf-8"))
            checked += 1
            cgroups = err_doc.get("case_groups")
            if not isinstance(cgroups, dict) or len(cgroups) < 200:
                errors.append("V52_EVAL_ERRATA_AND_MANIFEST.json must document >=200 Phase 0 case_groups")
            else:
                orphans = sorted(set(cgroups) - seen_all_ids)
                if orphans:
                    errors.append(f"V52_EVAL_ERRATA_AND_MANIFEST.json orphan case_groups: {orphans[:5]}")
            valid_actions = set((err_doc.get("scoring_contract_v1_1") or {}).get("action_taxonomy") or ())
            if valid_actions:
                v2_p = v52_dir / "V52_CONFIRMATION_HOLDOUT_V2.json"
                if v2_p.is_file():
                    v2_doc = json.loads(v2_p.read_text(encoding="utf-8"))
                    for row in v2_doc.get("cases", []):
                        ea = row.get("expected_action")
                        if ea is not None and ea not in valid_actions:
                            errors.append(f"V52_CONFIRMATION_HOLDOUT_V2.json ({row.get('id')}): invalid expected_action {ea!r}")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"V52_EVAL_ERRATA_AND_MANIFEST.json invalid JSON: {exc}")

    return {"passed": len(errors) == 0, "status": "PASS" if not errors else "FAIL", "checked_datasets": checked, "errors": errors}
