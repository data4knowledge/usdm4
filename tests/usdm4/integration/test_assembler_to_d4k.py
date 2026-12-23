"""Integration: full study input -> assemble -> validate (d4k).

The input has everything the assembler can build, so a finding means the
assembler built something wrong, or a rule changed. The few that are accepted
are in ``tests/usdm4/helpers/accepted_findings.py``, each with its reason.
"""

import json
import pathlib

from tests.usdm4.helpers.accepted_findings import FULL_STUDY
from usdm4 import USDM4
from usdm4.rules.results import RuleStatus


def test_assembled_json_is_well_formed(full_study_json_path: pathlib.Path) -> None:
    wrapper = json.loads(full_study_json_path.read_text(encoding="utf-8"))
    assert wrapper.keys() >= {"study", "usdmVersion", "systemName", "systemVersion"}
    assert wrapper["study"]["instanceType"] == "Study"
    assert len(wrapper["study"]["versions"]) == 1


def test_d4k_reports_only_accepted_findings(
    full_study_json_path: pathlib.Path, usdm4_facade: USDM4
) -> None:
    outcomes = usdm4_facade.validate(str(full_study_json_path)).outcomes
    assert outcomes, "d4k returned no per-rule outcomes"
    raised = {
        rule: outcome.exception
        for rule, outcome in outcomes.items()
        if outcome.status == RuleStatus.EXCEPTION
    }
    assert raised == {}
    failed = {
        rule: outcome.errors.to_dict(0)
        for rule, outcome in outcomes.items()
        if outcome.status == RuleStatus.FAILURE
    }
    expected = {accepted.d4k for accepted in FULL_STUDY if accepted.d4k}
    assert failed.keys() == expected, failed
