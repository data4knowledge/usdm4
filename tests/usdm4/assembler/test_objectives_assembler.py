"""Tests for ObjectivesAssembler.

Covers:
- Objective / endpoint construction with explicit and generated names
- Level encoding (objective C188725, endpoint C188726) incl. default fallback
- Estimand construction: endpoint / intervention / population-subset
  reference resolution (case-insensitive, name or label)
- AnalysisPopulation defaulting to the whole study population
- Placement on the study design
- Unknown intervention and subset references, and an endpoint not built
- An object of each kind that fails to build
"""

from types import SimpleNamespace

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.analysis_population import AnalysisPopulation
from usdm4.api.endpoint import Endpoint
from usdm4.api.estimand import Estimand
from usdm4.api.intercurrent_event import IntercurrentEvent
from usdm4.api.objective import Objective
from usdm4.assembler.assembler import Assembler
from usdm4.assembler.objectives_assembler import ObjectivesAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.objectives_schema import ObjectivesInput
from usdm4.assembler.schema.population_schema import PopulationInput
from usdm4.assembler.schema.study_design_schema import StudyDesignInput
from usdm4.assembler.study_design_assembler import StudyDesignAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder


@pytest.fixture(scope="module")
def builder():
    # Module-scoped (mirrors test_population_assembler.py): first CT lookup
    # on a fresh Builder is expensive; share one instance and clear
    # cross-references per test via the population_assembler fixture.
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def population_assembler(builder, errors):
    builder.clear()  # Root of the per-test fixture chain — reset cross-refs.
    pa = PopulationAssembler(builder, errors)
    pa.execute(
        PopulationInput(
            label="Main population",
            inclusion_exclusion={"inclusion": ["Age >= 21"]},
            cohorts=[{"name": "Cohort A", "label": "Cohort A Label"}],
        )
    )
    return pa


@pytest.fixture
def timeline_assembler(builder, errors):
    ta = TimelineAssembler(builder, errors)
    ta.clear()
    return ta


@pytest.fixture
def study_design_assembler(builder, errors, population_assembler, timeline_assembler):
    sda = StudyDesignAssembler(builder, errors)
    sda.execute(
        StudyDesignInput(
            label="Design",
            rationale="Rationale",
            trial_phase="1",
            intervention_model="Parallel",
            interventions=[
                {"name": "Drug A", "label": "Drug A Label"},
                {"name": "Drug B"},
            ],
        ),
        population_assembler,
        timeline_assembler,
    )
    return sda


@pytest.fixture
def assemble(builder, errors, study_design_assembler):
    """Runs an ObjectivesAssembler on the study design and returns it."""

    def run(data: dict) -> ObjectivesAssembler:
        assembler = ObjectivesAssembler(builder, errors)
        assembler.execute(
            ObjectivesInput.model_validate(data),
            study_design_assembler.study_design,
            study_design_assembler.study_interventions,
        )
        return assembler

    return run


def _messages(errors: Errors, level: int) -> list[str]:
    return [e["message"] for e in errors.to_dict(level)]


def _objectives_data(**estimand) -> dict:
    """Two objectives and an estimand, with ``estimand`` added to it."""
    return {
        "objectives": [
            {
                "name": "OBJ1",
                "text": "To determine absolute bioavailability",
                "level": "Primary",
                "endpoints": [
                    {
                        "name": "END1",
                        "text": "Absolute bioavailability",
                        "level": "Primary",
                        "purpose": "Efficacy",
                    }
                ],
            },
            {
                "text": "To describe safety",
                "level": "Secondary",
                "endpoints": [{"text": "TEAEs and SAEs", "level": "Secondary"}],
            },
        ],
        "estimands": [
            {
                "summary_measure": "Geometric mean ratio",
                "population_text": "All randomised participants",
                "endpoint_name": "END1",
                "treatment_names": ["Drug A"],
                "intercurrent_events": [
                    {
                        "name": "ICE1",
                        "text": "Discontinuation due to AE",
                        "strategy": "Treatment policy",
                    }
                ],
                **estimand,
            }
        ],
    }


class TestObjectives:
    def test_objectives_and_endpoints(self, assemble):
        objectives = assemble(_objectives_data()).objectives
        assert len(objectives) == 2

        # Explicit names are normalised; generated names fill the gaps.
        assert objectives[0].name == "OBJ1"
        assert objectives[1].name == "OBJECTIVE-2"
        assert objectives[0].endpoints[0].name == "END1"
        assert objectives[1].endpoints[0].name == "ENDPOINT-2-1"

        # Level encoding — objective C188725, endpoint C188726.
        assert objectives[0].level.code == "C85826"
        assert objectives[0].level.decode == "Trial Primary Objective"
        assert objectives[1].level.code == "C85827"
        assert objectives[0].endpoints[0].level.code == "C94496"
        assert objectives[1].endpoints[0].level.code == "C139173"
        assert objectives[0].endpoints[0].purpose == "Efficacy"

    def test_exploratory_and_default_levels(self, assemble):
        data = {
            "objectives": [
                {
                    "text": "Exploratory objective",
                    "level": "Exploratory",
                    "endpoints": [{"text": "Endpoint", "level": "Unknown Level"}],
                }
            ]
        }
        objective = assemble(data).objectives[0]
        assert objective.level.code == "C163559"
        # Unknown endpoint level falls back to the default (primary).
        assert objective.endpoints[0].level.code == "C94496"

    def test_name_from_label_when_name_absent(self, assemble):
        data = {"objectives": [{"label": "Main objective", "text": "Objective text"}]}
        assert assemble(data).objectives[0].name == "MAIN-OBJECTIVE"

    def test_nothing_stated(self, assemble):
        assembler = assemble({})
        assert assembler.objectives == []
        assert assembler.estimands == []
        assert assembler.analysis_populations == []


class TestEstimands:
    def test_wiring(self, assemble, study_design_assembler, population_assembler):
        assembler = assemble(_objectives_data())
        assert len(assembler.estimands) == 1
        estimand = assembler.estimands[0]
        endpoint = assembler.objectives[0].endpoints[0]
        intervention = study_design_assembler.study_interventions[0]

        assert estimand.name == "ESTIMAND-1"
        assert estimand.populationSummary == "Geometric mean ratio"
        assert estimand.variableOfInterestId == endpoint.id
        assert estimand.interventionIds == [intervention.id]
        assert len(estimand.intercurrentEvents) == 1
        assert estimand.intercurrentEvents[0].strategy == "Treatment policy"

        # Analysis population defaults to subsetting the study population.
        assert len(assembler.analysis_populations) == 1
        ap = assembler.analysis_populations[0]
        assert estimand.analysisPopulationId == ap.id
        assert ap.text == "All randomised participants"
        assert ap.subsetOfIds == [population_assembler.population.id]

    @pytest.mark.parametrize("ref", ["Drug A", "drug a label", "DRUG-A"])
    def test_treatment_by_name_or_label(self, assemble, study_design_assembler, ref):
        estimand = assemble(_objectives_data(treatment_names=[ref])).estimands[0]
        assert estimand.interventionIds == [
            study_design_assembler.study_interventions[0].id
        ]

    def test_name_found_before_a_label(self):  # GitHub 126
        first = SimpleNamespace(name="DRUG", label="Drug")
        second = SimpleNamespace(name="DRUG-2", label="Drug")
        other = SimpleNamespace(name="OTHER", label="Other dose")
        third = SimpleNamespace(name="OTHER-2", label="Other dose")
        found = ObjectivesAssembler._by_name_and_label([first, second, other, third])
        assert found == {
            "DRUG": first,
            "DRUG-2": second,
            "OTHER": other,
            "OTHER-2": third,
            "OTHER DOSE": other,
        }

    def test_unknown_treatment_skipped_with_warning(self, assemble, errors):
        assembler = assemble(_objectives_data(treatment_names=["Drug X"]))
        assert assembler.estimands[0].interventionIds == []
        assert (
            "Estimand 1 references unknown intervention 'Drug X'; skipping reference."
        ) in _messages(errors, Errors.WARNING)

    @pytest.mark.parametrize("ref", ["Cohort A", "cohort a label"])
    def test_subset_is_a_cohort(self, assemble, population_assembler, ref):
        assembler = assemble(_objectives_data(population_subset_names=[ref]))
        assert assembler.analysis_populations[0].subsetOfIds == [
            population_assembler.cohorts[0].id
        ]

    @pytest.mark.parametrize("ref", ["Main population", "MAIN-POPULATION"])
    def test_subset_is_the_population(self, assemble, population_assembler, ref):
        assembler = assemble(_objectives_data(population_subset_names=[ref]))
        assert assembler.analysis_populations[0].subsetOfIds == [
            population_assembler.population.id
        ]

    def test_unknown_subset_skipped_with_warning(self, assemble, errors):
        assembler = assemble(_objectives_data(population_subset_names=["Cohort Z"]))
        assert assembler.analysis_populations[0].subsetOfIds == []
        assert (
            "Estimand 1 references unknown population subset 'Cohort Z'; "
            "skipping reference."
        ) in _messages(errors, Errors.WARNING)

    def test_endpoint_name_with_a_trailing_space_linked(self, assemble):
        data = _objectives_data(endpoint_name="END1 ")
        data["objectives"][0]["endpoints"][0]["name"] = "END1 "
        assembler = assemble(data)
        endpoint = assembler.objectives[0].endpoints[0]
        assert endpoint.name == "END1"
        assert assembler.estimands[0].variableOfInterestId == endpoint.id


class TestStudyDesign:
    def test_placed_on_the_study_design(self, assemble, study_design_assembler):
        assembler = assemble(_objectives_data())
        design = study_design_assembler.study_design
        assert len(design.objectives) == 2
        assert design.objectives == assembler.objectives
        assert design.estimands == assembler.estimands
        assert design.analysisPopulations == assembler.analysis_populations

    def test_no_study_design(self, builder, errors):
        assembler = ObjectivesAssembler(builder, errors)
        assembler.execute(ObjectivesInput(objectives=[{"text": "O"}]), None, [])
        assert assembler.objectives == []
        assert _messages(errors, Errors.WARNING) == [
            "No study design available; objectives not built"
        ]

    def test_clear(self, assemble):
        assembler = assemble(_objectives_data())
        assembler.clear()
        assert assembler.objectives == []
        assert assembler.estimands == []
        assert assembler.analysis_populations == []


class TestFailures:
    """An object that fails is logged and left out."""

    def test_objective(self, assemble, builder, errors):
        with create_fails(builder, Objective):
            assembler = assemble({"objectives": [{"text": "Objective"}]})
        assert assembler.objectives == []
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of objective 1"
        )

    def test_endpoint(self, assemble, builder, errors):
        """The objective is kept; the estimand has nothing to measure."""
        with create_fails(builder, Endpoint):
            assembler = assemble(_objectives_data())
        assert [o.endpoints for o in assembler.objectives] == [[], []]
        assert assembler.estimands == []
        assert assembler.analysis_populations == []
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of endpoint 1-1"
        )
        assert (
            "Estimand 1 references endpoint 'END1', which was not built; skipping."
        ) in _messages(errors, Errors.WARNING)

    def test_estimand(self, assemble, builder, errors):
        with create_fails(builder, Estimand):
            assembler = assemble(_objectives_data())
        assert assembler.estimands == []
        assert assembler.analysis_populations == []
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of estimand 1"
        )

    def test_analysis_population(self, assemble, builder):
        """An estimand needs one."""
        with create_fails(builder, AnalysisPopulation, raises=False):
            assembler = assemble(_objectives_data())
        assert assembler.estimands == []
        assert assembler.analysis_populations == []

    def test_intercurrent_event(self, assemble, builder, errors):
        with create_fails(builder, IntercurrentEvent):
            assembler = assemble(_objectives_data())
        assert len(assembler.estimands) == 1
        assert assembler.estimands[0].intercurrentEvents == []
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of intercurrent event 1-1"
        )

    def test_anything_else(self, builder, errors, study_design_assembler):
        assembler = ObjectivesAssembler(builder, errors)
        assembler.execute(None, study_design_assembler.study_design, [])
        assert _messages(errors, Errors.ERROR)[0].startswith(
            "Failed during creation of objectives"
        )


class TestRepeatedNames:
    """Names are unique per class, so a second use gets a number."""

    def test_intercurrent_event_of_two_estimands(self, assemble, errors):
        data = _objectives_data()
        estimand = {
            **data["estimands"][0],
            "intercurrent_events": [
                {"name": "Discontinuation", "text": "Stops", "strategy": "Policy"}
            ],
        }
        data["estimands"] = [estimand, estimand, estimand]
        events = [e.intercurrentEvents for e in assemble(data).estimands]
        assert [[e.name for e in items] for items in events] == [
            ["DISCONTINUATION"],
            ["DISCONTINUATION-2"],
            ["DISCONTINUATION-3"],
        ]
        assert errors.error_count() == 0

    def test_endpoint_an_estimand_refers_to_is_the_first(self, assemble):
        data = _objectives_data()
        data["objectives"][1]["endpoints"][0]["name"] = "END1"
        result = assemble(data)
        first, second = (o.endpoints[0] for o in result.objectives)
        assert (first.name, second.name) == ("END1", "END1-2")
        assert result.estimands[0].variableOfInterestId == first.id


class TestAssemblerObjectivesWiring:
    """Objectives routed through the top-level Assembler."""

    def _data(self) -> dict:
        return {
            "identification": {
                "titles": {"brief": "Test", "official": "Official Test"},
                "identifiers": [
                    {"identifier": "NCT12345678", "scope": {"standard": "nct"}}
                ],
            },
            "document": {
                "document": {
                    "label": "Protocol",
                    "version": "1.0",
                    "status": "final",
                    "template": "Template",
                    "version_date": "2024-01-01",
                },
                "sections": [],
            },
            "population": {
                "label": "Population",
                "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            },
            "study_design": {
                "label": "Design",
                "rationale": "Rationale",
                "trial_phase": "1",
                "interventions": [{"name": "Drug A"}],
            },
            "study": {
                "name": {"acronym": "TST"},
                "label": "Test",
                "version": "1.0",
                "rationale": "Rationale",
            },
            "objectives": {
                "objectives": [
                    {
                        "text": "Objective",
                        "level": "Primary",
                        "endpoints": [{"name": "END1", "text": "Endpoint"}],
                    }
                ],
                "estimands": [
                    {
                        "summary_measure": "Mean difference",
                        "endpoint_name": "END1",
                        "treatment_names": ["Drug A"],
                    }
                ],
            },
        }

    def test_execute_with_objectives(self):
        errors = Errors()
        assembler = Assembler(PACKAGE_ROOT, errors)
        assembler.execute(self._data())
        study_design = assembler._study_design_assembler.study_design
        assert len(study_design.objectives) == 1
        assert len(study_design.estimands) == 1
        assert len(study_design.analysisPopulations) == 1
        assert errors.error_count() == 0

    def test_execute_without_objectives_leaves_empty_lists(self):
        errors = Errors()
        assembler = Assembler(PACKAGE_ROOT, errors)
        data = self._data()
        del data["objectives"]
        assembler.execute(data)
        study_design = assembler._study_design_assembler.study_design
        assert study_design.objectives == []
        assert study_design.estimands == []
        assert study_design.analysisPopulations == []
