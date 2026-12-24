"""Tests for multi-administration + duration support on StudyDesignAssembler.

Covers:
- ``administrations`` list input: naming (explicit / generated / numbered),
  per-administration route/frequency encoding, duration construction
- Duration: description, will_vary/reason, quantity parsing (value+unit,
  singular retry, unknown-unit fallback onto Duration.text)
- Back-compat: flat dose/route/frequency collapse into one administration
- Exception handler in _build_one_administration
"""

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.files import PACKAGE_ROOT
from tests.usdm4.helpers.create_fails import create_fails
from usdm4.api.administration import Administration
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder


@pytest.fixture(scope="module")
def builder():
    # Module-scoped: first CT lookup on a fresh Builder is expensive.
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def population_assembler(builder, errors):
    builder.clear()  # Root of the per-test fixture chain — reset cross-refs.
    pa = PopulationAssembler(builder, errors)
    pa.execute(PopulationInput(label="Pop"))
    return pa


@pytest.fixture
def timeline_assembler(builder, errors):
    ta = TimelineAssembler(builder, errors)
    ta.clear()
    return ta


@pytest.fixture
def assembler(builder, errors):
    return StudyDesignAssembler(builder, errors)


def _execute(assembler, population_assembler, timeline_assembler, interventions):
    assembler.execute(
        StudyDesignInput(
            label="Design",
            rationale="Rationale",
            trial_phase="1",
            interventions=interventions,
        ),
        population_assembler,
        timeline_assembler,
    )
    return assembler.study_interventions


class TestAdministrationsList:
    def test_same_name_on_two_interventions(
        self, assembler, population_assembler, timeline_assembler, errors
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {"name": name, "administrations": [{"name": "Oral", "dose": "1 mg"}]}
                for name in ("Drug A", "Drug B")
            ],
        )
        administrations = [i.administrations[0] for i in interventions]
        assert [a.name for a in administrations] == ["ORAL", "ORAL-2"]
        assert [a.label for a in administrations] == ["Oral", "Oral"]
        assert errors.error_count() == 0

    def test_multiple_administrations(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {
                            "name": "Oral Dose",
                            "description": "Single oral dose",
                            "route": "Oral",
                            "frequency": "Once",
                        },
                        {"route": "Intravenous"},
                    ],
                }
            ],
        )
        admins = interventions[0].administrations
        assert len(admins) == 2
        assert admins[0].name == "ORAL-DOSE"
        assert admins[0].label == "Oral Dose"
        assert admins[0].description == "Single oral dose"
        assert admins[0].route.standardCode.decode == "Oral Route of Administration"
        assert admins[0].frequency is not None
        # Unnamed second administration gets a numbered generated name.
        assert admins[1].name == "ADM-DRUG-A-2"
        assert admins[1].frequency is None

    def test_route_and_frequency_from_the_code_lists_no_default(
        self, assembler, population_assembler, timeline_assembler
    ):  # GitHub 96
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {"route": "Transdermal", "frequency": "V2 to Vn"}
                    ],
                }
            ],
        )
        admin = interventions[0].administrations[0]
        assert admin.route.standardCode.decode == "Transdermal Route of Administration"
        assert admin.frequency is None

    def test_single_unnamed_administration_unnumbered(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Drug A", "administrations": [{"route": "Oral"}]}],
        )
        admins = interventions[0].administrations
        assert len(admins) == 1
        assert admins[0].name == "ADM-DRUG-A"

    def test_duration_with_parsed_quantity(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {
                            "route": "Intravenous",
                            "duration": {
                                "description": "IV bolus over 1 minute",
                                "quantity": "1 min",
                            },
                        }
                    ],
                }
            ],
        )
        duration = interventions[0].administrations[0].duration
        assert duration.text == "IV bolus over 1 minute"
        assert duration.quantity.value == 1.0
        assert duration.quantity.unit.standardCode.decode == "Minute"
        assert duration.durationWillVary is False
        assert duration.reasonDurationWillVary is None

    def test_duration_singular_unit_retry(
        self, assembler, population_assembler, timeline_assembler
    ):
        # "minutes" is not in CT; the singular "minute" is.
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [{"duration": {"quantity": "5 minutes"}}],
                }
            ],
        )
        duration = interventions[0].administrations[0].duration
        assert duration.quantity.value == 5.0
        assert duration.quantity.unit.standardCode.decode == "Minute"

    def test_duration_will_vary(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {
                            "duration": {
                                "will_vary": True,
                                "will_vary_reason": "Adaptive dosing",
                            }
                        }
                    ],
                }
            ],
        )
        duration = interventions[0].administrations[0].duration
        assert duration.durationWillVary is True
        assert duration.reasonDurationWillVary == "Adaptive dosing"
        assert duration.quantity is None
        assert duration.text == "Not stated"

    def test_duration_unknown_unit_falls_back_to_text(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {
                            "duration": {
                                "description": "Weird duration",
                                "quantity": "2 elephants",
                            }
                        }
                    ],
                }
            ],
        )
        duration = interventions[0].administrations[0].duration
        assert duration.quantity is None
        assert duration.text == "Weird duration (2 elephants)"

    def test_duration_unparseable_quantity_without_description(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {"duration": {"quantity": "until progression"}}
                    ],
                }
            ],
        )
        duration = interventions[0].administrations[0].duration
        assert duration.quantity is None
        assert duration.text == "until progression"

    def test_administration_creation_exception_logged(
        self, assembler, population_assembler, timeline_assembler, builder
    ):
        with create_fails(builder, Administration):
            interventions = _execute(
                assembler,
                population_assembler,
                timeline_assembler,
                [{"name": "Drug A", "administrations": [{"route": "Oral"}]}],
            )
        assert interventions[0].administrations == []


class TestFlatBackCompat:
    def test_flat_fields_collapse_to_single_administration(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Flat Drug",
                    "dose": "10 mg",
                    "route": "Oral",
                    "frequency": "Once",
                }
            ],
        )
        admins = interventions[0].administrations
        assert len(admins) == 1
        assert admins[0].name == "ADM-FLAT-DRUG"
        assert admins[0].route is not None
        assert admins[0].frequency is not None
        # No duration in the input.
        assert admins[0].duration.quantity is None
        assert admins[0].duration.text == "Not stated"
        assert admins[0].duration.durationWillVary is False

    def test_no_administration_data_yields_empty_list(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Bare Drug"}],
        )
        assert interventions[0].administrations == []


# ----------------------------------------------------------------------
# Dose text -> Quantity (issue 43)
# ----------------------------------------------------------------------


class TestDoseQuantity:
    def test_simple_dose_parsed(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Drug A", "administrations": [{"dose": "10 mg"}]}],
        )
        dose = interventions[0].administrations[0].dose
        assert dose.value == 10.0
        assert dose.unit.standardCode.code == "C28253"
        assert dose.unit.standardCode.decode == "Milligram"

    def test_dose_without_space(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Drug A", "administrations": [{"dose": "1mg"}]}],
        )
        dose = interventions[0].administrations[0].dose
        assert dose.value == 1.0
        assert dose.unit.standardCode.decode == "Milligram"

    def test_microgram_aliases(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {"dose": "1 ug"},
                        {"dose": "5 mcg"},
                        {"dose": "2 µg"},
                    ],
                }
            ],
        )
        admins = interventions[0].administrations
        for admin, value in zip(admins, [1.0, 5.0, 2.0]):
            assert admin.dose.value == value
            assert admin.dose.unit.standardCode.decode == "Microgram"

    def test_composite_unit(self, assembler, population_assembler, timeline_assembler):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Drug A", "administrations": [{"dose": "2.5 mg/kg"}]}],
        )
        dose = interventions[0].administrations[0].dose
        assert dose.value == 2.5
        assert dose.unit.standardCode.decode == "Milligram per Kilogram"

    def test_unparseable_dose_preserved_on_description(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Drug A",
                    "administrations": [
                        {"dose": "one tablet", "description": "Take with water"},
                        {"dose": "10 zorbs"},
                    ],
                }
            ],
        )
        admins = interventions[0].administrations
        # Regex miss with existing description — appended.
        assert admins[0].dose is None
        assert admins[0].description == "Take with water [Dose: one tablet]"
        # Unknown unit, no description — becomes the description.
        assert admins[1].dose is None
        assert admins[1].description == "Dose: 10 zorbs"

    def test_flat_dose_parsed(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [
                {
                    "name": "Flat Drug",
                    "dose": "10 mg",
                    "route": "Oral",
                    "frequency": "Once",
                }
            ],
        )
        dose = interventions[0].administrations[0].dose
        assert dose.value == 10.0
        assert dose.unit.standardCode.decode == "Milligram"

    def test_no_dose_stays_none(
        self, assembler, population_assembler, timeline_assembler
    ):
        interventions = _execute(
            assembler,
            population_assembler,
            timeline_assembler,
            [{"name": "Drug A", "administrations": [{"route": "Oral"}]}],
        )
        admin = interventions[0].administrations[0]
        assert admin.dose is None
        assert admin.description == ""
