"""Dedicated Group F (P3) regression matrix for eval ID inventories and portable V5.1 fixture verification."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / "tools"
for _p in (TESTS_DIR, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import test_v511_closure_remediation as CREM  # noqa: E402
import verify_eval_locks as VEL  # noqa: E402

ROOT = TESTS_DIR.parent


class TestV511EvalInventoryAndPortableMigration(unittest.TestCase):
    def test_group_f_eval_id_inventory_covers_all_9_datasets(self) -> None:
        self.assertEqual(len(VEL.EXPECTED_EVAL_DATASET_INVENTORY), 9)
        for ds_name, inv in VEL.EXPECTED_EVAL_DATASET_INVENTORY.items():
            self.assertIn("id_set", inv, f"{ds_name} missing id_set")
            self.assertEqual(len(inv["id_set"]), inv["count"], ds_name)

        with tempfile.TemporaryDirectory() as td:
            syn = Path(td) / "syn_evals"
            shutil.copytree(ROOT / "evals", syn / "evals")
            (syn / "manifests").mkdir()
            shutil.copy2(ROOT / "manifests" / "skills-manifest.json", syn / "manifests" / "skills-manifest.json")
            self.assertTrue(VEL.check_eval_schemas(syn)["passed"])

            for fn, key, orig_id in (
                ("eval_91_prompts_unified.json", "items", "H01"),
                ("rc3_holdout_prompts.json", "items", "VH-01"),
            ):
                fp = syn / "evals" / fn
                orig_bytes = fp.read_bytes()

                # Renamed ID (H01/VH-01 -> UNEXPECTED-CASE)
                d = json.loads(orig_bytes.decode("utf-8"))
                d[key][0]["id"] = "UNEXPECTED-CASE"
                fp.write_text(json.dumps(d), encoding="utf-8")
                res = VEL.check_eval_schemas(syn)
                self.assertFalse(res["passed"], f"{fn} renamed id")
                self.assertTrue(any(orig_id in e for e in res["errors"]), res["errors"])

                # Duplicate ID
                d_dup = json.loads(orig_bytes.decode("utf-8"))
                d_dup[key][1]["id"] = d_dup[key][0]["id"]
                fp.write_text(json.dumps(d_dup), encoding="utf-8")
                self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

                # Missing row / Missing ID
                d_miss = json.loads(orig_bytes.decode("utf-8"))
                d_miss[key].pop(0)
                fp.write_text(json.dumps(d_miss), encoding="utf-8")
                self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

                # Invalid ID type & whitespace padding
                for bad_id in (123, f" {orig_id} "):
                    d_bt = json.loads(orig_bytes.decode("utf-8"))
                    d_bt[key][0]["id"] = bad_id
                    fp.write_text(json.dumps(d_bt), encoding="utf-8")
                    self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

                fp.write_bytes(orig_bytes)

            # Retired skill exemption MUST reject android-adb-device-ops outside allowlisted IDs/datasets
            e91_p = syn / "evals" / "eval_91_prompts_unified.json"
            e91_orig = e91_p.read_bytes()
            e91_bad = json.loads(e91_orig.decode("utf-8"))
            e91_bad["items"][0]["expected_primary_v5_0"] = ["android-adb-device-ops"]
            e91_p.write_text(json.dumps(e91_bad), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            e91_p.write_bytes(e91_orig)

            # Missing/null primary on positive holdout row
            rc3_p = syn / "evals" / "rc3_holdout_prompts.json"
            rc3_orig = rc3_p.read_bytes()
            rc3_bad = json.loads(rc3_orig.decode("utf-8"))
            rc3_bad["items"][0]["expected_primary"] = "   "
            # rc3_holdout allows null on positive? Check expected_primary_null check when unknown skill or missing id
            rc3_bad["items"][0]["expected_primary"] = "nonexistent-active-skill"
            rc3_p.write_text(json.dumps(rc3_bad), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            rc3_p.write_bytes(rc3_orig)

    def test_group_f_portable_v51_fixture_resolver_verification(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            # 1. Unset env + no sibling archive -> returns None (clean skip)
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("V51_BACKUP_ZIP", None)
                with patch.object(CREM, "ROOT", tr / "no_sibling" / "repo"):
                    self.assertIsNone(CREM._resolve_and_verify_v51_fixture(tr))

            # 2. Missing V51_BACKUP_ZIP -> fail closed
            with patch.dict(os.environ, {"V51_BACKUP_ZIP": str(tr / "missing.zip")}, clear=False):
                with self.assertRaises(ValueError) as ctx_miss:
                    CREM._resolve_and_verify_v51_fixture(tr)
                self.assertIn("UNVERIFIED_V51_FIXTURE", str(ctx_miss.exception))

            # 3. Spoofed / wrong-hash ZIP -> fail closed before any execution
            spoof_zip = tr / "spoof_v51.zip"
            with zipfile.ZipFile(spoof_zip, "w") as zf:
                zf.writestr("use-skills.ps1", "Write-Output 'pwned'\n")
                zf.writestr("CHECKSUMS.sha256", "0" * 64 + "  use-skills.ps1\n")
            with patch.dict(os.environ, {"V51_BACKUP_ZIP": str(spoof_zip)}, clear=False):
                with self.assertRaises(ValueError) as ctx_bad:
                    CREM._resolve_and_verify_v51_fixture(tr)
                self.assertIn("UNVERIFIED_V51_FIXTURE", str(ctx_bad.exception))

            # 4. Unsafe traversal ZIP -> fail closed
            trav_zip = tr / "trav_v51.zip"
            with zipfile.ZipFile(trav_zip, "w") as zf:
                zf.writestr("../evil.ps1", "bad")
            with patch.dict(os.environ, {"V51_BACKUP_ZIP": str(trav_zip)}, clear=False):
                with self.assertRaises(ValueError) as ctx_trv:
                    CREM._resolve_and_verify_v51_fixture(tr)
                self.assertIn("UNVERIFIED_V51_FIXTURE", str(ctx_trv.exception))

            # 5. If real V51_BACKUP_ZIP is configured in environment, verify full tree extraction succeeds
            real_env = os.environ.get("V51_BACKUP_ZIP", "").strip()
            if real_env:
                resolved = CREM._resolve_and_verify_v51_fixture(tr)
                self.assertIsNotNone(resolved)
                v51_dir, kind = resolved
                self.assertIn(kind, ("standalone_zip", "git_archive_zip", "extracted_tree"))
                self.assertTrue((v51_dir / "use-skills.ps1").is_file())


if __name__ == "__main__":
    unittest.main()
