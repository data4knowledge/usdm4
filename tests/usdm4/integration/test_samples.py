"""Whole files through the whole package (GitHub 124).

The files are the real ones in ``validate/samples``, exported by other systems
with their faults, and a made-up study without faults that has the classes no real
file has (``tests/usdm4/rules/study_file.py``). A rule that changes, stops or starts
to misfire shows here:

* the d4k findings, each at its place, and the CORE findings equal the saved ones,
* d4k and CORE find the same, but for the differences that have a reason in
  ``tests/usdm4/helpers/accepted_findings.py``,
* a file that is loaded and written back has lost nothing,
* the fixer leaves no file worse than it was.
"""

import json
import os
from collections import Counter
from pathlib import Path

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.accepted_findings import ENGINE_DIFFERENCES
from tests.usdm4.helpers.files import SAMPLES, read_json_file
from tests.usdm4.helpers.saved_output import (
    SAVE_VARIABLE,
    assert_matches_saved,
    differences,
)
from tests.usdm4.helpers.study_checks import model_classes
from tests.usdm4.rules.study_file import study
from usdm4 import USDM4
from usdm4.fixer.references import SUB_CLASSES
from usdm4.fixer.walk import instances
from usdm4.rules.results import RulesValidationResults, RuleStatus

# Its study design is of the abstract class, and lacks required attributes.
CANNOT_BE_LOADED = "1"
WHOLE_MODEL = "whole_model"
FILES = [*SAMPLES, WHOLE_MODEL]
SAVED = "sample_findings"

# CORE takes up to a minute on a sample, and what it finds changes only with the
# engine or its rules. So a normal run checks the two small files, and a run that saves
# does them all: save again after an upgrade of the engine.
CORE_FILES = FILES if os.environ.get(SAVE_VARIABLE) else ["7", WHOLE_MODEL]

each_file = pytest.mark.parametrize("name", FILES)


@pytest.fixture
def path(name: str, tmp_path: Path) -> str:
    """Where the file with this name is."""
    if name != WHOLE_MODEL:
        return SAMPLES[name]
    file = tmp_path / f"{name}.json"
    file.write_text(json.dumps(study()), encoding="utf-8")
    return str(file)


def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _counts(result: RulesValidationResults) -> Counter:
    """The number of findings per rule. Every rule must have run."""
    assert result.status_count(RuleStatus.EXCEPTION) == 0, result.format_text()
    return Counter(row["rule_id"] for row in result.to_dict())


def test_every_class_of_the_model_is_in_a_file() -> None:
    files = [study(), *map(_read, SAMPLES.values())]
    found = {instance.klass for file in files for instance in instances(file)}
    assert set(model_classes()) - SUB_CLASSES.keys() <= found


def _held(value):
    """The value without the attributes that say nothing: null and empty lists."""
    if isinstance(value, dict):
        return {k: _held(v) for k, v in value.items() if v is not None and v != []}
    if isinstance(value, list):
        return [_held(item) for item in value]
    return float(value) if type(value) is int else value


@each_file
def test_d4k_findings_are_the_saved_ones(
    name: str, path: str, usdm4_facade: USDM4
) -> None:
    result = usdm4_facade.validate(path)
    found = {rule: [] for rule in sorted(_counts(result))}
    for row in result.to_dict():
        place = f"{row['level']}: {row['path']} {row['attribute']}"
        found[row["rule_id"]].append(place)
    assert_matches_saved(SAVED, f"d4k_{name}.json", json.dumps(found))


@pytest.mark.slow
@pytest.mark.parametrize("name", CORE_FILES)
def test_core_findings_are_the_saved_ones(
    name: str, path: str, core_facade: USDM4
) -> None:
    result = core_facade.validate_core(path)
    assert result.execution_errors == []
    found = {finding.ddf_id: finding.error_count for finding in result.findings}
    assert_matches_saved(SAVED, f"core_{name}.json", json.dumps(found, sort_keys=True))


@each_file
def test_d4k_and_core_find_the_same(name: str, path: str, usdm4_facade: USDM4) -> None:
    d4k = _counts(usdm4_facade.validate(path))
    core = Counter(json.loads(read_json_file(SAVED, f"core_{name}.json")))
    differ = {
        rule: f"d4k {d4k[rule]}, CORE {core[rule]}"
        for rule in d4k.keys() | core.keys()
        if d4k[rule] != core[rule]
    }
    accepted = {
        rule for rule, (_, files) in ENGINE_DIFFERENCES.items() if name in files
    }
    assert differ.keys() == accepted, differ


@pytest.mark.parametrize("name", [name for name in FILES if name != CANNOT_BE_LOADED])
def test_a_loaded_file_is_written_back_whole(path: str, usdm4_facade: USDM4) -> None:
    errors = Errors()
    wrapper = usdm4_facade.load(path, errors)
    assert wrapper is not None, errors.dump(Errors.ERROR)
    written = json.loads(wrapper.to_json())
    assert list(differences(_held(_read(path)), _held(written))) == []


def test_a_file_that_breaks_the_schema_is_not_loaded(usdm4_facade: USDM4) -> None:
    errors = Errors()
    assert usdm4_facade.load(SAMPLES[CANNOT_BE_LOADED], errors) is None
    assert errors.error_count() == 1


@each_file
def test_the_fixer_makes_no_file_worse(
    path: str, usdm4_facade: USDM4, tmp_path: Path
) -> None:
    before = _counts(usdm4_facade.validate(path))
    fixed = tmp_path / "fixed.json"
    usdm4_facade.fix(path).save(str(fixed))
    after = _counts(usdm4_facade.validate(str(fixed)))
    assert after - before == Counter()


@pytest.mark.slow
def test_core_reports_a_repeated_study_identifier(
    core_facade: USDM4, tmp_path: Path
) -> None:
    """CORE-000955 (DDF00173) and CORE-000956 (DDF00174) crashed older versions of
    the CORE engine and were left out of every run. They run now, and find the
    fault."""
    data = _read(SAMPLES["7"])
    identifiers = data["study"]["versions"][0]["studyIdentifiers"]
    identifiers.append(identifiers[1] | {"id": "StudyIdentifier_Repeat"})
    path = tmp_path / "repeated_identifier.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = core_facade.validate_core(str(path))
    assert result.execution_errors == []
    assert {"CORE-000955", "CORE-000956"} <= {f.rule_id for f in result.findings}
