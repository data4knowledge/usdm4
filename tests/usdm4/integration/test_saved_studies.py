"""The quality of every saved study (GitHub 124).

The other tests show that the assembler still builds what is saved in
``test_files/assembler_output``. These show that what is saved is right. The
few findings that are accepted are in ``tests/usdm4/helpers/accepted_findings.py``,
each with its reason; one that goes away fails too, so take it off the list.
"""

import json
import pathlib

import pytest

from tests.usdm4.helpers.accepted_findings import (
    NOT_HELD_AS_TEXT,
    PART_STUDIES,
    PLACEHOLDERS,
)
from tests.usdm4.helpers.study_checks import (
    broken_chains,
    broken_references,
    lost_fields,
    placeholders,
)
from usdm4 import USDM4
from usdm4.rules.results import RuleStatus

FILES = pathlib.Path(__file__).parents[1] / "test_files"
STUDIES = {
    path.stem.removeprefix("expected_"): path
    for path in sorted((FILES / "assembler_output").glob("expected_*.json"))
}
INPUTS = {
    path.stem.removeprefix("assembler_input_"): path
    for path in sorted((FILES / "integration").glob("assembler_input_*.json"))
}


def _read(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _study(name: str) -> dict:
    """The saved study, with an id: it is saved without one, as it changes."""
    wrapper = _read(STUDIES[name])
    wrapper["study"]["id"] = "Study"
    return wrapper


@pytest.mark.parametrize("name", STUDIES)
def test_references_and_chains(name: str) -> None:
    study = _study(name)
    assert broken_references(study) == []
    assert broken_chains(study) == []


@pytest.mark.parametrize("name", [name for name in STUDIES if name != "full"])
def test_d4k_reports_only_accepted_findings(name: str, usdm4_facade: USDM4) -> None:
    """Ids and names, codes and decodes, order and structure. The full study
    is in ``test_assembler_to_d4k.py``."""
    outcomes = usdm4_facade.validate(str(STUDIES[name])).outcomes
    failed = {
        rule: outcome.exception or outcome.errors.to_dict(0)
        for rule, outcome in outcomes.items()
        if outcome.status in (RuleStatus.FAILURE, RuleStatus.EXCEPTION)
    }
    expected = {rule for rule, (_, names) in PART_STUDIES.items() if name in names}
    assert failed.keys() == expected, failed


def test_no_new_placeholder() -> None:
    found = set().union(*(placeholders(_study(name)) for name in STUDIES))
    assert found == PLACEHOLDERS.keys()


def test_nothing_in_the_input_is_lost(minimum_assembler_input: dict) -> None:
    lost = lost_fields(minimum_assembler_input, _study("minimum"))
    for name, path in INPUTS.items():
        for field, values in lost_fields(_read(path), _study(name)).items():
            lost.setdefault(field, []).extend(values)
    assert lost.keys() == NOT_HELD_AS_TEXT.keys(), lost
