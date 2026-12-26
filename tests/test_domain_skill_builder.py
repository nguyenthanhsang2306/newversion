"""Offline test suite facade for domain-skill-builder (skill #34): 38 tests preserved across core modules."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _domain_builder_core_helpers import (  # noqa: E402, F401
    BKI, C, DKC, EVALS_DIR, IW, LAUNCHER, MINIMAL_PDF_BYTES, ROOT, SCRIPTS_DIR, SKILL_DIR, VGS, VS,
    _make_generated_skill, _make_source, _run_ps, _run_py,
)
from _domain_builder_core_part1 import TestDomainSkillBuilder16Workspaces  # noqa: E402, F401
from _domain_builder_core_part2 import (  # noqa: E402, F401
    TestCodexRound2Regressions,
    TestFTS5SecurityInstallerAndEvalLock,
)
from _domain_builder_core_part3 import TestCodexRound3Regressions  # noqa: E402, F401

if __name__ == "__main__":
    unittest.main()
