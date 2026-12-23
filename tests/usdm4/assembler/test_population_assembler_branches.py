"""Branch-coverage supplements for PopulationAssembler.

The main test_population_assembler.py covers the happy paths; these
tests target the lower-traffic branches:

- execute() top-level exception handler
- Partial age range (min only, max only)
- No enrollment on any cohort
- Cohort with an empty name
- A criterion, cohort, characteristic or age that fails to build
"""

import os
import pathlib

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from usdm4.api.characteristic import Characteristic
from usdm4.api.eligibility_criterion import (
    EligibilityCriterion,
    EligibilityCriterionItem,
)
from usdm4.api.population_definition import StudyCohort, StudyDesignPopulation
from usdm4.api.quantity_range import Quantity
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.builder.builder import Builder


def _root_path():
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


@pytest.fixture
def assembler():
    builder = Builder(_root_path(), Errors())
    builder.clear()
    return PopulationAssembler(builder, Errors())


def _population(**overrides) -> PopulationInput:
    return PopulationInput.model_validate({"label": "Study Population", **overrides})


def _problems(assembler) -> list[str]:
    """The warnings and errors logged, without the informational entries."""
    return [e["message"] for e in assembler._errors.to_dict(level=Errors.WARNING)]


# ---------------------------------------------------------------------------
# execute() top-level exception handler
# ---------------------------------------------------------------------------


def test_execute_failure_is_logged(assembler):
    """A population whose create raises is logged at the execute() boundary."""
    with create_fails(assembler._builder, StudyDesignPopulation):
        assembler.execute(_population())

    assert assembler.population is None
    [message] = _problems(assembler)
    assert message.startswith("Failed during creation of population")


def test_criterion_failure_is_logged(assembler):
    """A criterion that fails to build is logged and the rest still build."""
    with create_fails(assembler._builder, EligibilityCriterion, "INC1"):
        assembler.execute(_population(inclusion_exclusion={"inclusion": ["A", "B"]}))

    assert [c.name for c in assembler.criteria] == ["INC2"]
    assert assembler.population.criterionIds == [assembler.criteria[0].id]
    [message] = _problems(assembler)
    assert message.startswith("Failed during creation of criterion 'A'")


# ---------------------------------------------------------------------------
# Partial age range
# ---------------------------------------------------------------------------


def test_partial_age_range_min_only_logs_warning(assembler):
    data = _population(demographics={"age_min": 18, "age_unit": "Years"})
    assembler.execute(data)
    assert assembler.population is not None
    assert assembler._errors.count() >= 1
    # Range is present; missing max is open-ended (200 years)
    age_range = assembler.population.plannedAge
    assert age_range is not None
    assert age_range.minValue.value == 18.0
    assert age_range.maxValue.value == 200.0
    assert age_range.maxValue.unit.standardCode.decode == "Year"


def test_partial_age_range_max_only_logs_warning(assembler):
    data = _population(demographics={"age_max": 65, "age_unit": "Years"})
    assembler.execute(data)
    assert assembler.population is not None
    assert assembler._errors.count() >= 1
    # Range is present; missing min is open-ended (0 years)
    age_range = assembler.population.plannedAge
    assert age_range is not None
    assert age_range.minValue.value == 0.0
    assert age_range.maxValue.value == 65.0
    assert age_range.minValue.unit.standardCode.decode == "Year"


def test_no_age_range_returns_none(assembler):
    data = _population(demographics={"sex": "ALL"})
    assembler.execute(data)
    assert assembler.population is not None
    assert assembler.population.plannedAge is None


# ---------------------------------------------------------------------------
# Planned enrollment
# ---------------------------------------------------------------------------


def test_all_cohorts_without_enrollment_results_in_none(assembler):
    """When cohorts exist but none supply planned_enrollment there is no total."""
    data = _population(cohorts=[{"name": "A"}, {"name": "B"}])
    assembler.execute(data)
    assert assembler.population is not None
    assert assembler.population.plannedEnrollmentNumber is None


# ---------------------------------------------------------------------------
# Cohort edge cases
# ---------------------------------------------------------------------------


def test_cohort_with_empty_name_is_skipped_with_warning(assembler):
    assembler.execute(_population(cohorts=[{"name": "Valid"}, {"name": ""}]))
    assert assembler.population is not None
    assert [c.name for c in assembler.cohorts] == ["VALID"]
    [message] = _problems(assembler)
    assert message.startswith("Cohort is missing 'name'")


# ---------------------------------------------------------------------------
# Builder-create returning None — defensive branches
# ---------------------------------------------------------------------------


def test_planned_age_returns_none_when_quantity_builder_fails(assembler):
    """_build_planned_age returns None when the builder can't create its
    Quantity objects."""
    with create_fails(assembler._builder, Quantity, raises=False):
        assembler.execute(_population(demographics={"age_min": 18, "age_max": 65}))

    assert assembler.population is not None
    assert assembler.population.plannedAge is None


def test_cohort_failure_is_logged(assembler):
    """A cohort that fails is logged and the rest are still built."""
    with create_fails(assembler._builder, StudyCohort, "BAD"):
        assembler.execute(_population(cohorts=[{"name": "Bad"}, {"name": "Good"}]))
    assert [c.name for c in assembler.cohorts] == ["GOOD"]
    [message] = _problems(assembler)
    assert message.startswith("Failed during creation of cohort 'Bad'")


def test_cohort_not_built_is_left_out(assembler):
    with create_fails(assembler._builder, StudyCohort, "BAD", raises=False):
        assembler.execute(_population(cohorts=[{"name": "Bad"}, {"name": "Good"}]))
    assert [c.name for c in assembler.cohorts] == ["GOOD"]


def test_characteristic_not_built_is_left_out(assembler):
    cohorts = [{"name": "A", "characteristics": ["c1", "c2"]}]
    with create_fails(assembler._builder, Characteristic, "A-CHAR-1", raises=False):
        assembler.execute(_population(cohorts=cohorts))
    assert [c.text for c in assembler.cohorts[0].characteristics] == ["c2"]


@pytest.mark.parametrize(
    "klass, name, items",
    [
        # The text is kept: another design may share it.
        (EligibilityCriterion, "INC1", ["A", "B"]),
        # A criterion is nothing without its item.
        (EligibilityCriterionItem, "INC-I1", ["B"]),
    ],
)
def test_criterion_not_built_is_left_out(assembler, klass, name, items):
    with create_fails(assembler._builder, klass, name, raises=False):
        assembler.execute(_population(inclusion_exclusion={"inclusion": ["A", "B"]}))
    assert [c.name for c in assembler.criteria] == ["INC2"]
    assert [i.text for i in assembler.criteria_items] == items
    assert assembler.population.criterionIds == [assembler.criteria[0].id]
