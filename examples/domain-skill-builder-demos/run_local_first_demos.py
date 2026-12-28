"""Runnable end-to-end Local-First demonstrations CLI facade using synthetic fixtures."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_DEMO_DIR = str(Path(__file__).resolve().parent)
if _DEMO_DIR not in sys.path:
    sys.path.insert(0, _DEMO_DIR)

from _demo_common import (  # noqa: E402, F401
    BKI, C, DEMO_DIR, DKC, E, ED, FIXTURES_DIR, GP, IW, REPO_ROOT, RP, SCRIPTS_DIR, VGS, VS,
    _git, _git_clean, _init_git_repo, _kb_text_chars, _make_source, _write_skill,
)
from _demo_academic_and_hw import _run_demo1_digital_logic, _run_demo2_esp32s3  # noqa: E402
from _demo_research_and_repo import _run_demo3_peft_cl, _run_demo4_software_repo  # noqa: E402

def run_all_demos() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        demos = [
            _run_demo1_digital_logic(tmp),
            _run_demo2_esp32s3(tmp),
            _run_demo3_peft_cl(tmp),
            _run_demo4_software_repo(tmp),
        ]
    return {
        "input_provenance": "SIMULATED_SYNTHETIC_FIXTURES",
        "token_metric_basis": "ESTIMATED_CHARS_DIV_4",
        "actual_llm_tokens": "NOT_MEASURED",
        "measured_script_results": {
            "all_ready": all(d["ready"] for d in demos),
            "all_vgs_valid": all(d["vgs_valid"] for d in demos),
            "all_git_clean": all(d["git_clean"] for d in demos),
            "demos": demos,
        },
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Run 4 synthetic Local-First demos in temp workspaces.")
    parser.add_argument("--format", choices=("json", "compact"), default="compact")
    parser.add_argument("--output-json", help="Optional path to write JSON summary.")
    args = parser.parse_args(argv)

    summary = run_all_demos()
    if args.output_json:
        Path(args.output_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.format == "compact":
        m = summary["measured_script_results"]
        print(
            f"SYNTHETIC_DEMOS provenance={summary['input_provenance']} "
            f"all_ready={m['all_ready']} all_vgs_valid={m['all_vgs_valid']} all_git_clean={m['all_git_clean']} "
            f"token_basis={summary['token_metric_basis']} llm_tokens={summary['actual_llm_tokens']}"
        )
        for d in m["demos"]:
            print(f"- {d['demo_id']}: depth={d['depth']} ready={d['ready']} vgs={d['vgs_valid']} git_clean={d['git_clean']} kb_est_tok={d['kb_est_tokens_chars4']}")
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    m = summary["measured_script_results"]
    return 0 if (m["all_ready"] and m["all_vgs_valid"] and m["all_git_clean"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
