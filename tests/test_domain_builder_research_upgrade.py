"""TDD & regression suite facade for domain-skill-builder research upgrade (39 tests preserved)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _domain_builder_upgrade_helpers import (  # noqa: E402, F401
    BKI, C, DKC, EVALS_DIR, IW, LAUNCHER, ROOT, SCRIPTS_DIR, SKILL_DIR, VGS, VS,
    _git, _imp, _init_git_repo, _make_mixed_pdf, _make_skill, _make_v2_source, _run_ps,
)
from _domain_builder_upgrade_part1 import (  # noqa: E402, F401
    TestGroupAExtraction,
    TestGroupBEvidenceAndCredibility,
    TestGroupCDomainClassification,
    TestGroupDGitPrivacy,
)
from _domain_builder_upgrade_part2 import (  # noqa: E402, F401
    TestGroupEResearchModesAndBudget,
    TestGroupFRetrievalAndParity,
)
from _domain_builder_upgrade_part3 import TestGroupGExistingSafety  # noqa: E402, F401
from _domain_builder_upgrade_part4b import TestCodexRound2RegressionGates  # noqa: E402, F401
from _domain_builder_upgrade_part5 import TestCodexRound3RemediationGates  # noqa: E402, F401

if __name__ == "__main__":
    unittest.main()
