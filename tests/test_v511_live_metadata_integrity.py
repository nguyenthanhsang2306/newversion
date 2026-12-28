"""Dedicated Group B (P2) regression matrix for indexed vs returned content hash integrity."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_v511_closure_remediation import BKI, C, DSB_SCRIPTS, _seed_gpio_kb  # noqa: E402


class TestV511LiveMetadataIntegrity(unittest.TestCase):
    def test_group_b_fetch_search_cli_unicode_and_reconciliation_matrix(self) -> None:
        for fb in (False, True):
            with self.subTest(force_fallback=fb):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / "gb_mat"
                    kb, s_loc, s_ext, _ = _seed_gpio_kb(
                        proj,
                        conflict_status="SAFETY_OVERRIDE_REQUIRED",
                        conflict_with=["SRC-LOCAL-SCHEM"],
                        include_ext_note=False,
                    )
                    BKI.build_index(proj, force_fallback=fb)
                    reg_p = kb / "source-registry.json"

                    s_norm = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                    s_meta = BKI.search_index(proj, "SRC-EXT-5V", scope="supplementary_only", force_fallback=fb)
                    cid_norm = s_norm["results"][0]["chunk_id"]
                    sha_norm_idx = s_norm["results"][0]["content_sha256"]
                    cid_meta = s_meta["results"][0]["chunk_id"]
                    sha_meta_idx = s_meta["results"][0]["content_sha256"]

                    with patch.object(BKI, "build_index", side_effect=AssertionError("Must not rebuild on fetch")):
                        # 1. Unchanged content (normal + metadata-only)
                        f_norm = BKI.fetch_chunk(proj, cid_norm, scope="local_only", expected_sha256=sha_norm_idx)
                        self.assertTrue(f_norm["body_sha256_verified"])
                        self.assertTrue(f_norm["indexed_body_sha256_verified"])
                        self.assertFalse(f_norm["body_reconciled_at_fetch"])
                        self.assertEqual(f_norm["body_sha256_scope"], "indexed_stored_body")
                        self.assertEqual(
                            f_norm["body_sha256_computed"],
                            hashlib.sha256(f_norm["chunk"]["body"].encode("utf-8")).hexdigest(),
                        )

                        f_meta_unchanged = BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only", expected_sha256=sha_meta_idx)
                        self.assertTrue(f_meta_unchanged["body_sha256_verified"])
                        self.assertEqual(
                            f_meta_unchanged["body_sha256_computed"],
                            hashlib.sha256(f_meta_unchanged["chunk"]["body"].encode("utf-8")).hexdigest(),
                        )

                        # 2. SAFETY_OVERRIDE_REQUIRED -> NONE (returned body updates, indexed digest preserved, verified=False)
                        reg_resolved = json.loads(reg_p.read_text(encoding="utf-8"))
                        reg_resolved["sources"][1].update(
                            conflict_status="NONE",
                            authority_scope="SUPPLEMENTARY_CONTEXT",
                            conflict_with=[],
                        )
                        reg_p.write_text(json.dumps(reg_resolved), encoding="utf-8")

                        # Passing indexed SHA from earlier search_index as expected_sha256 MUST still validate stored index body!
                        f_res = BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only", expected_sha256=sha_meta_idx)
                        ret_sha = hashlib.sha256(f_res["chunk"]["body"].encode("utf-8")).hexdigest()
                        self.assertEqual(f_res["body_sha256_computed"], ret_sha)
                        self.assertEqual(f_res["returned_body_sha256"], ret_sha)
                        self.assertEqual(f_res["indexed_body_sha256"], sha_meta_idx)
                        self.assertEqual(f_res["chunk"]["content_sha256"], sha_meta_idx)
                        self.assertTrue(f_res["indexed_body_sha256_verified"])
                        self.assertTrue(f_res["body_reconciled_at_fetch"])
                        self.assertFalse(f_res["body_sha256_verified"])
                        self.assertEqual(f_res["body_sha256_scope"], "live_reconciled_metadata_overlay")
                        self.assertNotEqual(ret_sha, sha_meta_idx)
                        self.assertIn("Conflict: NONE", f_res["chunk"]["body"])

                        # 3. NONE -> SAFETY_OVERRIDE_REQUIRED + Vietnamese Unicode + regex backslashes (\1, \g<1>) in limitations
                        vi_lim = r"Cảnh báo tiếng Việt: vượt 3.3V gây hỏng \1 \g<1> vĩnh viễn."
                        reg_escalated = json.loads(reg_p.read_text(encoding="utf-8"))
                        reg_escalated["sources"][1].update(
                            conflict_status="SAFETY_OVERRIDE_REQUIRED",
                            authority_scope="SAFETY_CONSTRAINT",
                            conflict_with=["SRC-LOCAL-SCHEM"],
                            limitations=vi_lim,
                        )
                        reg_p.write_text(json.dumps(reg_escalated, ensure_ascii=False), encoding="utf-8")
                        f_esc = BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only")
                        ret_sha_esc = hashlib.sha256(f_esc["chunk"]["body"].encode("utf-8")).hexdigest()
                        self.assertEqual(f_esc["body_sha256_computed"], ret_sha_esc)
                        self.assertEqual(f_esc["indexed_body_sha256"], sha_meta_idx)
                        self.assertFalse(f_esc["body_sha256_verified"])
                        self.assertIn(vi_lim, f_esc["chunk"]["body"])

                        # 4. Change conflict reason + repeated fetch parity via CLI JSON
                        reg_reason = json.loads(reg_p.read_text(encoding="utf-8"))
                        reg_reason["sources"][1]["limitations"] = "Updated thermal derail risk at 5.0V."
                        reg_p.write_text(json.dumps(reg_reason), encoding="utf-8")
                        cli_res = subprocess.run(
                            [
                                sys.executable, "-B", str(DSB_SCRIPTS / "build_knowledge_index.py"),
                                "fetch", "--project-root", str(proj), "--chunk-id", cid_meta,
                                "--scope", "supplementary_only", "--format", "json",
                            ],
                            capture_output=True, text=True, encoding="utf-8", check=True,
                        )
                        cli_obj = json.loads(cli_res.stdout)
                        cli_sha = hashlib.sha256(cli_obj["chunk"]["body"].encode("utf-8")).hexdigest()
                        self.assertEqual(cli_obj["body_sha256_computed"], cli_sha)
                        self.assertEqual(cli_obj["indexed_body_sha256"], sha_meta_idx)
                        self.assertFalse(cli_obj["body_sha256_verified"])

                        # Wrong expected_sha256 -> CHUNK_SHA256_MISMATCH
                        with self.assertRaises(ValueError) as ctx_exp:
                            BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only", expected_sha256="f" * 64)
                        self.assertIn("CHUNK_SHA256_MISMATCH", str(ctx_exp.exception))

                        # Hash matches on disk, but registry becomes invalid -> SAFETY_STATE_UNVERIFIED
                        reg_bad = json.loads(reg_p.read_text(encoding="utf-8"))
                        reg_bad["sources"][1]["conflict_status"] = " "
                        reg_p.write_text(json.dumps(reg_bad), encoding="utf-8")
                        with self.assertRaises(ValueError) as ctx_reg:
                            BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only", expected_sha256=sha_meta_idx)
                        self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx_reg.exception))

                    # 5. Tampered stored chunk body (even with empty or stale registry/hash) -> CHUNK_SHA256_TAMPERED
                    reg_p.write_text(json.dumps(reg_resolved), encoding="utf-8")
                    idx_p = kb / "index.json"
                    idx_d = json.loads(idx_p.read_text(encoding="utf-8"))
                    for ch in idx_d["chunks"]:
                        if ch["chunk_id"] == cid_meta:
                            ch["body"] = ch["body"] + "\nTAMPERED_LINE"
                    idx_p.write_text(json.dumps(idx_d), encoding="utf-8")
                    db_p = kb / "kb.sqlite"
                    if db_p.is_file():
                        conn = sqlite3.connect(str(db_p))
                        conn.execute("UPDATE chunks SET body = body || ? WHERE chunk_id = ?", ("\nTAMPERED_LINE", cid_meta))
                        conn.execute("UPDATE kb_meta SET value = ? WHERE key = 'index_json_sha256'", (C.sha256_file(idx_p),))
                        conn.commit()
                        conn.close()
                    with self.assertRaises(ValueError) as ctx_tamp:
                        BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only")
                    self.assertIn("CHUNK_SHA256_TAMPERED", str(ctx_tamp.exception))


if __name__ == "__main__":
    unittest.main()
