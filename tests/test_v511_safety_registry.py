"""Dedicated Group A (P1) regression matrix for fail-closed live safety registry."""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_v511_closure_remediation import BKI, C, DSB_SCRIPTS, _init_git, _seed_gpio_kb, _src  # noqa: E402


class TestV511SafetyRegistryMatrix(unittest.TestCase):
    def test_safety_links_must_resolve_without_losing_valid_siblings(self) -> None:
        for fb in (False, True):
            with self.subTest(fallback=fb), tempfile.TemporaryDirectory() as td:
                proj = Path(td) / "board"
                kb, local, ext, _ = _seed_gpio_kb(
                    proj, conflict_with=[], primary_source_ids=["SRC-LOCAL-SCHEM"], include_ext_note=False
                )
                BKI.build_index(proj, force_fallback=fb)
                reg = kb / "source-registry.json"

                def search():
                    return BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)

                def replace_source(**fields):
                    data = {"schema_version": "2.0.0", "sources": [local, {**ext, **fields}]}
                    reg.write_text(json.dumps(data), encoding="utf-8")

                first = search()
                cid = first["results"][0]["chunk_id"]
                self.assertEqual(len(first["safety_warnings"]), 1)
                for field in ("primary_source_ids", "supplementary_source_ids"):
                    for bad in ("SRC-MISSING", "SRC-EXT-5V"):
                        with self.subTest(field=field, target=bad):
                            replace_source(**{"primary_source_ids": [], field: [bad]})
                            result = search()
                            self.assertFalse(result["safety_state_verified"])
                            self.assertEqual(result["results"], [])
                            with self.assertRaisesRegex(ValueError, "SAFETY_STATE_UNVERIFIED"):
                                BKI.fetch_chunk(proj, cid, scope="local_only")

                for changes in (
                    {"primary_source_ids": ["SRC-LOCAL-SCHEM", "SRC-MISSING"]},
                    {"primary_source_ids": [], "conflict_with": ["SRC-LOCAL-SCHEM"]},
                    {"conflict_status": "NONE", "authority_scope": "SUPPLEMENTARY_CONTEXT", "safety_critical": True},
                    {"conflict_status": "NONE", "safety_critical": False, "conflict_details": {"safety_critical": True}},
                    {},
                ):
                    with self.subTest(recovery=changes):
                        replace_source(**changes)
                        for result in (search(), BKI.fetch_chunk(proj, cid, scope="local_only")):
                            self.assertTrue(result["safety_state_verified"])
                            self.assertEqual(len(result["safety_warnings"]), 1)
                            self.assertIn("SRC-EXT-5V", result["safety_warnings"][0]["warning"])

    def test_group_a_raw_invalid_fields_fail_closed_and_recover_both_backends(self) -> None:
        raw_mutations = (
            ("cwith_null", {"conflict_with": None}),
            ("cwith_blank_item", {"conflict_with": [" "]}),
            ("cwith_tab_newline_item", {"conflict_with": ["\t\n"]}),
            ("cwith_null_item", {"conflict_with": [None]}),
            ("cwith_obj_item", {"conflict_with": [{}]}),
            ("cwith_int", {"conflict_with": 123}),
            ("cwith_bool", {"conflict_with": True}),
            ("cwith_bad_id_syntax", {"conflict_with": ["bad id!"]}),
            ("cstatus_null", {"conflict_status": None}),
            ("cstatus_empty", {"conflict_status": ""}),
            ("cstatus_blank", {"conflict_status": " "}),
            ("cstatus_tab_nl", {"conflict_status": "\t\n"}),
            ("cstatus_int", {"conflict_status": 42}),
            ("cstatus_bool", {"conflict_status": False}),
            ("pri_ids_null", {"primary_source_ids": None}),
            ("pri_ids_blank_item", {"primary_source_ids": [" "]}),
            ("pri_ids_bad_id", {"primary_source_ids": ["invalid id"]}),
            ("sup_ids_null", {"supplementary_source_ids": None}),
            ("sup_ids_obj_item", {"supplementary_source_ids": [{}]}),
            ("scope_null", {"authority_scope": None}),
            ("scope_blank", {"authority_scope": " \t\n"}),
            ("role_null", {"source_role": None}),
            ("role_blank", {"source_role": ""}),
            ("origin_null", {"source_origin": None}),
            ("origin_bool", {"source_origin": True}),
            ("cdetails_null", {"conflict_details": None}),
            ("cdetails_list", {"conflict_details": []}),
            ("safety_crit_int", {"conflict_details": {"safety_critical": 1}}),
            ("safety_crit_str", {"conflict_details": {"safety_critical": "true"}}),
            ("self_ref_conflict", {"conflict_with": ["SRC-EXT-5V"]}),
            ("unknown_cwith_id", {"conflict_with": ["SRC-DOES-NOT-EXIST"]}),
        )
        for fb in (False, True):
            with self.subTest(force_fallback=fb):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / "ga_raw"
                    kb, s_loc, s_ext, _ = _seed_gpio_kb(
                        proj,
                        conflict_status="SAFETY_OVERRIDE_REQUIRED",
                        conflict_with=["SRC-LOCAL-SCHEM"],
                        primary_source_ids=[],
                        include_ext_note=False,
                    )
                    BKI.build_index(proj, force_fallback=fb)
                    reg_p = kb / "source-registry.json"
                    orig_reg = json.loads(reg_p.read_text(encoding="utf-8"))
                    cid = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)["results"][0]["chunk_id"]
                    mid = BKI.search_index(proj, "SRC-EXT-5V", scope="supplementary_only", force_fallback=fb)["results"][0]["chunk_id"]

                    with patch.object(BKI, "build_index", side_effect=AssertionError("Must not rebuild on query")):
                        for label, patch_fields in raw_mutations:
                            bad_reg = json.loads(json.dumps(orig_reg))
                            bad_reg["sources"][1].update(patch_fields)
                            reg_p.write_text(json.dumps(bad_reg), encoding="utf-8")

                            for scope in ("local_first", "local_only", "supplementary_only"):
                                q = "SRC-EXT-5V" if scope == "supplementary_only" else "GPIO voltage 3.3V"
                                sr = BKI.search_index(proj, q, scope=scope, force_fallback=fb)
                                self.assertFalse(sr["safety_state_verified"], f"{label}/{scope}: {sr}")
                                self.assertEqual(sr["results"], [], f"{label}/{scope}: {sr}")
                                self.assertTrue(
                                    any("SAFETY_STATE_UNVERIFIED" in w["warning"] for w in sr["safety_warnings"]),
                                    f"{label}/{scope}: {sr}",
                                )

                            target_cid = mid if label.startswith("safety_crit") else cid
                            with self.assertRaises(ValueError, msg=f"{label} fetch did not fail closed") as ctx:
                                BKI.fetch_chunk(proj, target_cid, scope="supplementary_only" if target_cid == mid else "local_only")
                            self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx.exception))

                        # Restore valid conflicting registry -> recovers immediately without rebuild
                        reg_p.write_text(json.dumps(orig_reg), encoding="utf-8")
                        rec = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertTrue(rec["safety_state_verified"], rec)
                        self.assertEqual(rec["answerability"], "ANSWERABLE", rec)
                        self.assertEqual(len(rec["safety_warnings"]), 1, rec["safety_warnings"])
                        self.assertIn("SRC-EXT-5V", rec["safety_warnings"][0]["warning"])
                        f_rec = BKI.fetch_chunk(proj, cid, scope="local_only")
                        self.assertTrue(f_rec["safety_state_verified"])
                        self.assertEqual(len(f_rec["safety_warnings"]), 1)

                        # Legitimate NONE resolution -> clean verified state, 0 false warnings
                        resolved_reg = json.loads(json.dumps(orig_reg))
                        resolved_reg["sources"][1].update(
                            conflict_status="NONE",
                            authority_scope="SUPPLEMENTARY_CONTEXT",
                            conflict_with=[],
                            primary_source_ids=[],
                        )
                        reg_p.write_text(json.dumps(resolved_reg), encoding="utf-8")
                        clr = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertTrue(clr["safety_state_verified"])
                        self.assertEqual(clr["safety_warnings"], [])
                        self.assertEqual(BKI.fetch_chunk(proj, cid, scope="local_only")["safety_warnings"], [])

    def test_group_a_legacy_optional_fields_valid_variants_and_error_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "ga_legacy"
            _init_git(proj)
            doc = proj / "docs" / "pin.md"
            doc.parent.mkdir(parents=True)
            doc.write_text("# Pin\nPin limit 3.3V.\n", encoding="utf-8")
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            # Legacy v1.0.0 schema omitting optional v2 safety/link/detail/review fields
            s1 = {
                "source_id": "SRC-01",
                "title": "Pin Spec",
                "author": "Lab",
                "publisher": "Lab",
                "source_type": "PRIMARY_SOURCE",
                "url": "",
                "doi": "",
                "publication_date": "2025-01-01",
                "accessed_date": "2026-01-01",
                "version": "1.0",
                "license": "MIT",
                "evidence_location": "Sec 1",
                "limitations": "Legacy v1 fixture.",
                "access_status": "LOCAL_AVAILABLE",
                "verification_status": "LOCAL_VERIFIED",
                "extraction_status": "READ_FULL",
                "local_path": "docs/pin.md",
                "content_hash": C.sha256_file(doc),
                "relevant_topics": ["pin"],
            }
            (kb / "source-registry.json").write_text(
                json.dumps({"schema_version": "1.0.0", "sources": [s1]}, indent=2),
                encoding="utf-8",
            )
            (kb / "topics" / "pin.md").write_text(
                "# Pin\n[PRIMARY MATERIAL] [VERIFIED FACT] Pin limit 3.3V (`SRC-01`).\n",
                encoding="utf-8",
            )
            BKI.build_index(proj)
            for fb in (False, True):
                r = BKI.search_index(proj, "Pin limit 3.3V", scope="local_only", force_fallback=fb)
                self.assertTrue(r["safety_state_verified"], r)
                self.assertEqual(r["answerability"], "ANSWERABLE", r)
                self.assertEqual(r["safety_warnings"], [])

        # Missing/corrupt registry + cross-scope fetch must still raise SCOPE_VIOLATION first, and indexed source drift must raise STALE_SOURCE_DRIFT
        with tempfile.TemporaryDirectory() as td:
            proj2 = Path(td) / "ga_prec"
            kb, s_loc, s_ext, _ = _seed_gpio_kb(proj2, conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOCAL-SCHEM"])
            BKI.build_index(proj2)
            cid_loc = BKI.search_index(proj2, "GPIO voltage 3.3V", scope="local_only")["results"][0]["chunk_id"]
            cid_sup = BKI.search_index(proj2, "SRC-EXT-5V", scope="supplementary_only")["results"][0]["chunk_id"]
            reg_p = kb / "source-registry.json"
            orig_reg = json.loads(reg_p.read_text(encoding="utf-8"))

            # Missing registry + supplementary chunk fetched with local_only -> SCOPE_VIOLATION first
            reg_p.unlink()
            with self.assertRaises(ValueError) as ctx_scope:
                BKI.fetch_chunk(proj2, cid_sup, scope="local_only")
            self.assertIn("SCOPE_VIOLATION", str(ctx_scope.exception))

            # Invalid UTF-8 bytes -> SAFETY_STATE_UNVERIFIED
            reg_p.write_bytes(b"\xff\xfe\xfd")
            with self.assertRaises(ValueError) as ctx_utf:
                BKI.fetch_chunk(proj2, cid_loc, scope="local_only")
            self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx_utf.exception))

            # Valid registry, but indexed local file modified -> STALE_SOURCE_DRIFT
            reg_p.write_text(json.dumps(orig_reg), encoding="utf-8")
            (proj2 / "docs" / "local_schematic.md").write_text("# Altered\nChanged limit to 1.8V.\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx_drift:
                BKI.fetch_chunk(proj2, cid_loc, scope="local_only")
            self.assertIn("STALE_SOURCE_DRIFT", str(ctx_drift.exception))

    def test_group_a_1050_sources_concurrent_atomic_updates_and_latency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "ga_scale"
            kb, s_loc, s_ext, _ = _seed_gpio_kb(
                proj,
                conflict_status="SAFETY_OVERRIDE_REQUIRED",
                conflict_with=["SRC-LOCAL-SCHEM"],
                include_ext_note=False,
            )
            sources = [s_loc, s_ext] + [
                _src(
                    f"SRC-M-{i:04d}",
                    role="SUPPLEMENTARY_OFFICIAL",
                    origin="EXTERNAL_REMOTE",
                    vstat="ONLINE_VERIFIED",
                    url=f"https://docs.python.org/3/library/stdtypes.html#case-{i}",
                    scope="SUPPLEMENTARY_CONTEXT",
                    conflict_status="NOTATION_OR_CONVENTION_DIFF",
                    conflict_with=[],
                    limitations="Bulk unrelated diff.",
                )
                for i in range(1050)
            ]
            reg_p = kb / "source-registry.json"
            reg_p.write_text(json.dumps({"schema_version": "2.0.0", "sources": sources}), encoding="utf-8")
            t_b0 = time.perf_counter()
            BKI.build_index(proj)
            build_s = time.perf_counter() - t_b0
            cid = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")["results"][0]["chunk_id"]

            errors: list[str] = []
            stop_evt = threading.Event()
            reads = 0

            def writer() -> None:
                try:
                    for idx in range(10):
                        st = "NONE" if idx % 2 else "SAFETY_OVERRIDE_REQUIRED"
                        sc = "SUPPLEMENTARY_CONTEXT" if st == "NONE" else "SAFETY_CONSTRAINT"
                        cw = [] if st == "NONE" else ["SRC-LOCAL-SCHEM"]
                        updated = [s_loc, dict(s_ext, conflict_status=st, authority_scope=sc, conflict_with=cw), *sources[2:]]
                        C.atomic_write_json(reg_p, {"schema_version": "2.0.0", "sources": updated}, project_root=proj)
                        time.sleep(0.005)
                except Exception as exc:
                    errors.append(f"writer:{exc}")
                finally:
                    stop_evt.set()

            def reader() -> None:
                nonlocal reads
                try:
                    while not stop_evt.is_set() or reads < 4:
                        res = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")
                        reads += 1
                        if not res.get("safety_state_verified"):
                            errors.append(f"search_unverified:{res}")
                        f = BKI.fetch_chunk(proj, cid, scope="local_only")
                        if not f.get("safety_state_verified"):
                            errors.append(f"fetch_unverified:{f}")
                        if stop_evt.is_set() and reads >= 4:
                            break
                except Exception as exc:
                    errors.append(f"reader:{exc}")

            tw, tr = threading.Thread(target=writer), threading.Thread(target=reader)
            tw.start()
            tr.start()
            tw.join(timeout=20)
            tr.join(timeout=20)
            self.assertEqual(errors, [])

            with patch.object(BKI, "build_index", side_effect=AssertionError("Must not rebuild on query")):
                t0 = time.perf_counter()
                for _ in range(4):
                    r = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")
                    self.assertTrue(r["safety_state_verified"])
                avg_search_s = (time.perf_counter() - t0) / 4.0
                self.assertLess(avg_search_s, max(3.5, build_s * 0.75), f"avg={avg_search_s:.3f}s build={build_s:.3f}s")


if __name__ == "__main__":
    unittest.main()
