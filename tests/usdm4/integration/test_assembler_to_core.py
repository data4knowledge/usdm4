"""Integration: full study input -> assemble -> validate_core (CDISC CORE).

As ``test_assembler_to_d4k.py``, with the CORE engine. It is marked
``slow``, to leave out with ``-m "not slow"``, and it is skipped where the CORE
cache is not populated.
"""

import os
import pathlib

import pytest

from tests.usdm4.helpers.accepted_findings import FULL_STUDY
from usdm4 import USDM4

pytestmark = [pytest.mark.slow]


def test_core_reports_only_accepted_findings(
    full_study_json_path: pathlib.Path, usdm4_facade: USDM4
) -> None:
    if os.environ.get("USDM4_SKIP_CORE"):
        pytest.skip("USDM4_SKIP_CORE set in environment")
    if not usdm4_facade.core_cache_status(version="4-0").ready:
        pytest.skip(
            "CDISC CORE cache is not populated for version 4-0. "
            "Run USDM4().prepare_core() once to populate it."
        )
    result = usdm4_facade.validate_core(str(full_study_json_path))
    assert result.rules_executed > 0
    found = {finding.rule_id for finding in result.findings}
    expected = {accepted.core for accepted in FULL_STUDY}
    assert found == expected, result.format_text()
