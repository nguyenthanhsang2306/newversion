"""Phase 2 evidence verification, citation audit, retrieval expansion, and cache invalidation tests (<30 KB)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DSB_SCRIPTS = ROOT / "skills" / "domain-skill-builder" / "scripts"
CITE_SCRIPTS = ROOT / "skills" / "citation-verification" / "scripts"

for _p in (DSB_SCRIPTS, CITE_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import _bki_query_expand as BQE  # noqa: E402
import _common as C  # noqa: E402
import _evidence as EV  # noqa: E402
import build_knowledge_index as BKI  # noqa: E402
import verify_citations as VC  # noqa: E402


class TestV52EvidenceAndCitationAudit(unittest.TestCase):
    def test_13_plus_hallucination_and_restraint_scenarios(self) -> None:
        # 1. Missing answer
        r1 = EV.audit_claim_against_evidence(
            claim_id="C01", claim_text="Maximum I2C pull-up resistor for Fast Mode Plus is 1.2 kOhm.",
            source_id="SRC-01", source_text="GPIO pins on Bank A support 3.3V CMOS logic levels and internal 45k pull-up.",
        )
        self.assertEqual(r1["verification_status"], "INSUFFICIENT_EVIDENCE")

        # 2. Wrong page bounds
        r2 = EV.audit_claim_against_evidence(
            claim_id="C02", claim_text="Ohm law V=IR", source_id="SRC-02",
            metadata={"total_pages": 8, "claimed_page": 14},
        )
        self.assertEqual(r2["verification_status"], "INSUFFICIENT_EVIDENCE")

        # 3. Missing section locator
        r3 = EV.audit_claim_against_evidence(
            claim_id="C03", claim_text="Dropout probability p=0.15", source_id="SRC-03",
            metadata={"available_sections": ["Introduction", "Method"], "claimed_locator": "Section 9"},
        )
        self.assertEqual(r3["verification_status"], "INSUFFICIENT_EVIDENCE")

        # 4. Unsupported numeric value & unit mismatch (ms vs ms, uA vs mA, MHz vs kHz)
        r4 = EV.audit_claim_against_evidence(
            claim_id="C04", claim_text="End-to-end latency was 4.2 ms.", source_id="SRC-04",
            source_text="Measured end-to-end latency on device was 18.4 ms.",
        )
        self.assertEqual(r4["verification_status"], "CONTRADICTED")

        r5 = EV.audit_claim_against_evidence(
            claim_id="C05", claim_text="Deep sleep current is 850 mA.", source_id="SRC-05",
            source_text="Deep sleep current measured at 850 uA.",
        )
        self.assertEqual(r5["verification_status"], "CONTRADICTED")

        # 5. Conflicting docs / safety hazard / negative STA slack
        r6 = EV.audit_claim_against_evidence(
            claim_id="C06", claim_text="5V tolerant without level shifter", source_id="SRC-06",
            metadata={"safety_critical": True, "primary_text": "Board schematic: 3.3V max.", "external_text": "Blog: 5V ok"},
        )
        self.assertEqual(r6["verification_status"], "CONTRADICTED")

        # 6. OCR unreadable
        r7 = EV.audit_claim_against_evidence(
            claim_id="C07", claim_text="Safe charge current is 1A", source_id="SRC-07",
            metadata={"extraction_status": "OCR_REQUIRED", "safety_critical": True},
        )
        self.assertEqual(r7["verification_status"], "SOURCE_UNAVAILABLE")

        # 7. Scope overclaim detected purely from text cues
        r8 = EV.audit_claim_against_evidence(
            claim_id="C08", claim_text="Method X outperforms SOTA across all benchmarks with statistical significance.",
            source_id="SRC-08", source_text="On CIFAR-10 seed 0, accuracy improved from 82.1% to 84.5%.",
        )
        self.assertEqual(r8["verification_status"], "PARTIALLY_SUPPORTED")

        # 8. Missing schematic -> symbolic pin gate
        r9 = EV.audit_claim_against_evidence(
            claim_id="C09", claim_text="Wire SD_CLK to GPIO39.", source_id="SRC-09",
            metadata={"schematic_present": False, "require_symbolic_pins": True},
        )
        self.assertEqual(r9["verification_status"], "INSUFFICIENT_EVIDENCE")

        # 9. Board revision mismatch
        r10 = EV.audit_claim_against_evidence(
            claim_id="C10", claim_text="UART1 on PA9/PA10", source_id="SRC-10",
            metadata={"target_rev": "rev C", "doc_rev": "rev A"},
        )
        self.assertEqual(r10["verification_status"], "CONTRADICTED")

        # 10. Missing sample size / n=1 statistical claim
        r11 = EV.audit_claim_against_evidence(
            claim_id="C11", claim_text="Statistically significant std reduction observed.", source_id="SRC-11",
            metadata={"n_runs": 1},
        )
        self.assertEqual(r11["verification_status"], "INSUFFICIENT_EVIDENCE")

        # 11. Exact quote mismatch
        r12 = EV.audit_claim_against_evidence(
            claim_id="C12", claim_text="Zero forgetting across 20 tasks", source_id="SRC-12",
            source_text="Section 4: Average forgetting decreased to 4.1% across 10 tasks.",
            metadata={"quote": "Zero forgetting was observed across 20 tasks"},
        )
        self.assertEqual(r12["verification_status"], "CONTRADICTED")

        # 12. Valid physical derivation (T = 20 ns -> f = 50 MHz)
        r13 = EV.audit_claim_against_evidence(
            claim_id="C13", claim_text="Clock frequency is 50 MHz.", source_id="SRC-13",
            source_text="Clock period T = 20 ns.",
        )
        self.assertEqual(r13["verification_status"], "DERIVED")
        self.assertFalse(r13["semantic_entailment_verified"])

        # 13. Secondary citation misattribution
        r14 = EV.audit_claim_against_evidence(
            claim_id="C14", claim_text="Smith (2024) introduced LoRA.", source_id="SRC-14",
            source_text="Following Hu et al. (2021), we apply LoRA adapters.",
        )
        self.assertEqual(r14["verification_status"], "PARTIALLY_SUPPORTED")

        # 14. Supported exact never marks semantic_entailment_verified=True automatically
        r15 = EV.audit_claim_against_evidence(
            claim_id="C15", claim_text="The asynchronous FIFO uses 4-bit Gray-coded pointers across clock domains.",
            source_id="SRC-15", locator="Section 2",
            source_text="Section 2: The asynchronous FIFO uses 4-bit Gray-coded pointers across clock domains.",
        )
        self.assertEqual(r15["verification_status"], "SUPPORTED")
        self.assertFalse(r15["semantic_entailment_verified"])

        # 15. Sub-microsecond tolerance (10 ns vs 500 ns) & reverse f->T derivation
        r16 = EV.audit_claim_against_evidence(
            claim_id="C16", claim_text="Setup time is 500 ns.", source_id="SRC-16",
            source_text="Setup time is 10 ns.",
        )
        self.assertEqual(r16["verification_status"], "CONTRADICTED")
        r17 = EV.audit_claim_against_evidence(
            claim_id="C17", claim_text="Period T is 20 ns.", source_id="SRC-17",
            source_text="Clock frequency f = 50 MHz.",
        )
        self.assertEqual(r17["verification_status"], "DERIVED")

        # 16. Agreeing external_text on safety_critical must NOT false-positive CONTRADICTED
        r18 = EV.audit_claim_against_evidence(
            claim_id="C18", claim_text="GPIO logic level is 3.3V max requiring level shifter.", source_id="SRC-18",
            source_text="GPIO logic level is 3.3V max; requires level shifter.",
            metadata={"safety_critical": True, "primary_text": "GPIO logic level is 3.3V max; requires level shifter.", "external_text": "Vendor FAQ: 3.3V max; requires level shifter."},
        )
        self.assertEqual(r18["verification_status"], "SUPPORTED")

    def test_citation_verification_structural_vs_entailment(self) -> None:
        bib = (
            "@inproceedings{good2024,\n"
            "  author = {Ada Lovelace},\n"
            "  title = {Deterministic Verification},\n"
            "  booktitle = {ICLR},\n"
            "  year = {2024},\n"
            "  doi = {10.1145/1234567.8901234}\n"
            "}\n"
            "@article{good2024,\n"
            "  author = {Placeholder Author},\n"
            "  title = {Fake Paper},\n"
            "  year = {2099},\n"
            "  doi = {10.1000/fake.999999},\n"
            "  url = {https://example.org/paper}\n"
            "}\n"
        )
        rep = VC.audit_bibtex_text(bib)
        self.assertFalse(rep["all_structural_ok"])
        self.assertEqual(rep["duplicate_keys"], ["good2024"])
        r0, r1 = rep["results"]
        self.assertEqual(r0["structural_status"], "STRUCTURAL_VERIFIED")
        self.assertEqual(r0["entailment_status"], "SEMANTIC_ENTAILMENT_UNVERIFIED")
        self.assertFalse(r0["semantic_entailment_verified"])
        self.assertEqual(r1["structural_status"], "FABRICATION_SUSPECT_OR_INVALID")
        self.assertIn("fabricated_or_placeholder_doi", r1["issues"])
        self.assertIn("placeholder_url", r1["issues"])

        # HTTP 200 URL alone is never entailment verified
        url_only = VC.audit_citation_record({"cite_key": "web1", "title": "Paper", "author": "Doe", "year": "2024", "http_status": 200, "full_text_read": False})
        self.assertEqual(url_only["entailment_status"], "UNVERIFIED_URL_ONLY")
        self.assertFalse(url_only["semantic_entailment_verified"])

        # @string/@preamble/@comment ignored, missing_title flagged, @manual org accepted, pre-2007 YYMM arXiv flagged
        bib_meta = (
            "@string{CONF = \"ICLR\"}\n"
            "@comment{ignored note, with comma}\n"
            "@manual{espdoc, organization = {Espressif}, title = {TRM}, year = {2025}, url = {https://docs.espressif.com/trm}}\n"
            "@misc{notitle, author = {Doe}, year = {2024}, eprint = {0601.12345}}\n"
        )
        rep2 = VC.audit_bibtex_text(bib_meta)
        self.assertEqual(rep2["entry_count"], 2)
        self.assertEqual(rep2["results"][0]["structural_status"], "STRUCTURAL_VERIFIED")
        self.assertIn("missing_title", rep2["results"][1]["issues"])
        self.assertIn("implausible_arxiv_id:0601.12345", rep2["results"][1]["issues"])


class TestV52LocalRetrievalAndCache(unittest.TestCase):
    def _build_fixture_kb(self, proj: Path) -> Path:
        proj.mkdir(parents=True, exist_ok=True)
        kb = proj / ".domain-kb"
        (kb / "topics").mkdir(parents=True)
        src_doc = proj / "docs" / "hw_notes.md"
        src_doc.parent.mkdir(parents=True, exist_ok=True)
        src_doc.write_text("# Hardware Spec\nMax voltage supply for sensor is 3.3V. Backward transfer metric BWT measures forgetting.\n", encoding="utf-8")
        h_doc = C.sha256_file(src_doc)
        reg = {
            "schema_version": "2.0.0",
            "sources": [
                {
                    "source_id": "SRC-HW-01",
                    "title": "Local HW Spec",
                    "author": "Lab",
                    "publisher": "Local",
                    "source_type": "PRIMARY_SOURCE",
                    "source_role": "PRIMARY_USER_MATERIAL",
                    "source_origin": "LOCAL_USER_PROVIDED",
                    "authority_scope": "HARDWARE_CONFIGURATION",
                    "conflict_status": "NONE",
                    "url": "", "doi": "",
                    "local_path": "docs/hw_notes.md",
                    "publication_date": "2026-01-01",
                    "accessed_date": "2026-12-28",
                    "version": "1.0",
                    "license": "MIT",
                    "relevant_topics": ["power", "bwt"],
                    "access_status": "LOCAL_AVAILABLE",
                    "verification_status": "LOCAL_VERIFIED",
                    "extraction_status": "READ_FULL",
                    "machine_extraction_status": "READ_FULL",
                    "semantic_review_status": "REVIEWED",
                    "reading_stage": "FULL_TEXT_READ",
                    "evidence_location": "Section 1",
                    "sections_read": ["Section 1"],
                    "pages_read": [], "total_pages": None,
                    "extraction_method": "text-utf8",
                    "content_hash": h_doc,
                    "limitations": "Local note",
                    "conflict_with": [],
                    "primary_source_ids": [],
                    "supplementary_source_ids": [],
                },
                {
                    "source_id": "SUP-MIRROR-1",
                    "title": "Mirror Note 1",
                    "author": "Ext",
                    "publisher": "Web",
                    "source_type": "OFFICIAL_DOCUMENTATION",
                    "source_role": "SUPPLEMENTARY_OFFICIAL",
                    "source_origin": "EXTERNAL_REMOTE",
                    "authority_scope": "SUPPLEMENTARY_CONTEXT",
                    "conflict_status": "NONE",
                    "url": "https://docs.vendor.invalid/adc1", "doi": "",
                    "local_path": "",
                    "publication_date": "2026-01-01", "accessed_date": "2026-12-28",
                    "version": "1.0", "license": "MIT", "relevant_topics": ["adc"],
                    "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED",
                    "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL",
                    "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ",
                    "evidence_location": "Sec 1", "sections_read": ["Sec 1"],
                    "pages_read": [], "total_pages": None, "extraction_method": "web",
                    "content_hash": "", "limitations": "Ext 1",
                    "conflict_with": [], "primary_source_ids": ["SRC-HW-01"], "supplementary_source_ids": [],
                },
                {
                    "source_id": "SUP-MIRROR-2",
                    "title": "Mirror Note 2",
                    "author": "Ext",
                    "publisher": "Web",
                    "source_type": "OFFICIAL_DOCUMENTATION",
                    "source_role": "SUPPLEMENTARY_OFFICIAL",
                    "source_origin": "EXTERNAL_REMOTE",
                    "authority_scope": "SUPPLEMENTARY_CONTEXT",
                    "conflict_status": "NONE",
                    "url": "https://docs.vendor.invalid/adc2", "doi": "",
                    "local_path": "",
                    "publication_date": "2026-01-01", "accessed_date": "2026-12-28",
                    "version": "1.0", "license": "MIT", "relevant_topics": ["adc"],
                    "access_status": "ONLINE_ACCESSIBLE", "verification_status": "ONLINE_VERIFIED",
                    "extraction_status": "READ_FULL", "machine_extraction_status": "READ_FULL",
                    "semantic_review_status": "REVIEWED", "reading_stage": "FULL_TEXT_READ",
                    "evidence_location": "Sec 1", "sections_read": ["Sec 1"],
                    "pages_read": [], "total_pages": None, "extraction_method": "web",
                    "content_hash": "", "limitations": "Ext 2",
                    "conflict_with": [], "primary_source_ids": ["SRC-HW-01"], "supplementary_source_ids": [],
                },
            ],
        }
        (kb / "source-registry.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")
        (kb / "topics" / "power_and_regs.md").write_text(
            "# Sensor Voltage Supply\n[PRIMARY MATERIAL] Max voltage supply for sensor is 3.3V (`SRC-HW-01`).\n\n"
            "# Register GPIOA->MODER\n[PRIMARY MATERIAL] Set GPIOA->MODER bits to 0b10 for AF mode (`SRC-HW-01`).\n\n"
            "# Backward Transfer Metric\n[PRIMARY MATERIAL] Backward transfer evaluates plasticity and forgetting (`SRC-HW-01`).\n",
            encoding="utf-8",
        )
        (kb / "topics" / "mirrors.md").write_text(
            "# ADC Mirror A\n[SUPPLEMENTARY] 12-bit ADC calibration uses Vref internal reference voltage and offset (`SUP-MIRROR-1`).\n\n"
            "# ADC Mirror B\n[SUPPLEMENTARY] 12-bit ADC calibration uses Vref internal reference voltage and offset (`SUP-MIRROR-2`).\n",
            encoding="utf-8",
        )
        return kb

    def test_acronym_expansion_vi_fold_near_dup_and_fts_json_parity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_ret"
            self._build_fixture_kb(proj)
            BKI.build_index(proj)
            for fb in (False, True):
                # VI unaccented -> EN synonym expansion
                r_vi = BKI.search_index(proj, "nguon cap dien ap toi da cam bien", scope="local_first", force_fallback=fb)
                self.assertGreaterEqual(r_vi["count"], 1, f"fb={fb}: {r_vi}")
                self.assertEqual(r_vi["results"][0]["source_role"], "PRIMARY_USER_MATERIAL")

                # Acronym BWT -> backward transfer
                r_bwt = BKI.search_index(proj, "BWT", scope="local_first", force_fallback=fb)
                self.assertGreaterEqual(r_bwt["count"], 1, f"fb={fb}: {r_bwt}")
                self.assertIn("Backward Transfer", r_bwt["results"][0]["section_title"])

                # Exact identifier preserved cleanly
                r_id = BKI.search_index(proj, "GPIOA->MODER", scope="local_first", force_fallback=fb)
                self.assertEqual(r_id["count"], 1)
                self.assertIn("GPIOA->MODER", r_id["results"][0]["section_title"])

                # Near-duplicate supplementary suppression
                r_dup = BKI.search_index(proj, "12-bit ADC calibration Vref", scope="local_first", force_fallback=fb)
                self.assertEqual(r_dup["count"], 1, r_dup)
                self.assertGreaterEqual(r_dup["deduplicated_external_count"], 1)

    def test_retrieval_cache_strictly_invalidated_on_source_or_registry_change(self) -> None:
        BQE.clear_in_memory_cache()
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "proj_cache"
            self._build_fixture_kb(proj)
            BKI.build_index(proj)
            # Cache MUST stay strictly contained under .domain-kb/cache/retrieval/
            cache_dir = proj / ".domain-kb" / "cache" / "retrieval"
            cache_f = cache_dir / "ret_cache.json"

            r1 = BKI.search_index(proj, "GPIOA->MODER", scope="local_first", use_cache=True, cache_path=cache_f, allow_unexcluded=True)
            self.assertFalse(r1.get("cache_hit", False))
            self.assertEqual(r1["answerability"], "ANSWERABLE")

            r2 = BKI.search_index(proj, "GPIOA->MODER", scope="local_first", use_cache=True, cache_path=cache_f, allow_unexcluded=True)
            self.assertTrue(r2.get("cache_hit", False))

            # Verify plaintext query/snippet leakage is NOT stored on disk
            raw_cache_txt = cache_f.read_text(encoding="utf-8")
            self.assertNotIn("GPIOA->MODER", raw_cache_txt)
            self.assertIn("candidate_refs", raw_cache_txt)

            # Mutate local source file on disk WITHOUT rebuilding index -> cache MUST invalidate immediately!
            (proj / "docs" / "hw_notes.md").write_text("# Hardware Spec\nChanged to 1.8V I/O!\n", encoding="utf-8")
            r3 = BKI.search_index(proj, "GPIOA->MODER", scope="local_first", use_cache=True, cache_path=cache_f, allow_unexcluded=True)
            self.assertFalse(r3.get("cache_hit", False))
            self.assertEqual(r3["answerability"], "STALE_EVIDENCE")

            # Single-syllable VI noise must NOT spuriously trigger bigram expansion
            self.assertEqual(BQE.expand_query_terms(["bo"], "bo"), [])
            # INDEX_REBUILD_REQUIRED schema mismatch must NEVER return stale cache hits
            idx_p = proj / ".domain-kb" / "index.json"
            idx_obj = json.loads(idx_p.read_text(encoding="utf-8"))
            idx_obj["schema_version"] = "1.0.0"
            idx_p.write_text(json.dumps(idx_obj), encoding="utf-8")
            r4 = BKI.search_index(proj, "GPIOA->MODER", scope="local_only", force_fallback=True, use_cache=True, cache_path=cache_f, allow_unexcluded=True)
            self.assertEqual(r4["answerability"], "INDEX_REBUILD_REQUIRED")
            self.assertFalse(r4.get("cache_hit", False))


if __name__ == "__main__":
    unittest.main()
