"""db4 independent review fixes db4_04."""
from __future__ import annotations

import sys
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from _domain_builder_test_helpers import (  # noqa: E402
    BKI,
    C,
    ClockProjectMixin,
    DKC,
    E,
    EVALS_DIR,
    GP,
    IW,
    LAUNCHER,
    ROOT,
    RP,
    SCRIPTS_DIR,
    SKILL_DIR,
    VGS,
    VS,
    _git,
    _init_git_repo,
    _make_pdf,
    _make_skill,
    _make_source,
    _resolve_powershell_exe,
    contextlib,
    importlib,
    json,
    os,
    patch,
    shutil,
    sqlite3,
    subprocess,
    tempfile,
    unittest,
)

class TestDb4IndependentReviewFixesPart3(unittest.TestCase):
    def test_db4_04_required_primary_topic_nested_names_aliases_and_one_way_text(self) -> None:
        general = "reset"
        specific = "asynchronous reset"

        def _setup(
            depth: str,
            *,
            src_topics: list[str],
            claim_text: str,
            supported_topics: list[str] | None,
            required_topics: list[str],
            topic_aliases: dict[str, list[str]] | None = None,
            use_cli: bool = False,
        ) -> tuple[Path, dict]:
            td = tempfile.TemporaryDirectory()
            self.addCleanup(td.cleanup)
            proj = Path(td.name) / f"db4_04_{depth.lower()}"
            _init_git_repo(proj)
            GP.apply_git_exclude(proj)
            doc = proj / "lecture.md"
            doc.write_text(
                "# Section 1\nReset initializes registers. Asynchronous reset acts independently of clock edge.\n",
                encoding="utf-8",
            )
            h_doc = C.sha256_file(doc)
            kb = proj / ".domain-kb"
            (kb / "topics").mkdir(parents=True)
            src = _make_source(
                "SRC-01",
                source_type="UNIVERSITY_MATERIAL",
                title="Register reset",
                source_origin="LOCAL_USER_PROVIDED",
                source_role="PRIMARY_USER_MATERIAL",
                local_path="lecture.md",
                content_hash=h_doc,
                topics=src_topics,
            )
            clm: dict = {
                "claim_id": "CLM-01",
                "claim_category": "GENERAL_CONCEPT",
                "claim_type": "VERIFIED_FACT",
                "claim_text": claim_text,
                "research_question_ids": ["RQ1"],
                "evidence": [
                    {
                        "source_id": "SRC-01",
                        "source_content_hash": h_doc,
                        "location": "Section 1",
                        "support_level": "DIRECTLY_SUPPORTED",
                    }
                ],
            }
            if supported_topics is not None:
                clm["supported_local_topics"] = supported_topics
            (kb / "source-registry.json").write_text(json.dumps({"schema_version": "2.0.0", "sources": [src]}), encoding="utf-8")
            (kb / "claims.json").write_text(json.dumps({"schema_version": "1.0.0", "claims": [clm]}), encoding="utf-8")
            (kb / "topics" / "main.md").write_text(f"# Notes\n[PRIMARY MATERIAL] [VERIFIED FACT] {claim_text} (SRC-01).\n", encoding="utf-8")
            rq = "RQ1: Reset"
            if use_cli:
                cli_args = [
                    "init-plan",
                    "--project-root", str(proj),
                    "--depth", depth,
                    "--modes", "B",
                    "--core-topics", ",".join(required_topics),
                    "--research-questions", rq,
                    "--core-sources", "SRC-01",
                    "--primary-sources", "SRC-01",
                    "--required-primary-sources", "SRC-01",
                    "--required-primary-topics", ",".join(required_topics),
                ]
                if topic_aliases:
                    cli_args.extend(["--topic-aliases", json.dumps(topic_aliases)])
                self.assertEqual(RP.main(cli_args), 0)
            else:
                RP.init_plan(
                    proj,
                    depth=depth,
                    modes=["B"],
                    core_topics=required_topics,
                    research_questions=[rq],
                    core_source_ids=["SRC-01"],
                    primary_source_ids=["SRC-01"],
                    required_primary_source_ids=["SRC-01"],
                    required_primary_topics=required_topics,
                    topic_aliases=topic_aliases,
                )
            RP.record_progress(proj, completed_unit=rq, sources_delta=1, documents_delta=1)
            return proj, RP.validate_depth_completion(proj)

        # QUICK: generic source topic ["reset"] does not cover "asynchronous reset"
        _, v_q_miss = _setup("QUICK", src_topics=[general], claim_text="Reset initializes registers.", supported_topics=[general], required_topics=[general, specific])
        self.assertFalse(v_q_miss["ready"])
        self.assertEqual(v_q_miss["missing_required_primary_topics"], [specific])
        _, v_q_ok = _setup("QUICK", src_topics=[general, specific], claim_text="Reset initializes registers.", supported_topics=[general], required_topics=[general, specific])
        self.assertTrue(v_q_ok["ready"])

        for depth in ("STANDARD", "DEEP"):
            # Generic supported_local_topics=["reset"] never covers "asynchronous reset"
            _, v_gen = _setup(depth, src_topics=[general, specific], claim_text="Reset initializes registers.", supported_topics=[general], required_topics=[general, specific])
            self.assertFalse(v_gen["ready"])
            self.assertEqual(v_gen["missing_required_primary_topics"], [specific])

            # Reverse explicit topic ["asynchronous reset"] never covers "reset"
            _, v_rev = _setup(depth, src_topics=[general, specific], claim_text="An asynchronous reset clears registers.", supported_topics=[specific], required_topics=[general, specific])
            self.assertFalse(v_rev["ready"])
            self.assertEqual(v_rev["missing_required_primary_topics"], [general])

            # Omitted supported_local_topics with short claim_text="Reset" must NOT reverse-match "asynchronous reset"
            _, v_short = _setup(depth, src_topics=[general, specific], claim_text="Reset", supported_topics=None, required_topics=[general, specific])
            self.assertFalse(v_short["ready"])
            self.assertEqual(v_short["missing_required_primary_topics"], [specific])

            # Multi-topic explicit & inferred controls pass
            _, v_multi_exp = _setup(
                depth,
                src_topics=[general, specific],
                claim_text="Reset initializes registers and asynchronous reset clears them immediately.",
                supported_topics=[general, specific],
                required_topics=[general, specific],
            )
            self.assertTrue(v_multi_exp["ready"], v_multi_exp)

            _, v_multi_inf = _setup(
                depth,
                src_topics=[general, specific],
                claim_text="Reset initializes registers and an asynchronous reset acts independently of clock edge.",
                supported_topics=None,
                required_topics=[general, specific],
            )
            self.assertTrue(v_multi_inf["ready"], v_multi_inf)

        # Explicit topic_aliases via init-plan CLI, one-way text alias match, digest check, upgrade-depth & collision rejection
        proj_al, v_al = _setup(
            "STANDARD",
            src_topics=[general, "async reset"],
            claim_text="Reset initializes registers and async reset acts without a clock edge.",
            supported_topics=None,
            required_topics=[general, specific],
            topic_aliases={specific: ["async reset"]},
            use_cli=True,
        )
        self.assertTrue(v_al["ready"], v_al)
        self.assertEqual(v_al["missing_required_primary_topics"], [])

        # Tampering topic_aliases breaks local_foundation_digest
        rs_path = proj_al / ".domain-kb" / "research-state.json"
        raw_rs = json.loads(rs_path.read_text(encoding="utf-8"))
        tampered_rs = json.loads(json.dumps(raw_rs))
        tampered_rs["local_foundation"]["topic_aliases"] = {specific: ["reset"]}
        rs_path.write_text(json.dumps(tampered_rs), encoding="utf-8")
        with self.assertRaises(ValueError) as ctx_tamper:
            RP._load_research_state(proj_al)
        self.assertIn("local_foundation_digest", str(ctx_tamper.exception))
        rs_path.write_text(json.dumps(raw_rs), encoding="utf-8")

        # upgrade_depth CLI supports --add-topic-aliases and --add-required-primary-topics
        self.assertEqual(
            RP.main(
                [
                    "upgrade-depth",
                    "--project-root", str(proj_al),
                    "--target-depth", "DEEP",
                    "--add-required-primary-topics", "synchronous reset",
                    "--add-topic-aliases", "synchronous reset=sync reset",
                ]
            ),
            0,
        )
        _, st_up = RP._load_research_state(proj_al)
        self.assertIn("synchronous reset", st_up["local_foundation"]["topic_aliases"])

        # Colliding alias that maps one required topic onto another distinct required topic is rejected
        with self.assertRaises(ValueError) as ctx_col:
            _setup(
                "STANDARD",
                src_topics=[general],
                claim_text="Reset initializes registers.",
                supported_topics=[general],
                required_topics=[general, specific],
                topic_aliases={specific: [general]},
            )
        self.assertIn("collision", str(ctx_col.exception).lower())


if __name__ == "__main__":
    unittest.main()
