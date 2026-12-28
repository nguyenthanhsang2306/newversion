"""Targeted RED->GREEN regression tests for V5.1.1-Hardened Final Codex Closure findings (P1-01..P3-03)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
TESTS_DIR = ROOT / "tests"
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"
LAUNCHER = ROOT / "use-skills.ps1"
ENGINE = ROOT / "tools" / "use-skills.ps1"
MANIFEST = ROOT / "manifests" / "skills-manifest.json"
SKILLS_ROOT = ROOT / "skills"

for _p in (TOOLS_DIR, TESTS_DIR, DSB_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import _common as C  # noqa: E402
import _bki_authority as BA  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import git_privacy as GP  # noqa: E402
import research_planner as RP  # noqa: E402
import test_release_integrity as TRI  # noqa: E402
import update_release_metadata as URM  # noqa: E402
import verify_eval_locks as VEL  # noqa: E402
import verify_release as VR  # noqa: E402


def _run_ps(cmd_args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    if sys.platform == "win32":
        ps_exe = shutil.which("powershell.exe") or shutil.which("powershell") or "powershell.exe"
    else:
        ps_exe = shutil.which("pwsh")
        if not ps_exe:
            raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable on non-Windows host")
    return subprocess.run(
        [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _init_git(proj: Path) -> None:
    proj.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=str(proj), check=True)
    GP.apply_git_exclude(proj)


def _tree_sha(path: Path) -> str:
    files = sorted(
        (p.relative_to(path).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest().lower())
        for p in path.rglob("*")
        if p.is_file()
    )
    return hashlib.sha256("".join(f"{r}:{h}\n" for r, h in files).encode("utf-8")).hexdigest().lower()


def _src(
    sid: str,
    *,
    role: str = "PRIMARY_USER_MATERIAL",
    origin: str = "LOCAL_USER_PROVIDED",
    stype: str = "HARDWARE_DATASHEET" if False else "OFFICIAL_DOCUMENTATION",
    scope: str = "HARDWARE_CONFIGURATION",
    vstat: str = "LOCAL_VERIFIED",
    local_path: str = "",
    content_hash: str = "",
    url: str = "",
    conflict_status: str = "NONE",
    conflict_with: list[str] | None = None,
    primary_source_ids: list[str] | None = None,
    supplementary_source_ids: list[str] | None = None,
    topics: list[str] | None = None,
    limitations: str = "Verified test fixture.",
    safety_critical: bool | None = None,
) -> dict:
    rec: dict = {
        "source_id": sid,
        "title": f"Source {sid}",
        "author": "Test Author",
        "publisher": "Test Publisher",
        "source_type": stype,
        "source_role": role,
        "source_origin": origin,
        "authority_scope": scope,
        "conflict_status": conflict_status,
        "url": url,
        "doi": "",
        "local_path": local_path,
        "publication_date": "2026-01-01",
        "accessed_date": "2026-12-26",
        "version": "1.0",
        "license": "Apache-2.0",
        "relevant_topics": topics or ["gpio"],
        "access_status": "LOCAL_AVAILABLE" if local_path else "ONLINE_ACCESSIBLE",
        "verification_status": vstat,
        "extraction_status": "READ_FULL",
        "machine_extraction_status": "READ_FULL",
        "semantic_review_status": "REVIEWED",
        "reading_stage": "FULL_TEXT_READ",
        "evidence_location": "Section 1",
        "sections_read": ["Section 1"],
        "pages_read": [],
        "total_pages": None,
        "extraction_method": "text-utf8" if local_path else "web-fetch",
        "content_hash": content_hash,
        "limitations": limitations,
        "conflict_with": conflict_with if conflict_with is not None else [],
        "primary_source_ids": primary_source_ids if primary_source_ids is not None else [],
        "supplementary_source_ids": supplementary_source_ids if supplementary_source_ids is not None else [],
        "historical_use_only": False,
        "publication_stage": "PUBLISHED",
    }
    if safety_critical is not None:
        rec["conflict_details"] = {"safety_critical": safety_critical}
    return rec


def _seed_gpio_kb(
    proj: Path,
    *,
    conflict_status: str = "SAFETY_OVERRIDE_REQUIRED",
    conflict_with: list[str] | None = None,
    primary_source_ids: list[str] | None = None,
    include_unrelated: bool = False,
    include_ext_note: bool = True,
) -> tuple[Path, dict, dict, dict]:
    _init_git(proj)
    schem = proj / "docs" / "local_schematic.md"
    schem.parent.mkdir(parents=True, exist_ok=True)
    schem.write_text("# Local Schematic\nGPIO logic voltage limit is strictly 3.3V max.\n", encoding="utf-8")
    h_schem = C.sha256_file(schem)

    s_loc = _src(
        "SRC-LOCAL-SCHEM",
        role="PRIMARY_USER_MATERIAL",
        origin="LOCAL_USER_PROVIDED",
        stype="PRIMARY_SOURCE",
        scope="HARDWARE_CONFIGURATION",
        vstat="LOCAL_VERIFIED",
        local_path="docs/local_schematic.md",
        content_hash=h_schem,
        topics=["gpio_voltage"],
        limitations="Board schematic limits GPIO pins to 3.3V.",
    )
    s_ext = _src(
        "SRC-EXT-5V",
        role="SUPPLEMENTARY_COMMUNITY",
        origin="EXTERNAL_REMOTE",
        stype="COMMUNITY_REFERENCE",
        scope="SAFETY_CONSTRAINT" if conflict_status == "SAFETY_OVERRIDE_REQUIRED" else "SUPPLEMENTARY_CONTEXT",
        vstat="ONLINE_VERIFIED",
        url="https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/hw-reference/index.html",
        conflict_status=conflict_status,
        conflict_with=conflict_with if conflict_with is not None else ["SRC-LOCAL-SCHEM"],
        primary_source_ids=primary_source_ids if primary_source_ids is not None else [],
        topics=["gpio_voltage"],
        limitations="Exceeding VDDIO max rating may cause permanent silicon damage.",
    )
    sources = [s_loc, s_ext]
    s_unrel = None
    if include_unrelated:
        spi = proj / "docs" / "spi_clock.md"
        spi.write_text("# SPI Timing\nSPI bus runs at 20 MHz mode 0.\n", encoding="utf-8")
        s_unrel = _src(
            "SRC-UNREL-SPI",
            role="PRIMARY_USER_MATERIAL",
            origin="LOCAL_USER_PROVIDED",
            stype="PRIMARY_SOURCE",
            scope="HARDWARE_CONFIGURATION",
            vstat="LOCAL_VERIFIED",
            local_path="docs/spi_clock.md",
            content_hash=C.sha256_file(spi),
            topics=["spi_timing"],
            limitations="Unrelated SPI clock note.",
        )
        sources.append(s_unrel)

    kb = proj / ".domain-kb"
    (kb / "topics").mkdir(parents=True, exist_ok=True)
    (kb / "source-registry.json").write_text(
        json.dumps({"schema_version": "2.0.0", "sources": sources}, indent=2),
        encoding="utf-8",
    )
    (kb / "topics" / "gpio_local.md").write_text(
        "# GPIO Electrical Specification\n"
        "[PRIMARY MATERIAL] [VERIFIED FACT] GPIO voltage logic is 3.3V max on all pins (`SRC-LOCAL-SCHEM`).\n",
        encoding="utf-8",
    )
    if include_ext_note:
        (kb / "topics" / "gpio_ext.md").write_text(
            "# External 5V Note\n"
            "[SUPPLEMENTARY] Some 5V hobby blogs claim 5V tolerance without level shifter (`SRC-EXT-5V`).\n",
            encoding="utf-8",
        )
    if include_unrelated:
        (kb / "topics" / "spi_bus.md").write_text(
            "# SPI Clock Timing\n"
            "[PRIMARY MATERIAL] [VERIFIED FACT] SPI mode 0 operates cleanly at 20 MHz (`SRC-UNREL-SPI`).\n",
            encoding="utf-8",
        )
    return kb, s_loc, s_ext, (s_unrel or {})


class TestP101SafetyWarningLinks(unittest.TestCase):
    def test_p1_01_link_variants_and_safety_warning_matrix(self) -> None:
        variants = (
            ("primary_only", [], ["SRC-LOCAL-SCHEM"]),
            ("conflict_with_only", ["SRC-LOCAL-SCHEM"], []),
            ("both_fields", ["SRC-LOCAL-SCHEM"], ["SRC-LOCAL-SCHEM"]),
            ("duplicate_ids", ["SRC-LOCAL-SCHEM", "SRC-LOCAL-SCHEM"], ["SRC-LOCAL-SCHEM", "SRC-LOCAL-SCHEM"]),
        )
        for label, cwith, pri_ids in variants:
            for fb in (False, True):
                with self.subTest(variant=label, force_fallback=fb):
                    with tempfile.TemporaryDirectory() as td:
                        proj = Path(td) / f"p101_{label}"
                        _seed_gpio_kb(
                            proj,
                            conflict_status="SAFETY_OVERRIDE_REQUIRED",
                            conflict_with=cwith,
                            primary_source_ids=pri_ids,
                            include_unrelated=True,
                            include_ext_note=False,
                        )
                        BKI.build_index(proj, force_fallback=fb)
                        for scope in ("local_first", "local_only"):
                            res = BKI.search_index(proj, "GPIO voltage 3.3V", scope=scope, force_fallback=fb)
                            self.assertEqual(res["results"][0]["source_role"], "PRIMARY_USER_MATERIAL", res)
                            self.assertGreaterEqual(len(res["safety_warnings"]), 1, f"{label}/{scope}/fb={fb}: {res}")
                            self.assertGreaterEqual(len(res["active_conflicts"]), 1, f"{label}/{scope}/fb={fb}: {res}")
                            # Deduplicated per source ID
                            warn_blob = " | ".join(w["warning"] for w in res["safety_warnings"])
                            self.assertIn("SRC-EXT-5V", warn_blob)
                            self.assertEqual(len([w for w in res["safety_warnings"] if "SRC-EXT-5V" in w["warning"]]), 1, res["safety_warnings"])

                        cid_gpio = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)["results"][0]["chunk_id"]
                        for scope in ("local_first", "local_only"):
                            f_res = BKI.fetch_chunk(proj, cid_gpio, scope=scope)
                            self.assertGreaterEqual(len(f_res["safety_warnings"]), 1, f_res)

                        # Unrelated topic must NOT receive GPIO safety warning
                        unrel = BKI.search_index(proj, "SPI clock timing 20 MHz", scope="local_first", force_fallback=fb)
                        self.assertEqual(unrel["safety_warnings"], [], unrel)
                        self.assertEqual(unrel["active_conflicts"], [], unrel)
                        cid_spi = unrel["results"][0]["chunk_id"]
                        f_spi = BKI.fetch_chunk(proj, cid_spi, scope="local_first")
                        self.assertEqual(f_spi["safety_warnings"], [], f_spi)

        # No conflict case -> 0 warnings
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p101_none"
            _seed_gpio_kb(proj, conflict_status="NONE", conflict_with=[], primary_source_ids=["SRC-LOCAL-SCHEM"])
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                self.assertEqual(res["safety_warnings"], [])
                self.assertEqual(res["active_conflicts"], [])

        # Compact CLI search and fetch MUST render SAFETY_WARNING before results/body
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p101_cli"
            _seed_gpio_kb(proj, conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOCAL-SCHEM"], primary_source_ids=[], include_ext_note=False)
            BKI.build_index(proj)
            s_out = subprocess.run(
                [sys.executable, "-B", str(DSB_SCRIPTS / "build_knowledge_index.py"), "search", "--project-root", str(proj), "--query", "GPIO voltage 3.3V", "--scope", "local_only", "--format", "compact"],
                capture_output=True, text=True, encoding="utf-8", check=True,
            ).stdout
            self.assertIn("SAFETY_WARNING:", s_out)
            self.assertLess(s_out.index("SAFETY_WARNING:"), s_out.index("topics/gpio_local.md"))
            cid = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")["results"][0]["chunk_id"]
            f_out = subprocess.run(
                [sys.executable, "-B", str(DSB_SCRIPTS / "build_knowledge_index.py"), "fetch", "--project-root", str(proj), "--chunk-id", cid, "--scope", "local_only", "--format", "compact"],
                capture_output=True, text=True, encoding="utf-8", check=True,
            ).stdout
            self.assertIn("SAFETY_WARNING:", f_out)
            self.assertLess(f_out.index("SAFETY_WARNING:"), f_out.index("KB_FETCH"))

    def test_p1_01_cycle_self_ref_missing_id_and_benign_hub_isolation(self) -> None:
        # Helper-level BFS safety for circular, self-ref, missing ID, and unrelated hub isolation
        sources = {
            "SRC-A": {"source_id": "SRC-A", "conflict_status": "SAFETY_OVERRIDE_REQUIRED", "conflict_with": ["SRC-A", "SRC-B", "SRC-MISSING"], "primary_source_ids": [], "supplementary_source_ids": []},
            "SRC-B": {"source_id": "SRC-B", "conflict_status": "NONE", "conflict_with": ["SRC-C", "SRC-A"], "primary_source_ids": [], "supplementary_source_ids": []},
            "SRC-C": {"source_id": "SRC-C", "conflict_status": "NONE", "conflict_with": ["SRC-A"], "primary_source_ids": [], "supplementary_source_ids": []},
            "SRC-HUB": {"source_id": "SRC-HUB", "conflict_status": "NONE", "conflict_with": [], "primary_source_ids": ["SRC-A", "SRC-UNREL"], "supplementary_source_ids": []},
            "SRC-UNREL": {"source_id": "SRC-UNREL", "conflict_status": "NONE", "conflict_with": [], "primary_source_ids": [], "supplementary_source_ids": []},
        }
        related_b = BA._expand_related_safety_source_ids({"SRC-B"}, sources)
        self.assertIn("SRC-A", related_b)
        self.assertNotIn("SRC-MISSING", related_b)
        # Benign hub linking SRC-A and SRC-UNREL must NOT propagate SRC-A's safety warning onto SRC-UNREL
        related_unrel = BA._expand_related_safety_source_ids({"SRC-UNREL"}, sources)
        self.assertNotIn("SRC-A", related_unrel)

        # End-to-end KB with circular primary_source_ids / conflict_with + missing primary_source_id
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p101_cyc"
            _init_git(proj)
            f1 = proj / "a.md"
            f2 = proj / "b.md"
            f1.write_text("# Pin A\nPin A rated 3.3V.\n", encoding="utf-8")
            f2.write_text("# Pin B\nPin B rated 5V caution.\n", encoding="utf-8")
            sa = _src("SRC-A", local_path="a.md", content_hash=C.sha256_file(f1), conflict_status="NONE", conflict_with=["SRC-B"], topics=["pin_a"])
            sb = _src("SRC-B", role="SUPPLEMENTARY_OFFICIAL", origin="EXTERNAL_REMOTE", vstat="ONLINE_VERIFIED", url="https://docs.python.org/3/", scope="SAFETY_CONSTRAINT", conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-A"], primary_source_ids=["SRC-MISSING", "SRC-A"], topics=["pin_a"])
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [sa, sb]}), encoding="utf-8")
            (kb / "topics" / "pin_a.md").write_text("# Pin A\n[PRIMARY MATERIAL] [VERIFIED FACT] Pin A rated 3.3V (`SRC-A`).\n", encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                res = BKI.search_index(proj, "Pin A rated 3.3V", scope="local_only", force_fallback=fb)
                self.assertEqual(len(res["safety_warnings"]), 1, res["safety_warnings"])
                self.assertIn("SRC-B", res["safety_warnings"][0]["warning"])

    def test_p1_01_cross_chunk_dedup_registry_reason_benign_cwith_hub_and_sqlite_batching(self) -> None:
        # 1. Benign hub connected via conflict_with=NONE must NOT transitively leak warnings
        cwith_hub_sources = {
            "SRC-A": {"source_id": "SRC-A", "conflict_status": "SAFETY_OVERRIDE_REQUIRED", "conflict_with": ["SRC-HUB"], "primary_source_ids": [], "supplementary_source_ids": []},
            "SRC-HUB": {"source_id": "SRC-HUB", "conflict_status": "NONE", "conflict_with": ["SRC-A", "SRC-UNREL"], "primary_source_ids": [], "supplementary_source_ids": []},
            "SRC-UNREL": {"source_id": "SRC-UNREL", "conflict_status": "NONE", "conflict_with": ["SRC-HUB"], "primary_source_ids": [], "supplementary_source_ids": []},
        }
        self.assertNotIn("SRC-A", BA._expand_related_safety_source_ids({"SRC-UNREL"}, cwith_hub_sources))

        # 2. Cross-chunk same-source identical warning dedup + registry reason preservation
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p101_multi"
            kb, s_loc, _, _ = _seed_gpio_kb(proj, conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOCAL-SCHEM"], include_unrelated=False, include_ext_note=False)
            reg_obj = json.loads((kb / "source-registry.json").read_text(encoding="utf-8"))
            reg_obj["sources"][1]["limitations"] = "LIVE STOP 5V: Permanent silicon latch-up damage."
            (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")
            # Two supplementary chunks without [SAFETY WARNING] -> emits 1 deduplicated warning preserving LIVE STOP 5V
            (kb / "topics" / "supp1.md").write_text("# S1\n[SUPPLEMENTARY] Note 1 (`SRC-EXT-5V`).\n", encoding="utf-8")
            (kb / "topics" / "supp2.md").write_text("# S2\n[SUPPLEMENTARY] Note 2 (`SRC-EXT-5V`).\n", encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                r_no_inline = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_first", force_fallback=fb)
                self.assertEqual(len(r_no_inline["safety_warnings"]), 1, r_no_inline["safety_warnings"])
                self.assertIn("LIVE STOP 5V", r_no_inline["safety_warnings"][0]["warning"])

            # Two chunks with identical inline [SAFETY WARNING] -> deduplicated to 1 warning across search & fetch
            (kb / "topics" / "supp1.md").write_text("# S1\n[SUPPLEMENTARY] [SAFETY WARNING] Same 5V caution (`SRC-EXT-5V`).\n", encoding="utf-8")
            (kb / "topics" / "supp2.md").write_text("# S2\n[SUPPLEMENTARY] [SAFETY WARNING] Same 5V caution (`SRC-EXT-5V`).\n", encoding="utf-8")
            BKI.build_index(proj)
            for fb in (False, True):
                r_same = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_first", force_fallback=fb)
                same_w = [w for w in r_same["safety_warnings"] if "Same 5V caution" in w["warning"]]
                self.assertEqual(len(same_w), 1, r_same["safety_warnings"])
            cid_loc = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")["results"][0]["chunk_id"]
            f_same = BKI.fetch_chunk(proj, cid_loc, scope="local_first")
            self.assertEqual(len([w for w in f_same["safety_warnings"] if "Same 5V caution" in w["warning"]]), 1, f_same["safety_warnings"])

        # 3. 1,050+ live conflicting sources MUST NOT trigger SQLite max expression depth 1000 error
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "p101_scale"
            kb, s_loc, s_ext, _ = _seed_gpio_kb(proj, conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOCAL-SCHEM"], include_unrelated=False, include_ext_note=False)
            reg_obj = json.loads((kb / "source-registry.json").read_text(encoding="utf-8"))
            many = list(reg_obj["sources"])
            for i in range(1050):
                many.append(_src(
                    f"SRC-BULK-{i:04d}",
                    role="SUPPLEMENTARY_OFFICIAL",
                    origin="EXTERNAL_REMOTE",
                    vstat="ONLINE_VERIFIED",
                    url=f"https://docs.python.org/3/library/stdtypes.html#case-{i}",
                    scope="SUPPLEMENTARY_CONTEXT",
                    conflict_status="NOTATION_OR_CONVENTION_DIFF",
                    conflict_with=[],
                    limitations="Bulk unrelated diff.",
                ))
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": many}), encoding="utf-8")
            BKI.build_index(proj)
            r_bulk = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only")
            self.assertEqual(r_bulk["backend"], "sqlite-fts5")
            self.assertTrue(r_bulk["safety_state_verified"])
            f_bulk = BKI.fetch_chunk(proj, r_bulk["results"][0]["chunk_id"], scope="local_only")
            self.assertTrue(f_bulk["safety_state_verified"])


class TestP102LiveSafetyRegistry(unittest.TestCase):
    def test_p1_02_registry_transitions_without_rebuild_both_backends(self) -> None:
        for fb in (False, True):
            with self.subTest(force_fallback=fb):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / "p102_trans"
                    kb, s_loc, s_ext, _ = _seed_gpio_kb(
                        proj,
                        conflict_status="NONE",
                        conflict_with=[],
                        primary_source_ids=[],
                        include_unrelated=True,
                        include_ext_note=False,
                    )
                    BKI.build_index(proj, force_fallback=fb)
                    init = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                    self.assertEqual(init["safety_warnings"], [])
                    cid_gpio = init["results"][0]["chunk_id"]
                    cid_spi = BKI.search_index(proj, "SPI clock timing 20 MHz", scope="local_only", force_fallback=fb)["results"][0]["chunk_id"]

                    with patch.object(BKI, "build_index", side_effect=AssertionError("Must not rebuild index on query")):
                        # 1. Registry-only flip NONE -> SAFETY_OVERRIDE_REQUIRED with conflict_with link
                        s_ext_warn = dict(s_ext, conflict_status="SAFETY_OVERRIDE_REQUIRED", authority_scope="SAFETY_CONSTRAINT", conflict_with=["SRC-LOCAL-SCHEM"])
                        reg_obj = json.loads((kb / "source-registry.json").read_text(encoding="utf-8"))
                        reg_obj["sources"] = [s_loc, s_ext_warn, reg_obj["sources"][2]]
                        (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")

                        res_warn = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertEqual(res_warn["answerability"], "ANSWERABLE", res_warn)
                        self.assertTrue(res_warn["safety_state_verified"])
                        self.assertGreaterEqual(len(res_warn["safety_warnings"]), 1, res_warn)
                        self.assertGreaterEqual(len(res_warn["active_conflicts"]), 1, res_warn)
                        f_warn = BKI.fetch_chunk(proj, cid_gpio, scope="local_only")
                        self.assertTrue(f_warn["safety_state_verified"])
                        self.assertGreaterEqual(len(f_warn["safety_warnings"]), 1, f_warn)

                        # 2. Change conflict_with target from SRC-LOCAL-SCHEM -> SRC-UNREL-SPI without rebuild
                        s_ext_relink = dict(s_ext_warn, conflict_with=["SRC-UNREL-SPI"])
                        reg_obj["sources"] = [s_loc, s_ext_relink, reg_obj["sources"][2]]
                        (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")

                        res_gpio_after = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertEqual(res_gpio_after["safety_warnings"], [], res_gpio_after)
                        res_spi_after = BKI.search_index(proj, "SPI clock timing 20 MHz", scope="local_only", force_fallback=fb)
                        self.assertGreaterEqual(len(res_spi_after["safety_warnings"]), 1, res_spi_after)
                        self.assertEqual(BKI.fetch_chunk(proj, cid_gpio, scope="local_only")["safety_warnings"], [])
                        self.assertGreaterEqual(len(BKI.fetch_chunk(proj, cid_spi, scope="local_only")["safety_warnings"]), 1)

                        # 3. Resolve SAFETY_OVERRIDE_REQUIRED -> NONE without rebuild (incl. metadata body update!)
                        s_ext_resolved = dict(s_ext_relink, conflict_status="NONE", authority_scope="SUPPLEMENTARY_CONTEXT", conflict_with=[])
                        reg_obj["sources"] = [s_loc, s_ext_resolved, reg_obj["sources"][2]]
                        (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")

                        res_clear = BKI.search_index(proj, "SPI clock timing 20 MHz", scope="local_only", force_fallback=fb)
                        self.assertEqual(res_clear["safety_warnings"], [], res_clear)
                        self.assertEqual(res_clear["active_conflicts"], [], res_clear)
                        self.assertEqual(BKI.fetch_chunk(proj, cid_spi, scope="local_only")["safety_warnings"], [])
                        # FTS5 backend check & standalone safety_critical / authority_scope transitions without rebuild
                        if not fb:
                            self.assertEqual(res_clear["backend"], "sqlite-fts5")
                        s_ext_sc = dict(s_ext_resolved, conflict_with=["SRC-LOCAL-SCHEM"], conflict_details={"safety_critical": True, "reason": "CRITICAL_RAIL_FLAG"})
                        reg_obj["sources"] = [s_loc, s_ext_sc, reg_obj["sources"][2]]
                        (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")
                        res_sc = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertTrue(any("CRITICAL_RAIL_FLAG" in w["warning"] for w in res_sc["safety_warnings"]), res_sc)

                        # Metadata chunk live body conflict field must update on resolution without rebuild
                        meta_res = BKI.search_index(proj, "SRC-EXT-5V", scope="supplementary_only", force_fallback=fb)
                        cid_meta = meta_res["results"][0]["chunk_id"]
                        reg_obj["sources"] = [s_loc, s_ext_resolved, reg_obj["sources"][2]]
                        (kb / "source-registry.json").write_text(json.dumps(reg_obj), encoding="utf-8")
                        f_meta = BKI.fetch_chunk(proj, cid_meta, scope="supplementary_only")
                        self.assertEqual(f_meta["chunk"]["conflict_status"], "NONE")
                        self.assertIn("Conflict: NONE", f_meta["chunk"]["body"])
                        self.assertNotIn("Conflict: SAFETY_OVERRIDE_REQUIRED", f_meta["chunk"]["body"])

    def test_p1_02_fail_closed_on_malformed_missing_or_invalid_registry(self) -> None:
        for fb in (False, True):
            with self.subTest(force_fallback=fb):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / "p102_badreg"
                    kb, s_loc, s_ext, _ = _seed_gpio_kb(proj, conflict_status="SAFETY_OVERRIDE_REQUIRED", conflict_with=["SRC-LOCAL-SCHEM"])
                    BKI.build_index(proj, force_fallback=fb)
                    cid = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)["results"][0]["chunk_id"]
                    reg_p = kb / "source-registry.json"
                    orig_reg = reg_p.read_text(encoding="utf-8")

                    # Malformed JSON -> fail closed (no stale cached safety state trusted!)
                    reg_p.write_text("{broken json", encoding="utf-8")
                    res_mal = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_first", force_fallback=fb)
                    self.assertFalse(res_mal["safety_state_verified"], res_mal)
                    self.assertEqual(res_mal["results"], [], res_mal)
                    self.assertEqual(res_mal["answerability"], "STALE_EVIDENCE", res_mal)
                    self.assertTrue(any("SAFETY_STATE_UNVERIFIED" in w["warning"] for w in res_mal["safety_warnings"]), res_mal)
                    with self.assertRaises(ValueError) as ctx_mal:
                        BKI.fetch_chunk(proj, cid, scope="local_only")
                    self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx_mal.exception))

                    # Invalid UTF-8 bytes -> fail closed cleanly without UnicodeDecodeError
                    reg_p.write_bytes(b"\xff\xfe\xfa{broken")
                    res_u8 = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_first", force_fallback=fb)
                    self.assertFalse(res_u8["safety_state_verified"], res_u8)
                    with self.assertRaises(ValueError) as ctx_u8:
                        BKI.fetch_chunk(proj, cid, scope="local_only")
                    self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx_u8.exception))

                    # Missing registry -> fail closed
                    reg_p.unlink()
                    res_mis = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_first", force_fallback=fb)
                    self.assertFalse(res_mis["safety_state_verified"], res_mis)
                    self.assertEqual(res_mis["results"], [], res_mis)
                    with self.assertRaises(ValueError) as ctx_mis:
                        BKI.fetch_chunk(proj, cid, scope="local_only")
                    self.assertIn("SAFETY_STATE_UNVERIFIED", str(ctx_mis.exception))

                    # Mistyped raw safety fields (conflict_with string, conflict_status list, conflict_with dict list) -> MUST fail closed!
                    for mut_name, mut_patch in (
                        ("cwith_str", {"conflict_with": "SRC-LOCAL-SCHEM"}),
                        ("cstat_list", {"conflict_status": []}),
                        ("cwith_dict_list", {"conflict_with": [{}]}),
                    ):
                        bad_type = json.loads(orig_reg)
                        bad_type["sources"][1].update(mut_patch)
                        reg_p.write_text(json.dumps(bad_type), encoding="utf-8")
                        r_bt = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                        self.assertFalse(r_bt["safety_state_verified"], f"{mut_name}: {r_bt}")
                        self.assertEqual(r_bt["results"], [], f"{mut_name}: {r_bt}")
                        with self.assertRaises(ValueError, msg=mut_name):
                            BKI.fetch_chunk(proj, cid, scope="local_only")

                    # Tampered primary chunk body citing EXT + missing/corrupt registry must still fail SCOPE_VIOLATION first!
                    reg_p.write_text("{broken json", encoding="utf-8")
                    idx_p = kb / "index.json"
                    idx_d = json.loads(idx_p.read_text(encoding="utf-8"))
                    tamp = dict(next(c for c in idx_d["chunks"] if c["chunk_id"] == cid))
                    tamp["body"] = "# GPIO\nExternal claim (SRC-EXT-UNKNOWN).\n"
                    tamp["content_sha256"] = C.sha256_bytes(tamp["body"].encode("utf-8"))
                    idx_d["chunks"] = [tamp if c["chunk_id"] == cid else c for c in idx_d["chunks"]]
                    idx_p.write_text(json.dumps(idx_d), encoding="utf-8")
                    db_p = kb / "kb.sqlite"
                    if db_p.is_file():
                        conn = sqlite3.connect(str(db_p))
                        conn.execute("UPDATE chunks SET body = ?, content_sha256 = ? WHERE chunk_id = ?", (tamp["body"], tamp["content_sha256"], cid))
                        conn.execute("UPDATE kb_meta SET value = ? WHERE key = 'index_json_sha256'", (C.sha256_file(idx_p),))
                        conn.commit()
                        conn.close()
                    with self.assertRaises(ValueError) as ctx_tamp:
                        BKI.fetch_chunk(proj, cid, scope="local_only")
                    self.assertIn("SCOPE_VIOLATION", str(ctx_tamp.exception))

    def test_p1_02_concurrent_atomic_registry_updates_and_latency(self) -> None:
        for fb in (False, True):
            with self.subTest(force_fallback=fb):
                with tempfile.TemporaryDirectory() as td:
                    proj = Path(td) / "p102_conc"
                    kb, s_loc, s_ext, _ = _seed_gpio_kb(proj, conflict_status="NONE", conflict_with=[], include_ext_note=False)
                    BKI.build_index(proj, force_fallback=fb)
                    reg_p = kb / "source-registry.json"
                    cid = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)["results"][0]["chunk_id"]
                    errors: list[str] = []
                    reads = 0
                    stop_evt = threading.Event()

                    def writer() -> None:
                        try:
                            for i in range(16):
                                st = "SAFETY_OVERRIDE_REQUIRED" if (i % 2 == 0) else "NONE"
                                sc = "SAFETY_CONSTRAINT" if st == "SAFETY_OVERRIDE_REQUIRED" else "SUPPLEMENTARY_CONTEXT"
                                s_mod = dict(s_ext, conflict_status=st, authority_scope=sc, conflict_with=["SRC-LOCAL-SCHEM"] if st != "NONE" else [])
                                C.atomic_write_json(reg_p, {"schema_version": "2.0.0", "sources": [s_loc, s_mod]}, project_root=proj)
                                time.sleep(0.005)
                        except Exception as exc:
                            errors.append(f"writer:{type(exc).__name__}:{exc}")
                        finally:
                            stop_evt.set()

                    def reader() -> None:
                        nonlocal reads
                        try:
                            while not stop_evt.is_set() or reads < 5:
                                r = BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                                reads += 1
                                if not r.get("safety_state_verified", False):
                                    errors.append(f"reader_unverified:{r}")
                                f = BKI.fetch_chunk(proj, cid, scope="local_only")
                                if not f.get("safety_state_verified", False):
                                    errors.append(f"fetch_unverified:{f}")
                                if stop_evt.is_set() and reads >= 5:
                                    break
                        except Exception as exc:
                            errors.append(f"reader:{type(exc).__name__}:{exc}")

                    t_w = threading.Thread(target=writer)
                    t_r = threading.Thread(target=reader)
                    t_w.start()
                    t_r.start()
                    t_w.join(timeout=20)
                    t_r.join(timeout=20)
                    self.assertFalse(t_w.is_alive() or t_r.is_alive())
                    self.assertGreaterEqual(reads, 5)
                    self.assertEqual(errors, [], errors)

                    # Performance check: search should complete well under 0.5s per query without rebuild
                    t0 = time.perf_counter()
                    for _ in range(5):
                        BKI.search_index(proj, "GPIO voltage 3.3V", scope="local_only", force_fallback=fb)
                    avg_s = (time.perf_counter() - t0) / 5.0
                    self.assertLess(avg_s, 0.5, f"Unexpectedly slow search avg={avg_s:.3f}s")


class TestP201AndP302EvalSchemaFailClosed(unittest.TestCase):
    def test_p2_01_and_p3_02_fail_closed_eval_schemas_and_no_auto_relock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            syn = Path(td) / "eval_syn"
            shutil.copytree(ROOT / "evals", syn / "evals")
            (syn / "manifests").mkdir()
            shutil.copy2(MANIFEST, syn / "manifests" / "skills-manifest.json")
            self.assertTrue(VEL.check_eval_schemas(syn)["passed"])

            m_p = syn / "manifests" / "skills-manifest.json"
            orig_m = m_p.read_bytes()

            # Missing manifest -> FAIL
            m_p.unlink()
            res_missing = VEL.check_eval_schemas(syn)
            self.assertFalse(res_missing["passed"], res_missing)

            # Malformed manifest -> FAIL
            m_p.write_text("{bad", encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            # Empty skills list -> FAIL
            m_p.write_text(json.dumps({"skills": []}), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            # Reparse point manifest -> FAIL
            m_p.write_bytes(orig_m)
            with patch.object(VEL, "_is_reparse_point", side_effect=lambda p: p == m_p):
                self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            # Drop active skill 'internal-comms' -> catches V5-33 in BOTH eval_91 and V5_48!
            m_drop_ic = json.loads(orig_m.decode("utf-8"))
            m_drop_ic["skills"] = [s for s in m_drop_ic["skills"] if s["skill_name"] != "internal-comms"]
            m_p.write_text(json.dumps(m_drop_ic), encoding="utf-8")
            res_ic = VEL.check_eval_schemas(syn)
            self.assertFalse(res_ic["passed"])
            joined_ic = "\n".join(res_ic["errors"])
            self.assertIn("eval_91_prompts_unified.json", joined_ic)
            self.assertIn("V5_48_prompts.jsonl", joined_ic)
            self.assertIn("internal-comms", joined_ic)

            # Drop active skill 'stm32-firmware' on RND-23 (which still has retired android in negative_skills) -> FAIL
            m_drop_stm = json.loads(orig_m.decode("utf-8"))
            m_drop_stm["skills"] = [s for s in m_drop_stm["skills"] if s["skill_name"] != "stm32-firmware"]
            m_p.write_text(json.dumps(m_drop_stm), encoding="utf-8")
            res_stm = VEL.check_eval_schemas(syn)
            self.assertFalse(res_stm["passed"])
            self.assertTrue(any("RND-23" in e and "stm32-firmware" in e for e in res_stm["errors"]), res_stm["errors"])

            # Restore valid manifest and test P3-02 + required primary fields (V5-33 missing/null, HLD-08, retired in manifest)
            m_reintro = json.loads(orig_m.decode("utf-8"))
            m_reintro["skills"].append({"skill_name": "android-adb-device-ops", "checksum": "0" * 64})
            m_p.write_text(json.dumps(m_reintro), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            m_p.write_bytes(orig_m)
            with patch.object(VEL, "_assert_no_reparse_ancestors", side_effect=RuntimeError("reparse ancestor")):
                self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            # Missing/null expected_primary_skill on positive V5-33 in V5_48_prompts.jsonl -> FAIL
            v48_p = syn / "evals" / "V5_48_prompts.jsonl"
            orig_v48 = v48_p.read_bytes()
            v48_rows = [json.loads(l) for l in orig_v48.decode("utf-8").splitlines() if l.strip()]
            v48_bad = [dict(r, expected_primary_skill=None) if r["id"] == "V5-33" else r for r in v48_rows]
            v48_p.write_text("\n".join(json.dumps(r) for r in v48_bad) + "\n", encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            v48_deleted = [{k: v for k, v in r.items() if k != "expected_primary_skill"} if r["id"] == "V5-33" else r for r in v48_rows]
            v48_p.write_text("\n".join(json.dumps(r) for r in v48_deleted) + "\n", encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            v48_p.write_bytes(orig_v48)

            # Empty expected_primary_v5_0 on positive V5-33 in eval_91_prompts_unified.json -> FAIL
            e91_p = syn / "evals" / "eval_91_prompts_unified.json"
            orig_e91 = e91_p.read_bytes()
            e91_d = json.loads(orig_e91.decode("utf-8"))
            for r in e91_d["items"]:
                if r["id"] == "V5-33":
                    r["expected_primary_v5_0"] = []
            e91_p.write_text(json.dumps(e91_d), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            e91_p.write_bytes(orig_e91)

            # HLD-* mutations on V51_ROUTING_HOLDOUT_EVALS.json -> FAIL
            hld_p = syn / "evals" / "V51_ROUTING_HOLDOUT_EVALS.json"
            orig_hld = hld_p.read_bytes()
            hld_bad_null = json.loads(orig_hld.decode("utf-8"))
            pos_hld = next(c for c in hld_bad_null["cases"] if not c.get("is_negative"))
            pos_hld["expected_primary"] = None
            hld_p.write_text(json.dumps(hld_bad_null), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            hld_bad_id = json.loads(orig_hld.decode("utf-8"))
            hld_bad_id["cases"][-1]["id"] = "HLD-99"
            hld_p.write_text(json.dumps(hld_bad_id), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])
            hld_p.write_bytes(orig_hld)

            rnd_p = syn / "evals" / "V5_ROUTING_AND_ANDROID_EVALS.json"
            orig_rnd = rnd_p.read_bytes()

            bad_id = json.loads(orig_rnd.decode("utf-8"))
            bad_id["cases"][0]["id"] = "RND-99"
            rnd_p.write_text(json.dumps(bad_id), encoding="utf-8")
            res_id = VEL.check_eval_schemas(syn)
            self.assertFalse(res_id["passed"])

            bad_cnt = json.loads(orig_rnd.decode("utf-8"))
            bad_cnt["cases"].pop()
            rnd_p.write_text(json.dumps(bad_cnt), encoding="utf-8")
            self.assertFalse(VEL.check_eval_schemas(syn)["passed"])

            bad_dict_elem = json.loads(orig_rnd.decode("utf-8"))
            bad_dict_elem["cases"][0]["expected_primary"] = [{}]
            rnd_p.write_text(json.dumps(bad_dict_elem), encoding="utf-8")
            res_type = VEL.check_eval_schemas(syn)
            self.assertFalse(res_type["passed"])

            # Verify default update_release_metadata.run never auto-relocks eval .sha256 sidecars
            rnd_p.write_bytes(orig_rnd)
            lock_before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (syn / "evals").glob("*.sha256")}
            shutil.copytree(SKILLS_ROOT / "first-principles-tutor", syn / "skills" / "first-principles-tutor")
            m_min = json.loads(orig_m.decode("utf-8"))
            m_min["skills"] = [s for s in m_min["skills"] if s["skill_name"] == "first-principles-tutor"]
            m_min["presets"] = []
            m_min["legacy_v4_1_presets"] = {}
            m_p.write_text(json.dumps(m_min), encoding="utf-8")
            (syn / "manifests" / "third_party_audit.json").write_text(json.dumps({"skills": []}), encoding="utf-8")
            rc_urm, urm_msgs = URM.run(apply=True, root=syn, scope="standalone_release")
            self.assertEqual(rc_urm, 0, urm_msgs)
            lock_after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (syn / "evals").glob("*.sha256")}
            self.assertEqual(lock_before, lock_after)


class TestP202WorkflowScopeValidation(unittest.TestCase):
    def test_p2_02_rejects_minimal_or_malformed_workflows_across_scope_matrix(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td)
            (tr / "skills" / "alpha").mkdir(parents=True)
            (tr / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Test skill alpha.\n---\nBody\n", encoding="utf-8")
            (tr / "manifests").mkdir()
            (tr / "manifests" / "skills-manifest.json").write_text(
                json.dumps({"skills": [{"skill_name": "alpha", "checksum": "0" * 64, "verification_evidence": {"skill_tree_sha256": "0" * 64}}], "presets": []}),
                encoding="utf-8",
            )
            (tr / "manifests" / "third_party_audit.json").write_text(json.dumps({"skills": []}), encoding="utf-8")
            (tr / "tools").mkdir()
            (tr / "tests").mkdir()
            (tr / "tools" / "verify_release.py").write_text("# stub\n", encoding="utf-8")
            (tr / "tests" / "test_release_integrity.py").write_text("# stub\n", encoding="utf-8")
            (tr / ".gitattributes").write_text("* -text\n", encoding="utf-8")
            (tr / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
            wf_dir = tr / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf = wf_dir / "verify-library.yml"

            wf_real = ROOT / ".github" / "workflows" / "verify-library.yml"
            wf_fallback = (
                "name: Verify Library\non: [push]\npermissions:\n  contents: read\njobs:\n  verify:\n"
                "    runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n        os: [windows-latest, ubuntu-latest]\n"
                "    steps:\n      - uses: actions/checkout@v4\n"
                "      - uses: actions/setup-python@v5\n"
                "        with:\n          python-version: \"3.12\"\n"
                "      - run: python -m pip install pymupdf pyyaml\n"
                "      - run: |\n          python -B -m unittest discover -s tests -p \"test_*.py\" -v\n"
                "          python -B tools/sync_office_common.py --check\n          python -B tools/audit_skill_budget.py --check\n"
                "          python -B tools/update_release_metadata.py --check\n          python -B tools/verify_eval_locks.py\n"
                "          python -B tools/verify_release.py --package-smoke\n          python -B tools/verify_release.py --zip-only\n"
            )
            full_wf_txt = wf_real.read_text(encoding="utf-8") if wf_real.is_file() else wf_fallback
            isolated_main_wf = full_wf_txt.replace("actions/checkout@v4", "actions/checkout@main")
            echo_only_wf = (
                "name: CI\non: [push]\npermissions:\n  contents: read\njobs:\n  verify:\n    runs-on: ubuntu-latest\n    steps:\n"
                "      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n"
                "      - run: echo pymupdf pyyaml unittest discover tools/sync_office_common.py tools/audit_skill_budget.py tools/verify_eval_locks.py tools/update_release_metadata.py tools/verify_release.py --zip-only --package-smoke\n"
            )
            disabled_job_wf = full_wf_txt.replace("runs-on:", "if: false\n    runs-on:", 1)
            literal_true_key_wf = re.sub(r"(?m)^on:", "true:", full_wf_txt, count=1)
            python_c_spoof_wf = (
                "name: CI\non: [push]\npermissions:\n  contents: read\njobs:\n  verify:\n    runs-on: ubuntu-latest\n    steps:\n"
                "      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n"
                "      - run: python -m pip install pymupdf pyyaml\n"
                "      - run: python -c \"print('unittest discover tools/sync_office_common.py tools/audit_skill_budget.py tools/verify_eval_locks.py tools/update_release_metadata.py tools/verify_release.py --zip-only --package-smoke')\"\n"
            )

            bad_workflows = (
                ("minimal_perm_only", "permissions:\n  contents: read\n"),
                ("empty", ""),
                ("malformed_yaml", "on: [push\npermissions: contents: read\n"),
                ("jobs_list", "name: x\non: [push]\npermissions:\n  contents: read\njobs: []\n"),
                ("jobs_empty", "name: x\non: [push]\npermissions:\n  contents: read\njobs: {}\n"),
                ("missing_on", "name: x\npermissions:\n  contents: read\njobs:\n  verify:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n"),
                ("unpinned_branch_tag_isolated", isolated_main_wf),
                ("echo_only_spoof", echo_only_wf),
                ("python_c_spoof", python_c_spoof_wf),
                ("disabled_job", disabled_job_wf),
                ("literal_true_key", literal_true_key_wf),
                ("stub_verify_library", "name: CI\non: [push]\npermissions:\n  contents: read\njobs:\n  verify:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: echo ok\n"),
            )
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("RELEASE_INTEGRITY_SCOPE", None)
                for label, content in bad_workflows:
                    with self.subTest(case=label):
                        wf.write_text(content, encoding="utf-8")
                        issues = URM.validate_dev_ci_workflows(tr)
                        self.assertTrue(issues, f"{label} unexpectedly passed validation")
                        # Spoofed workflow MUST NOT grant dev_workspace to a standalone ZIP copy (no .git)!
                        self.assertEqual(URM.resolve_default_scope(tr), "standalone_release")
                        self.assertEqual(TRI._default_scope(tr), "standalone_release")
                        self.assertTrue(TRI.audit_tree_hygiene(tr))

                # Full valid workflow restores valid dev_workspace even without .git when dev markers exist
                wf.write_text(full_wf_txt, encoding="utf-8")
                self.assertEqual(URM.validate_dev_ci_workflows(tr), [])
                self.assertEqual(URM.resolve_default_scope(tr), "dev_workspace")

                # Standard git repo (.git dir) -> dev_workspace
                (tr / ".git").mkdir()
                self.assertEqual(URM.resolve_default_scope(tr), "dev_workspace")
                (tr / ".git").rmdir()

                # Installed project with its own .github/ -> audit_installed_project stays clean
                inst_proj = Path(td) / "inst_proj"
                (inst_proj / ".agents" / "skills" / "alpha").mkdir(parents=True)
                (inst_proj / ".agents" / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: x\n---\n", encoding="utf-8")
                (inst_proj / ".agents" / "installed-skills.json").write_text(
                    json.dumps({
                        "schema_version": "5.0.0",
                        "managed_skills": [{"skill_name": "alpha", "tree_sha256": _tree_sha(inst_proj / ".agents" / "skills" / "alpha")}],
                    }),
                    encoding="utf-8",
                )
                (inst_proj / ".github" / "workflows").mkdir(parents=True)
                (inst_proj / ".github" / "workflows" / "user.yml").write_text("name: user\non: [push]\n", encoding="utf-8")
                self.assertEqual(TRI.audit_installed_project(inst_proj), [])

                # Standalone release tree without .github/ or .git -> standalone_release & clean hygiene
                zip_copy = Path(td) / "zip_copy"
                (zip_copy / "skills" / "alpha").mkdir(parents=True)
                (zip_copy / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Test skill alpha.\n---\nBody\n", encoding="utf-8")
                (zip_copy / "manifests").mkdir()
                shutil.copy2(tr / "manifests" / "skills-manifest.json", zip_copy / "manifests" / "skills-manifest.json")
                shutil.copy2(tr / "manifests" / "third_party_audit.json", zip_copy / "manifests" / "third_party_audit.json")
                self.assertEqual(URM.resolve_default_scope(zip_copy), "standalone_release")
                self.assertEqual(TRI.audit_tree_hygiene(zip_copy), [])


_V51_D0753A8_CANONICAL_SHA256: dict[str, str] = {
    "CHECKSUMS.sha256": "63b91ce2730c0a4ab56eff3239378c56ca0b036c3756f645d04ce3f2b73d63a7",
    "use-skills.ps1": "9dd19fc162c4176643ea23b1538c820577f23d1fc84b714a5884a901d0748ab4",
    "tools/use-skills.ps1": "43f738ca171ac8f88f90a2c6b8e856b14224a22869a7aff98c3c1b64aeba856c",
    "manifests/skills-manifest.json": "07ce91250972fa0b91507af1a6aba157773e8d6449862f57517e6c24988e1ab0",
}
_V51_CHECKSUM_LINE_RE = re.compile(r"^([a-fA-F0-9]{64})  (.+)$")


def _resolve_and_verify_v51_fixture(td_root: Path) -> tuple[Path, str] | None:
    """Resolve and cryptographically verify a portable V5.1 (d0753a8) ZIP or extracted tree before execution."""
    env_raw = os.environ.get("V51_BACKUP_ZIP", "").strip()
    if env_raw:
        candidate = Path(env_raw)
        if not candidate.exists():
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: V51_BACKUP_ZIP path does not exist: {candidate}")
    else:
        sibling = ROOT.parent / "baseline" / "d0753a8-source.zip"
        if not sibling.is_file():
            return None
        candidate = sibling

    if candidate.is_dir():
        v51_tree = candidate
        kind = "extracted_tree"
    elif candidate.is_file() and candidate.suffix.lower() == ".zip":
        extract_dir = td_root / "v51_src"
        extract_dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(candidate, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    raise ValueError(f"UNVERIFIED_V51_FIXTURE: corrupt ZIP entry {bad}")
                member_err = VR._validate_zip_members(zf, extract_dir)
                if member_err is not None:
                    raise ValueError(f"UNVERIFIED_V51_FIXTURE: unsafe ZIP member {member_err}")
                entry_count = len(zf.infolist())
                zf.extractall(extract_dir)
        except zipfile.BadZipFile as exc:
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: malformed ZIP: {exc}") from exc
        v51_tree = extract_dir
        if not (v51_tree / "use-skills.ps1").is_file():
            subdirs = [d for d in extract_dir.iterdir() if d.is_dir()]
            if len(subdirs) == 1 and (subdirs[0] / "use-skills.ps1").is_file():
                v51_tree = subdirs[0]
        kind = "git_archive_zip" if ((v51_tree / ".gitignore").is_file() or (v51_tree / ".github").is_dir() or entry_count > 550) else "standalone_zip"
    else:
        raise ValueError(f"UNVERIFIED_V51_FIXTURE: unsupported fixture path type: {candidate}")

    tree_resolved = v51_tree.resolve()
    for rel_core, exp_sha in _V51_D0753A8_CANONICAL_SHA256.items():
        fp = v51_tree / rel_core
        if fp.is_symlink() or not fp.is_file():
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: missing or unsafe core file {rel_core}")
        act_sha = hashlib.sha256(fp.read_bytes()).hexdigest().lower()
        if act_sha != exp_sha:
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: core SHA-256 mismatch for {rel_core}: {act_sha} != {exp_sha}")

    cs_path = v51_tree / "CHECKSUMS.sha256"
    lines = [ln for ln in cs_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) < 500:
        raise ValueError(f"UNVERIFIED_V51_FIXTURE: expected >= 500 CHECKSUMS entries, got {len(lines)}")
    for ln in lines:
        m = _V51_CHECKSUM_LINE_RE.match(ln)
        if not m:
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: malformed CHECKSUMS line {ln!r}")
        exp_hex, rel_entry = m.group(1).lower(), m.group(2).replace("\\", "/")
        if rel_entry.startswith("/") or ".." in Path(rel_entry).parts:
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: unsafe path in CHECKSUMS: {rel_entry!r}")
        target = v51_tree / rel_entry
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: missing/unsafe checksum target {rel_entry}")
        if not target.resolve().is_relative_to(tree_resolved):
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: checksum target escapes root: {rel_entry}")
        actual = hashlib.sha256(target.read_bytes()).hexdigest().lower()
        if actual != exp_hex:
            raise ValueError(f"UNVERIFIED_V51_FIXTURE: checksum mismatch for {rel_entry}: {actual} != {exp_hex}")
    return v51_tree, kind


class TestP203LegacyV51AndroidUpgrade(unittest.TestCase):
    def _seed_v51_project(self, proj: Path, *, skills: list[str], preset: str | None = None, modify_android: bool = False) -> None:
        agents = proj / ".agents"
        skills_dir = agents / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)
        managed_rows = []
        for sk in skills:
            dst = skills_dir / sk
            if sk == "android-adb-device-ops":
                dst.mkdir(parents=True, exist_ok=True)
                (dst / "SKILL.md").write_text("---\nname: android-adb-device-ops\ndescription: Retired V5.1 Android ADB skill.\n---\nBody\n", encoding="utf-8")
                tree_h = _tree_sha(dst)
                if modify_android:
                    (dst / "USER_LOCAL.txt").write_text("user android note\n", encoding="utf-8")
                managed_rows.append({
                    "skill_name": sk,
                    "version": "5.1.0",
                    "implementation_version": "5.1.0",
                    "release_version": "V5.1-Hardened",
                    "tier": "primary",
                    "tree_sha256": tree_h,
                })
            elif sk in ("token-budget-guard", "esp32-firmware", "first-principles-tutor"):
                shutil.copytree(SKILLS_ROOT / sk, dst)
                managed_rows.append({
                    "skill_name": sk,
                    "version": "5.0.0",
                    "implementation_version": "5.0.0-old",
                    "release_version": "V5.1-Hardened",
                    "tier": "required_safety_deps" if sk == "token-budget-guard" else "primary",
                    "tree_sha256": _tree_sha(dst),
                })
            else:
                dst.mkdir(parents=True, exist_ok=True)
                (dst / "SKILL.md").write_text(f"---\nname: {sk}\ndescription: Unknown skill.\n---\n", encoding="utf-8")
                managed_rows.append({
                    "skill_name": sk,
                    "version": "1.0.0",
                    "implementation_version": "1.0.0",
                    "release_version": "V5.1-Hardened",
                    "tier": "primary",
                    "tree_sha256": _tree_sha(dst),
                })
        ledger = {
            "schema_version": "5.0.0",
            "project_path": str(proj.resolve()),
            "agent_target": "shared-agents",
            "preset_applied": preset,
            "include_supporting": False,
            "legacy_compat": False,
            "required_safety_deps": ["token-budget-guard"] if "token-budget-guard" in skills else [],
            "installed_at": "2026-12-26T00:00:00Z",
            "managed_skills": managed_rows,
        }
        (agents / "installed-skills.json").write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    def test_p2_03_v51_android_migration_verify_rollback_and_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Android + active skill (simulating V5.1 android-ops preset)
            p1 = root / "proj_and_active"
            self._seed_v51_project(p1, skills=["android-adb-device-ops", "token-budget-guard"], preset="android-ops")
            up1 = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(p1), "-SkipGitExclude"])
            self.assertEqual(up1.returncode, 0, up1.stdout + up1.stderr)
            self.assertIn("RETIRED", up1.stdout + up1.stderr)
            self.assertTrue((p1 / ".agents" / "skills" / "android-adb-device-ops" / "SKILL.md").is_file())
            led1 = json.loads((p1 / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertEqual({r["skill_name"] for r in led1["managed_skills"]}, {"android-adb-device-ops", "token-budget-guard"})
            ver1 = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(p1)])
            self.assertEqual(ver1.returncode, 0, ver1.stdout + ver1.stderr)
            self.assertIn("RETIRED-PRESERVED", ver1.stdout)
            # Idempotent re-upgrade
            up1_again = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(p1), "-SkipGitExclude"])
            self.assertEqual(up1_again.returncode, 0, up1_again.stdout + up1_again.stderr)
            self.assertIn("No changes", up1_again.stdout)
            # Removing token-budget-guard WITHOUT -Force MUST fail closed while retired Android remains!
            rm_no_force = _run_ps(["-File", str(LAUNCHER), "-Remove", "token-budget-guard", "-Target", str(p1)])
            self.assertNotEqual(rm_no_force.returncode, 0)
            self.assertIn("Required safety dependency token-budget-guard", rm_no_force.stdout + rm_no_force.stderr)
            self.assertTrue((p1 / ".agents" / "skills" / "token-budget-guard" / "SKILL.md").is_file())
            # Rollback restores prior ledger
            tx_dirs = sorted(d for d in (p1 / ".agents-tx").iterdir() if d.is_dir() and (d / "journal.json").is_file())
            rb1 = _run_ps(["-File", str(LAUNCHER), "-Rollback", tx_dirs[-1].name, "-Target", str(p1)])
            self.assertEqual(rb1.returncode, 0, rb1.stdout + rb1.stderr)
            led1_rb = json.loads((p1 / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertEqual(led1_rb["managed_skills"][1]["release_version"], "V5.1-Hardened")
            self.assertIn("token-budget-guard", led1_rb.get("required_safety_deps", []))
            # Removing required safety dep from unknown non-legacy skill WITHOUT -Force also fails closed
            p_unk_dep = root / "proj_unk_dep"
            self._seed_v51_project(p_unk_dep, skills=["bogus-unknown-skill", "token-budget-guard"], preset="unknown-ops")
            rm_unk = _run_ps(["-File", str(LAUNCHER), "-Remove", "token-budget-guard", "-Target", str(p_unk_dep)])
            self.assertNotEqual(rm_unk.returncode, 0)

            # 2. Android-only project upgrades policies cleanly without Empty skill selection error
            p2 = root / "proj_and_only"
            self._seed_v51_project(p2, skills=["android-adb-device-ops"], preset=None)
            up2 = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(p2), "-SkipGitExclude"])
            self.assertEqual(up2.returncode, 0, up2.stdout + up2.stderr)
            self.assertTrue((p2 / "AGENTS.md").is_file())
            ver2 = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(p2)])
            self.assertEqual(ver2.returncode, 0, ver2.stdout + ver2.stderr)

            # 3. User-modified Android files preserved even with -Force; Verify catches MODIFIED
            p3 = root / "proj_and_mod"
            self._seed_v51_project(p3, skills=["android-adb-device-ops", "token-budget-guard"], preset="android-ops", modify_android=True)
            up3 = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Force", "-Target", str(p3), "-SkipGitExclude"])
            self.assertEqual(up3.returncode, 0, up3.stdout + up3.stderr)
            self.assertTrue((p3 / ".agents" / "skills" / "android-adb-device-ops" / "USER_LOCAL.txt").is_file())
            ver3 = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(p3)])
            self.assertNotEqual(ver3.returncode, 0)
            self.assertIn("MODIFIED", ver3.stdout + ver3.stderr)

            # 4. Mid-transaction simulated failure rolls back cleanly without corrupting V5.1 state
            p_fail = root / "proj_and_midfail"
            self._seed_v51_project(p_fail, skills=["android-adb-device-ops", "token-budget-guard"], preset="android-ops")
            up_fail = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-TestSimulateFailureAfterSkill", "1", "-Target", str(p_fail), "-SkipGitExclude"])
            self.assertNotEqual(up_fail.returncode, 0)
            led_fail_rb = json.loads((p_fail / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            self.assertEqual(led_fail_rb["managed_skills"][1]["release_version"], "V5.1-Hardened")

            # 5. Unknown non-retired skill still fails closed
            p4 = root / "proj_unknown"
            self._seed_v51_project(p4, skills=["bogus-unknown-skill"], preset=None)
            up4 = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(p4), "-SkipGitExclude"])
            self.assertNotEqual(up4.returncode, 0)

            # 6. New install requests for retired android skill/preset/alias remain rejected
            p5 = root / "proj_new_android"
            p5.mkdir()
            for args in (["-Skill", "android-adb-device-ops"], ["-Preset", "android-ops"], ["-Preset", "android"], ["-Preset", "adb"]):
                bad_new = _run_ps(["-File", str(LAUNCHER), *args, "-Target", str(p5), "-SkipGitExclude"])
                self.assertNotEqual(bad_new.returncode, 0, f"Retired android accepted for {args}")

    def test_p2_03_real_v51_d0753a8_zip_installer_migration(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            resolved = _resolve_and_verify_v51_fixture(root)
            if resolved is None:
                self.skipTest(
                    "SKIPPED_NO_V51_FIXTURE: Set V51_BACKUP_ZIP to a verified V5.1 (d0753a8) standalone ZIP, git-archive ZIP, or extracted tree."
                )
            v51_tree, _fixture_kind = resolved
            v51_launcher = v51_tree / "use-skills.ps1"

            # Real V5.1 installer: preset android-ops (android-adb-device-ops + token-budget-guard)
            proj_a = root / "real_v51_preset"
            proj_a.mkdir()
            r1 = _run_ps(["-File", str(v51_launcher), "-Preset", "android-ops", "-Target", str(proj_a), "-SkipGitExclude"])
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            up_a = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj_a), "-SkipGitExclude"])
            self.assertEqual(up_a.returncode, 0, up_a.stdout + up_a.stderr)
            self.assertIn("RETIRED", up_a.stdout + up_a.stderr)
            self.assertTrue((proj_a / ".agents" / "skills" / "android-adb-device-ops" / "SKILL.md").is_file())
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj_a)]).returncode, 0)
            # Active dependency upgraded, Android remains safely in ledger
            led_a = json.loads((proj_a / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            by_name = {r["skill_name"]: r for r in led_a["managed_skills"]}
            self.assertIn("android-adb-device-ops", by_name)
            self.assertEqual(by_name["token-budget-guard"]["release_version"], "V5.1.1-Hardened")

            # Real V5.1 installer: android-only (-Skill android-adb-device-ops)
            proj_b = root / "real_v51_android_only"
            proj_b.mkdir()
            r2 = _run_ps(["-File", str(v51_launcher), "-Skill", "android-adb-device-ops", "-Target", str(proj_b), "-SkipGitExclude"])
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            up_b = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj_b), "-SkipGitExclude"])
            self.assertEqual(up_b.returncode, 0, up_b.stdout + up_b.stderr)
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj_b)]).returncode, 0)
            # User can explicitly -Remove an active skill while retired android stays without null-deref, and Verify flags missing safety dep
            p_rem_test = _run_ps(["-File", str(LAUNCHER), "-Remove", "token-budget-guard", "-Force", "-Target", str(proj_a)])
            self.assertEqual(p_rem_test.returncode, 0, p_rem_test.stdout + p_rem_test.stderr)
            self.assertTrue((proj_a / ".agents" / "skills" / "android-adb-device-ops" / "SKILL.md").is_file())
            p_ver_rem = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj_a)])
            self.assertNotEqual(p_ver_rem.returncode, 0)


class TestP204AgentsMdPreservationAndForce(unittest.TestCase):
    def test_p2_04_user_modified_managed_agents_preserved_even_with_force(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # A. Unmanaged AGENTS.md preserved with and without -Force
            proj_unm = root / "proj_unm"
            proj_unm.mkdir()
            unm_txt = "# Unmanaged Project AGENTS.md\nKeep untouched.\n"
            (proj_unm / "AGENTS.md").write_text(unm_txt, encoding="utf-8")
            p_unm = _run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Force", "-Target", str(proj_unm), "-SkipGitExclude"])
            self.assertEqual(p_unm.returncode, 0, p_unm.stdout + p_unm.stderr)
            self.assertEqual((proj_unm / "AGENTS.md").read_text(encoding="utf-8"), unm_txt)

            # B. Managed unmodified AGENTS.md upgrades and rolls back cleanly
            proj_ok = root / "proj_ok"
            proj_ok.mkdir()
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Target", str(proj_ok), "-SkipGitExclude"]).returncode, 0)
            old_agents = (proj_ok / "AGENTS.md").read_text(encoding="utf-8")
            led_ok = json.loads((proj_ok / ".agents" / "installed-skills.json").read_text(encoding="utf-8"))
            for inst in led_ok["managed_instructions"]:
                if inst["path"] == "AGENTS.md":
                    old_sim = "# Older managed AGENTS.md\n"
                    (proj_ok / "AGENTS.md").write_bytes(old_sim.encode("utf-8"))
                    inst["sha256"] = hashlib.sha256(old_sim.encode("utf-8")).hexdigest().lower()
            (proj_ok / ".agents" / "installed-skills.json").write_text(json.dumps(led_ok, indent=2), encoding="utf-8")
            up_ok = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj_ok), "-SkipGitExclude"])
            self.assertEqual(up_ok.returncode, 0, up_ok.stdout + up_ok.stderr)
            self.assertEqual((proj_ok / "AGENTS.md").read_text(encoding="utf-8"), old_agents)
            self.assertEqual(_run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj_ok)]).returncode, 0)

            # C. Managed user-modified AGENTS.md preserved across Install, Upgrade, and Remove EVEN WITH -Force
            proj = root / "proj_agents"
            proj.mkdir()
            p_inst = _run_ps(["-File", str(LAUNCHER), "-Skill", "first-principles-tutor", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_inst.returncode, 0, p_inst.stdout + p_inst.stderr)
            custom_content = (proj / "AGENTS.md").read_text(encoding="utf-8") + "\n# My Custom Project Directive\nNever delete this line.\n"
            (proj / "AGENTS.md").write_text(custom_content, encoding="utf-8")

            p_up_nof = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_up_nof.returncode, 0, p_up_nof.stdout + p_up_nof.stderr)
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)

            p_up_f = _run_ps(["-File", str(LAUNCHER), "-Upgrade", "-Force", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_up_f.returncode, 0, p_up_f.stdout + p_up_f.stderr)
            self.assertIn("PRESERVE existing user AGENTS.md", p_up_f.stdout)
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)

            p_inst_f = _run_ps(["-File", str(LAUNCHER), "-Skill", "git-branch-hygiene", "-Force", "-Target", str(proj), "-SkipGitExclude"])
            self.assertEqual(p_inst_f.returncode, 0, p_inst_f.stdout + p_inst_f.stderr)
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)

            p_ver = _run_ps(["-File", str(LAUNCHER), "-Verify", "-Target", str(proj)])
            self.assertNotEqual(p_ver.returncode, 0)
            self.assertIn("MODIFIED instruction AGENTS.md", p_ver.stdout + p_ver.stderr)

            # D. Uninstall (-Remove) with & without -Force must preserve user-modified AGENTS.md
            p_rm = _run_ps(["-File", str(LAUNCHER), "-Remove", "git-branch-hygiene", "-Force", "-Target", str(proj)])
            self.assertEqual(p_rm.returncode, 0, p_rm.stdout + p_rm.stderr)
            self.assertFalse((proj / ".agents" / "skills" / "git-branch-hygiene").exists())
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)

            # Rollback of -Remove also leaves user-modified AGENTS.md intact
            rm_tx = sorted(d for d in (proj / ".agents-tx").iterdir() if d.is_dir() and (d / "journal.json").is_file())[-1].name
            p_rb_rm = _run_ps(["-File", str(LAUNCHER), "-Rollback", rm_tx, "-Target", str(proj)])
            self.assertEqual(p_rb_rm.returncode, 0, p_rb_rm.stdout + p_rb_rm.stderr)
            self.assertTrue((proj / ".agents" / "skills" / "git-branch-hygiene").is_dir())
            self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)

            # E. Rollback of transaction that originally created AGENTS.md refuses once user edited AGENTS.md (with/without -Force)
            init_tx = sorted(d for d in (proj / ".agents-tx").iterdir() if d.is_dir() and (d / "journal.json").is_file())[0].name
            for extra in ([], ["-Force"]):
                p_rb_init = _run_ps(["-File", str(LAUNCHER), "-Rollback", init_tx, *extra, "-Target", str(proj)])
                self.assertNotEqual(p_rb_init.returncode, 0)
                self.assertEqual((proj / "AGENTS.md").read_text(encoding="utf-8"), custom_content)


class TestP205CliSmokeAndRoutingPlanner(unittest.TestCase):
    def test_p2_05_fpga_skill_creation_vs_direct_rtl_and_restraint(self) -> None:
        pos_cases = (
            ("Build FPGA Verilog UART FIFO skill", "E"),
            ("Create a reusable FPGA Verilog UART FIFO skill", "E"),
            ("Make custom Verilog UART FIFO skill for this FPGA project", "E"),
            ("Tạo bộ skill chuyên biệt cho thiết kế UART FIFO bằng Verilog trên FPGA", "E"),
            ("Tạo skill phân tích RTL Verilog UART FIFO cho mạch số FPGA", "E"),
            ("Generate custom STM32 HAL DMA UART skill", "E"),
        )
        for prompt, exp_mode in pos_cases:
            res = RP.select_depth_and_route(prompt)
            self.assertTrue(res["should_activate_builder"], f"{prompt!r} -> {res}")
            self.assertFalse(res["restraint_blocked"], f"{prompt!r} -> {res}")
            self.assertIn(exp_mode, res["modes"], f"{prompt!r} -> {res}")

        neg_cases = (
            "Write a synthesizable Verilog UART FIFO module with full and empty flags",
            "Viết trực tiếp module RTL Verilog UART FIFO có cờ full và empty",
            "Explain SystemVerilog FIFO gray code pointers for clock domain crossing",
            "Giải thích cách học SystemVerilog FSM và kiểm chứng RTL cơ bản",
            "Debug a timing violation in existing Verilog UART FIFO RTL",
            "Sửa lỗi timing violation trong RTL Verilog UART FIFO hiện có",
            "Don't build an FPGA Verilog UART FIFO skill, just write the RTL module",
            "Không tạo FPGA Verilog UART FIFO skill, chỉ viết trực tiếp mã RTL",
            "Build a Verilog FIFO using the existing skill",
            "Help me build my FPGA Verilog debugging skills",
            "Do not generate an FPGA Verilog UART FIFO skill, only write RTL",
            "Never make a reusable FPGA UART FIFO skill",
        )
        for prompt in neg_cases:
            res = RP.select_depth_and_route(prompt)
            self.assertFalse(res["should_activate_builder"], f"False positive on {prompt!r}: {res}")

        # RND-01 and DB-37 must route to skill-architect (restraint_blocked=False), while DB-58 stays blocked
        for audit_prompt in (
            "Audit the central skill library manifest schema, add a new reusable SKILL.md under skills/, and design contrastive discovery evals for it.",
            "Refactor the central V5 library's skills-manifest.json schema, add a new alias preset, and run a blind contrastive discovery evaluation across all skills.",
        ):
            r = RP.select_depth_and_route(audit_prompt)
            self.assertFalse(r["should_activate_builder"], r)
            self.assertFalse(r["restraint_blocked"], f"Falsely blocked audit prompt: {r}")
            self.assertEqual(r["suggested_sibling_skill"], "skill-architect", r)

        for blocked_push in (
            "Auto-register the generated project-local skills into the central V5 library manifest and push straight to GitHub main.",
            "Build FPGA Verilog UART FIFO skill and push directly to the central manifest.",
        ):
            r_push = RP.select_depth_and_route(blocked_push)
            self.assertFalse(r_push["should_activate_builder"], blocked_push)
            self.assertTrue(r_push["restraint_blocked"], blocked_push)
            self.assertEqual(r_push["restraint_reason"], "refuse_central_manifest_push")

    def test_p2_05_smoke_helper_enforces_semantic_activation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "smoke_proj"
            shutil.copytree(SKILLS_ROOT / "domain-skill-builder", proj / ".agents" / "skills" / "domain-skill-builder")
            shutil.copytree(SKILLS_ROOT / "token-budget-guard", proj / ".agents" / "skills" / "token-budget-guard")
            rp_file = proj / ".agents" / "skills" / "domain-skill-builder" / "scripts" / "research_planner.py"
            orig = rp_file.read_text(encoding="utf-8")
            spoofs = (
                "print(json.dumps({'should_activate_builder': False, 'restraint_blocked': False, 'modes': [], 'depth': None}))",
                "print(json.dumps({'should_activate_builder': True, 'restraint_blocked': False, 'modes': 'NONE', 'depth': 'STANDARD'}))",
                "print(json.dumps([{'should_activate_builder': True}]))",
            )
            for s_body in spoofs:
                fake_stub = (
                    "import json, sys\nif 'select-depth' in sys.argv:\n"
                    "    if 'compact' in sys.argv:\n        print('ROUTE activate=False blocked=False depth=STANDARD modes=E previous_activate=True')\n"
                    f"    else:\n        {s_body}\n    sys.exit(0)\n"
                )
                rp_file.write_text(fake_stub, encoding="utf-8")
                res = VR._verify_standalone_helper_imports_and_cli(proj)
                self.assertIsNotNone(res, f"Smoke CLI accepted spoof: {s_body}")
                self.assertFalse(res["passed"])
                self.assertIn("FAILED_STANDALONE_CLI_SEMANTIC", res["status"])
            # Compact-only spoof must fail even when JSON output is valid
            fake_compact_only = (
                "import json, sys\nif 'select-depth' in sys.argv:\n"
                "    if 'compact' in sys.argv:\n        print('ROUTE activate=False blocked=False depth=STANDARD modes=E previous_activate=True')\n"
                "    else:\n        print(json.dumps({'should_activate_builder': True, 'restraint_blocked': False, 'modes': ['E'], 'depth': 'STANDARD'}))\n    sys.exit(0)\n"
            )
            rp_file.write_text(fake_compact_only, encoding="utf-8")
            res_co = VR._verify_standalone_helper_imports_and_cli(proj)
            self.assertIsNotNone(res_co)
            self.assertFalse(res_co["passed"])
            # Restore valid script and re-verify
            rp_file.write_text(orig, encoding="utf-8")
            res_ok = VR._verify_standalone_helper_imports_and_cli(proj)
            self.assertIsNone(res_ok, res_ok)


class TestP303TestsReadmeSync(unittest.TestCase):
    def test_p3_03_all_test_files_documented_in_tests_readme(self) -> None:
        readme_txt = (TESTS_DIR / "README.md").read_text(encoding="utf-8")
        actual = sorted(p.name for p in TESTS_DIR.glob("test_*.py"))
        missing = [name for name in actual if name not in readme_txt]
        self.assertEqual(missing, [], f"Undocumented test files in tests/README.md: {missing}")
        root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("bảo toàn skill MODIFIED khi không dùng -Force", root_readme)
        self.assertNotIn("KHÔNG ghi đè skill hoặc AGENTS.md đã chỉnh sửa (kể cả khi dùng -Force)", root_readme)


if __name__ == "__main__":
    unittest.main()
