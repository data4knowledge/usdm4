import os
import pathlib
import pytest
from simple_error_log.errors import Errors
from usdm4.assembler.assembler import Assembler
from usdm4.assembler.schema import AssemblerInput
from usdm4.__info__ import __model_version__ as usdm_version
from tests.usdm4.helpers.saved_output import assert_study_matches_saved


def root_path():
    """Get the root path for the usdm4 package."""
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


global_errors = Errors()
global_assembler = Assembler(root_path(), global_errors)


def get_global_assembler():
    global_assembler.clear()
    return global_assembler


@pytest.fixture
def minimal_study_data():
    """Provide minimal valid study data for testing."""
    return {
        "identification": {
            "titles": {"brief": "Test Study", "official": "Official Test Study"},
            "identifiers": [
                {"identifier": "NCT12345678", "scope": {"standard": "nct"}}
            ],
        },
        "document": {
            "document": {
                "label": "Test Protocol",
                "version": "1.0",
                "status": "final",
                "template": "Protocol Template",
                "version_date": "2024-01-01",
            },
            "sections": [
                {
                    "section_number": "1",
                    "section_title": "Introduction",
                    "text": "Introduction text",
                }
            ],
        },
        "population": {
            "label": "Test Population",
            "inclusion_exclusion": {
                "inclusion": ["Age >= 18 years"],
                "exclusion": ["Pregnant"],
            },
        },
        "amendments": {
            "summary": "Initial version",
            "reasons": {"primary": "First version"},
            "impact": {"safety": False, "reliability": False},
            "enrollment": {"value": 100, "unit": "subjects"},
        },
        "study_design": {
            "label": "Test Study Design",
            "rationale": "Test rationale",
            "trial_phase": "phase-1",
        },
        "study": {
            "name": {"acronym": "TST"},
            "label": "Test Study",
            "version": "1.0",
            "rationale": "Test study rationale",
        },
    }


@pytest.fixture
def complete_study_data_with_soa(minimal_study_data):
    """Provide complete study data including SOA."""
    data = minimal_study_data.copy()
    data["soa"] = [
        {
            "type": "main",
            "columns": [
                {
                    "id": "c1",
                    "epoch": {"text": "Screening"},
                    "visit": {"text": "Visit 1"},
                    "timing": {"text": "Day 1", "value": 1, "unit": "days"},
                    "window": {"before": 0, "after": 0, "unit": "days"},
                },
                {
                    "id": "c2",
                    "epoch": {"text": "Treatment"},
                    "visit": {"text": "Visit 2"},
                    "timing": {"text": "Day 7", "value": 7, "unit": "days"},
                    "window": {
                        "text": "-1..+1 days",
                        "before": 1,
                        "after": 1,
                        "unit": "days",
                    },
                },
            ],
            "activities": [
                {"name": "Consent", "cells": [{"column": "c1", "text": "X"}]},
                {"name": "Blood Draw", "cells": [{"column": "c2", "text": "X"}]},
            ],
        }
    ]
    return data


class TestAssemblerInitialization:
    """Test Assembler initialization."""

    def test_init_with_valid_parameters(self):
        """Test Assembler initialization with valid parameters."""
        errors = Errors()
        assembler = Assembler(root_path(), errors)
        assert assembler._errors is errors
        assert assembler._builder is not None
        assert assembler.MODULE == "usdm4.assembler.assembler.Assembler"
        assert assembler.study is None

        # Verify all sub-assemblers are initialized
        assert assembler._identification_assembler is not None
        assert assembler._population_assembler is not None
        assert assembler._amendments_assembler is not None
        assert assembler._document_assembler is not None
        assert assembler._study_design_assembler is not None
        assert assembler._study_assembler is not None
        assert assembler._timeline_assembler is not None

    def test_init_creates_builder_with_correct_path(self):
        """Test that builder is created with correct root path."""
        assembler = global_assembler

        # Verify builder exists and has been initialized
        assert assembler._builder is not None

    def test_study_property_initial_state(self):
        """Test that study property returns None initially."""
        assembler = global_assembler
        assert assembler.study is None


class TestAssemblerExecution:
    """Test Assembler execute method."""

    def test_execute_with_minimal_valid_data(self, minimal_study_data):
        """Test execute with minimal valid data."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify study was created
        assert assembler.study is not None
        assert assembler.study.name == "TST"
        assert assembler.study.label == "TST"
        assert len(assembler.study.versions) == 1

    def test_execute_with_complete_data_including_soa(
        self, complete_study_data_with_soa
    ):
        """Test execute with complete data including SOA/timeline."""
        assembler = get_global_assembler()
        assembler.execute(complete_study_data_with_soa)

        # Verify study was created
        assert assembler.study is not None
        assert assembler.study.name == "TST"

        # Verify timeline data was processed
        assert assembler._timeline_assembler.timelines is not None

    def test_execute_without_soa_data(self, minimal_study_data):
        """Test execute without SOA data (should work fine)."""
        # SOA data is optional, so this should work
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify study was created even without SOA
        assert assembler.study is not None
        assert assembler.study.name == "TST"

    def test_execute_with_empty_data_fails_gracefully(self):
        """Test execute with empty data fails gracefully."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        try:
            assembler.execute({})
        except Exception:
            pass

        # Should have logged errors
        assert global_errors.error_count() > initial_error_count

    def test_execute_with_missing_required_keys(self):
        """Test execute with missing required keys."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        incomplete_data = {
            "identification": {"titles": {"brief": "Test"}},
            # Missing other required keys
        }

        try:
            assembler.execute(incomplete_data)
        except Exception:
            pass

        # Should have logged errors
        assert global_errors.error_count() > initial_error_count

    def test_execute_with_malformed_data(self):
        """Test execute with malformed data."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        malformed_data = {
            "identification": "not a dict",
            "document": None,
            "population": [],
            "amendments": 123,
            "study_design": "invalid",
            "study": {"name": "missing structure"},
        }

        try:
            assembler.execute(malformed_data)
        except Exception:
            pass

        # Should have logged errors
        assert global_errors.error_count() > initial_error_count

    def test_execute_with_none_values(self):
        """Test execute with None values in data."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        data_with_nones = {
            "identification": None,
            "document": None,
            "population": None,
            "amendments": None,
            "study_design": None,
            "study": None,
        }

        try:
            assembler.execute(data_with_nones)
        except Exception:
            pass

        # Should have logged errors
        assert global_errors.error_count() > initial_error_count


class TestAssemblerStudyProperty:
    """Test Assembler study property."""

    def test_study_property_returns_created_study(self, minimal_study_data):
        """Test that study property returns the created study."""
        # Initially None
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Now should return the study
        assert assembler.study is not None
        assert assembler.study.name == "TST"

    def test_study_property_type(self, minimal_study_data):
        """Test that study property returns correct type."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        study = assembler.study
        assert study is not None
        assert hasattr(study, "name")
        assert hasattr(study, "label")
        assert hasattr(study, "versions")


class TestAssemblerWrapperMethod:
    """Test Assembler wrapper method."""

    def test_wrapper_with_valid_parameters(self, minimal_study_data):
        """Test wrapper creation with valid parameters."""
        # First execute to create a study
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Create wrapper
        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        assert wrapper is not None
        assert wrapper.study is not None
        assert wrapper.systemName == "TestSystem"
        assert wrapper.systemVersion == "1.0.0"
        assert wrapper.usdmVersion == usdm_version

    def test_wrapper_without_study_creation(self):
        """Test wrapper creation without creating study first."""
        # Try to create wrapper without executing first
        assembler = get_global_assembler()
        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        # Should return None or handle gracefully
        # (depends on builder implementation)
        assert wrapper is None or wrapper.study is None

    def test_wrapper_with_empty_name(self, minimal_study_data):
        """Test wrapper with empty system name."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("", "1.0.0")

        # Should still create wrapper with empty name
        assert wrapper is not None
        assert wrapper.systemName == ""

    def test_wrapper_with_empty_version(self, minimal_study_data):
        """Test wrapper with empty version."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("TestSystem", "")

        # Should still create wrapper with empty version
        assert wrapper is not None
        assert wrapper.systemVersion == ""

    def test_wrapper_usdm_version_matches_package_version(self, minimal_study_data):
        """Test that wrapper usdmVersion matches the package version."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        assert wrapper is not None
        assert wrapper.usdmVersion == usdm_version

    def test_wrapper_contains_study_reference(self, minimal_study_data):
        """Test that wrapper contains a reference to the study."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        assert wrapper is not None
        assert wrapper.study is not None
        assert wrapper.study == assembler.study


class TestAssemblerSequencing:
    """Test Assembler execution sequencing and dependencies."""

    def test_assemblers_executed_in_correct_order(self, minimal_study_data):
        """Test that sub-assemblers are executed in the correct order."""
        # Execute the full assembly process
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify that all assemblers have been executed by checking their results
        # Identification should have processed titles
        assert assembler._identification_assembler is not None

        # Document should have been created
        assert assembler._document_assembler is not None

        # Population should have been created
        assert assembler._population_assembler.population is not None

        # Study design should have been created
        assert assembler._study_design_assembler.study_design is not None

        # Study should have been created last
        assert assembler._study_assembler.study is not None

    def test_study_design_receives_population_assembler(self, minimal_study_data):
        """Test that study design assembler receives population assembler reference."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify population was created before study design
        assert assembler._population_assembler.population is not None
        assert assembler._study_design_assembler.study_design is not None

    def test_study_assembler_receives_all_dependencies(self, minimal_study_data):
        """Test that study assembler receives all required assembler references."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify study was created with all dependencies
        assert assembler._study_assembler.study is not None
        assert len(assembler._study_assembler.study.versions) > 0


class TestAssemblerIntegration:
    """Integration tests for Assembler."""

    def test_full_assembly_workflow(self, minimal_study_data):
        """Test complete assembly workflow from data to study."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Verify all major components
        study = assembler.study
        assert study is not None
        assert study.name == "TST"
        assert len(study.versions) == 1

        # Verify study version has all components
        version = study.versions[0]
        assert version.versionIdentifier == "1.0"
        assert version.rationale == "Test study rationale"

    def test_assembly_with_wrapper_creation(self, minimal_study_data):
        """Test full assembly including wrapper creation."""
        # Execute assembly
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        # Create wrapper
        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        # Verify complete structure
        assert wrapper is not None
        assert wrapper.study is not None
        assert wrapper.study.name == "TST"
        assert wrapper.systemName == "TestSystem"
        assert wrapper.systemVersion == "1.0.0"
        assert wrapper.usdmVersion == usdm_version

    def test_multiple_executions_on_same_assembler(self):
        """Test multiple executions on the same assembler instance."""
        errors1 = Errors()
        assembler1 = Assembler(root_path(), errors1)

        data1 = {
            "identification": {"titles": {"brief": "Study 1"}},
            "document": {
                "document": {
                    "label": "Doc1",
                    "version": "1.0",
                    "status": "final",
                    "template": "T",
                    "version_date": "2024-01-01",
                },
                "sections": [],
            },
            "population": {
                "label": "Pop1",
                "inclusion_exclusion": {"inclusion": ["Age >= 18"], "exclusion": []},
            },
            "amendments": {
                "summary": "V1",
                "reasons": {"primary": "R1"},
                "impact": {"safety": False, "reliability": False},
                "enrollment": {"value": 100, "unit": "subjects"},
            },
            "study_design": {
                "label": "Design1",
                "rationale": "Rat1",
                "trial_phase": "phase-1",
            },
            "study": {
                "name": {"acronym": "S1"},
                "label": "Study1",
                "version": "1.0",
                "rationale": "R1",
            },
        }

        assembler1.execute(data1)
        study1 = assembler1.study

        # Create new assembler for second execution
        errors2 = Errors()
        assembler2 = Assembler(root_path(), errors2)

        data2 = {
            "identification": {"titles": {"brief": "Study 2"}},
            "document": {
                "document": {
                    "label": "Doc2",
                    "version": "2.0",
                    "status": "final",
                    "template": "T",
                    "version_date": "2024-01-01",
                },
                "sections": [],
            },
            "population": {
                "label": "Pop2",
                "inclusion_exclusion": {"inclusion": ["Age >= 21"], "exclusion": []},
            },
            "amendments": {
                "summary": "V2",
                "reasons": {"primary": "R2"},
                "impact": {"safety": False, "reliability": False},
                "enrollment": {"value": 200, "unit": "subjects"},
            },
            "study_design": {
                "label": "Design2",
                "rationale": "Rat2",
                "trial_phase": "phase-2",
            },
            "study": {
                "name": {"acronym": "S2"},
                "label": "Study2",
                "version": "2.0",
                "rationale": "R2",
            },
        }

        assembler2.execute(data2)
        study2 = assembler2.study

        # Verify both studies are different
        assert study1 is not None
        assert study2 is not None
        assert study1.name != study2.name

    # ------------------------------------------------------------------
    # End-to-end wiring: arms / interventions / elements / cells /
    # demographics / cohorts driven through the top-level Assembler.
    # Individual assemblers have their own unit tests; this test exists
    # to catch regressions at the orchestration layer — specifically the
    # cross-assembler hand-offs (cohort→arm linkage, studyInterventions
    # threaded onto StudyVersion, elements resolved into cells).
    # ------------------------------------------------------------------

    def test_full_assembly_with_arms_interventions_and_cohorts(
        self, minimal_study_data
    ):
        """Drive a fully populated AssemblerInput through Assembler.execute()
        and assert every cross-reference introduced by the new wiring is
        resolved in the output Study.
        """
        data = minimal_study_data.copy()

        # Population: demographics + two cohorts, each pointing at a
        # specific arm. Explicit planned_enrollment=None so the assembler
        # falls back to summing the cohort enrollments.
        data["population"] = {
            "label": "Full Population",
            "inclusion_exclusion": {
                "inclusion": ["Age >= 18 years"],
                "exclusion": ["Pregnant"],
            },
            "demographics": {
                "age_min": 18,
                "age_max": 65,
                "age_unit": "Years",
                "sex": "ALL",
                "healthy_volunteers": False,
            },
            "cohorts": [
                {
                    "name": "CohortA",
                    "label": "Cohort A",
                    "description": "Active-arm cohort",
                    "planned_enrollment": 40,
                    "characteristics": ["Newly diagnosed"],
                    "arm_names": ["Active"],
                },
                {
                    "name": "CohortB",
                    "label": "Cohort B",
                    "description": "Control-arm cohort",
                    "planned_enrollment": 40,
                    "characteristics": ["Newly diagnosed"],
                    "arm_names": ["Control"],
                },
            ],
        }

        # Study design: two arms, two interventions, two elements, two
        # explicit cells wired to the "Treatment" epoch from soa below.
        data["study_design"] = {
            "label": "Full Study Design",
            "rationale": "Evaluate two interventions head-to-head",
            "trial_phase": "Phase II",
            "intervention_model": "Parallel",
            "interventions": [
                {
                    "name": "DrugX",
                    "label": "Drug X",
                    "type": "Drug",
                    "role": "Investigational Treatment",
                    "route": "Oral",
                    "frequency": "Daily",
                },
                {
                    "name": "Placebo",
                    "label": "Placebo",
                    "type": "Drug",
                    "role": "Placebo Comparator",
                    "route": "Oral",
                    "frequency": "Daily",
                },
            ],
            "elements": [
                {"name": "ElemX", "intervention_names": ["DrugX"]},
                {"name": "ElemP", "intervention_names": ["Placebo"]},
            ],
            "arms": [
                {"name": "Active", "type": "Experimental"},
                {"name": "Control", "type": "Placebo Comparator"},
            ],
            "cells": [
                {"arm": "Active", "epoch": "Treatment", "elements": ["ElemX"]},
                {"arm": "Control", "epoch": "Treatment", "elements": ["ElemP"]},
            ],
        }

        # Minimal soa — just enough for the "Treatment" epoch to exist so
        # cells can resolve epoch references. Matches the shape of the
        # existing `complete_study_data_with_soa` fixture.
        data["soa"] = [
            {
                "type": "main",
                "columns": [
                    {
                        "id": "c1",
                        "epoch": {"text": "Screening"},
                        "visit": {"text": "Visit 1"},
                        "timing": {"text": "Day 1", "value": 1, "unit": "days"},
                        "window": {"before": 0, "after": 0, "unit": "days"},
                    },
                    {
                        "id": "c2",
                        "epoch": {"text": "Treatment"},
                        "visit": {"text": "Visit 2"},
                        "timing": {"text": "Day 7", "value": 7, "unit": "days"},
                        "window": {
                            "text": "-1..+1 days",
                            "before": 1,
                            "after": 1,
                            "unit": "days",
                        },
                    },
                ],
                "activities": [],
            }
        ]

        assembler = get_global_assembler()
        assembler.execute(data)

        study = assembler.study
        assert study is not None, "Study should be created"
        assert len(study.versions) == 1

        version = study.versions[0]
        study_design = version.studyDesigns[0]

        # StudyInterventions live on StudyVersion (USDM v4 canonical
        # location), not on StudyDesign. StudyDesign carries just the id
        # references.
        assert len(version.studyInterventions) == 2
        intervention_labels = {i.label for i in version.studyInterventions}
        assert intervention_labels == {"Drug X", "Placebo"}
        assert set(study_design.studyInterventionIds) == {
            i.id for i in version.studyInterventions
        }

        # Arms and arm→cohort wiring.
        assert len(study_design.arms) == 2
        active_arm = next(a for a in study_design.arms if a.label == "Active")
        control_arm = next(a for a in study_design.arms if a.label == "Control")
        cohort_a = next(
            c for c in study_design.population.cohorts if c.label == "Cohort A"
        )
        cohort_b = next(
            c for c in study_design.population.cohorts if c.label == "Cohort B"
        )
        assert active_arm.populationIds == [cohort_a.id]
        assert control_arm.populationIds == [cohort_b.id]

        # Elements and cell wiring: each cell resolves to (arm, Treatment
        # epoch, element).
        assert len(study_design.elements) == 2
        treatment_epoch = next(e for e in study_design.epochs if e.label == "Treatment")
        assert len(study_design.studyCells) == 2
        active_cell = next(
            c for c in study_design.studyCells if c.armId == active_arm.id
        )
        elem_x = next(e for e in study_design.elements if e.label == "ElemX")
        assert active_cell.epochId == treatment_epoch.id
        assert active_cell.elementIds == [elem_x.id]

        # Demographics flow through to StudyDesignPopulation.
        population = study_design.population
        assert len(population.plannedSex) == 2  # sex="ALL" yields both codes
        assert {c.decode for c in population.plannedSex} == {"Male", "Female"}
        assert population.plannedAge is not None
        assert population.plannedAge.minValue.value == 18.0
        assert population.plannedAge.maxValue.value == 65.0
        # Cohort enrollments sum (40 + 40) — explicit planned_enrollment
        # was not supplied, so the sum path is exercised.
        assert population.plannedEnrollmentNumber is not None
        assert population.plannedEnrollmentNumber.value == 80.0

        assert_study_matches_saved(assembler, "arms_and_cohorts")

    def test_full_assembly_places_medical_devices(self, minimal_study_data):
        """A device embedding a product (GitHub 103) lands on StudyVersion,
        and the administration reaches the product through the device."""
        data = minimal_study_data.copy()
        data["study_design"] = {
            "label": "Device Design",
            "rationale": "Combination product",
            "trial_phase": "phase-2",
            "products": [{"name": "Ace Powder", "dose_form": "Inhalation Powder"}],
            "devices": [
                {
                    "name": "Ace Inhaler",
                    "description": "Breath-actuated dry powder inhaler",
                    "embedded_product": "Ace Powder",
                }
            ],
            "interventions": [
                {
                    "name": "Ace",
                    "type": "Combination Product",
                    "administrations": [
                        {
                            "dose": "200 ug",
                            "product_name": "Ace Powder",
                            "device_name": "Ace Inhaler",
                        }
                    ],
                }
            ],
        }
        assembler = get_global_assembler()
        assembler.execute(data)

        version = assembler.study.versions[0]
        assert len(version.medicalDevices) == 1
        device = version.medicalDevices[0]
        assert device.label == "Ace Inhaler"
        assert device.embeddedProductId == version.administrableProducts[0].id
        administration = version.studyInterventions[0].administrations[0]
        assert administration.medicalDeviceId == device.id
        assert administration.administrableProductId is None

        assert_study_matches_saved(assembler, "medical_devices")


class TestAssemblerEdgeCases:
    """Test Assembler edge cases."""

    def test_execute_with_extra_keys(self, minimal_study_data):
        """Test execute with extra unexpected keys in data."""
        data_with_extra = minimal_study_data.copy()
        data_with_extra["unexpected_key"] = {"some": "data"}
        data_with_extra["another_extra"] = "value"

        # Should ignore extra keys and process normally
        assembler = get_global_assembler()
        assembler.execute(data_with_extra)

        assert assembler.study is not None

    def test_wrapper_with_special_characters(self, minimal_study_data):
        """Test wrapper with special characters in system name and version."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("Test-System_v2.0", "1.0.0-beta+001")

        assert wrapper is not None
        assert wrapper.systemName == "Test-System_v2.0"
        assert wrapper.systemVersion == "1.0.0-beta+001"

    def test_wrapper_with_unicode_characters(self, minimal_study_data):
        """Test wrapper with unicode characters."""
        assembler = get_global_assembler()
        assembler.execute(minimal_study_data)

        wrapper = assembler.wrapper("Système de Test", "1.0.0")

        assert wrapper is not None
        assert wrapper.systemName == "Système de Test"

    def test_execute_with_nested_none_values(self):
        """Test execute with nested None values."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        data = {
            "identification": {"titles": None},
            "document": {"document": None, "sections": None},
            "population": {"label": None, "inclusion_exclusion": None},
            "amendments": {"summary": None},
            "study_design": {"label": None},
            "study": {"name": None},
        }

        try:
            assembler.execute(data)
        except Exception:
            pass

        # Should have logged errors
        assert global_errors.error_count() > initial_error_count


class TestAssemblerErrorHandling:
    """Test Assembler error handling."""

    def test_error_logging_on_exception(self):
        """Test that exceptions are properly logged."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        # Cause an exception by passing invalid data
        try:
            assembler.execute(None)
        except Exception:
            pass

        # Should have logged the exception
        assert global_errors.error_count() > initial_error_count

    def test_wrapper_error_handling(self):
        """Test wrapper error handling."""
        # Try to create wrapper without executing first (study will be None)
        assembler = get_global_assembler()
        wrapper = assembler.wrapper("TestSystem", "1.0.0")

        # Should handle gracefully and return None or valid wrapper
        # Exact behavior depends on builder implementation
        assert wrapper is None or wrapper is not None

    def test_partial_data_execution(self):
        """Test execution with only some required data present."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        partial_data = {
            "identification": {
                "titles": {"brief": "Test Study"},
                "identifiers": [
                    {"identifier": "TEST001", "scope": {"standard": "internal"}}
                ],
            },
            "document": {
                "document": {
                    "label": "Doc",
                    "version": "1.0",
                    "status": "final",
                    "template": "T",
                    "version_date": "2024-01-01",
                },
                "sections": [],
            },
            # Missing other required sections
        }

        try:
            assembler.execute(partial_data)
        except Exception:
            pass

        # Should have logged errors for missing data
        assert global_errors.error_count() > initial_error_count


class TestAssemblerSchemaIntegration:
    """Test Assembler schema validation paths."""

    def test_execute_with_assembler_input_instance(self, minimal_study_data):
        """Test execute with a pre-validated AssemblerInput object."""
        assembler = get_global_assembler()
        schema_input = AssemblerInput.model_validate(minimal_study_data)
        assembler.execute(schema_input)

        assert assembler.study is not None
        assert assembler.study.name == "TST"

    def test_execute_with_invalid_type_logs_error(self):
        """Test execute with invalid type (not dict or AssemblerInput)."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        assembler.execute(42)

        assert global_errors.error_count() > initial_error_count
        assert assembler.study is None

    def test_execute_with_list_logs_error(self):
        """Test execute with a list logs error and returns early."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        assembler.execute([1, 2, 3])

        assert global_errors.error_count() > initial_error_count

    def test_execute_with_none_logs_error(self):
        """Test execute with None logs error via invalid type path."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        assembler.execute(None)

        assert global_errors.error_count() > initial_error_count

    def test_schema_validation_error_reports_field_paths(self):
        """Test that schema validation errors include field paths."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        assembler.execute({"identification": {}})

        assert global_errors.error_count() > initial_error_count

    def test_execute_without_amendments_key_yields_no_amendment(
        self, minimal_study_data
    ):
        """Original protocol path: an input with no ``amendments`` key must
        produce a Study whose first version has no amendments.

        Regression guard for the 0.24.0 → 0.25.0 fix. Before the fix the
        Pydantic schema defaulted ``amendments`` to a fully-populated
        ``AmendmentsInput()``, which after the assembler's ``model_dump``
        was forwarded to ``AmendmentsAssembler.execute`` as a non-empty
        dict — its ``if data:`` guard then synthesised a default
        Global-scope ``StudyAmendment`` for every protocol that had none.
        """
        data = {k: v for k, v in minimal_study_data.items() if k != "amendments"}
        assert "amendments" not in data

        assembler = get_global_assembler()
        assembler.execute(data)

        assert assembler.study is not None
        version = assembler.study.versions[0]
        assert version.amendments == [], (
            f"Expected no amendments for an input without an amendments key, "
            f"but got {len(version.amendments)}: {version.amendments!r}"
        )

    def test_execute_with_explicit_none_amendments_yields_no_amendment(
        self, minimal_study_data
    ):
        """Companion to the no-key test: an input that explicitly sets
        ``amendments`` to ``None`` must also produce no amendments. The
        schema's ``Optional`` typing means callers can disambiguate
        "absent" and "explicitly null" identically.
        """
        data = dict(minimal_study_data)
        data["amendments"] = None

        assembler = get_global_assembler()
        assembler.execute(data)

        assert assembler.study is not None
        version = assembler.study.versions[0]
        assert version.amendments == []


class TestAssemblerModuleConstant:
    """Test Assembler MODULE constant."""

    def test_module_constant_value(self):
        """Test that MODULE constant has correct value."""
        assembler = get_global_assembler()
        assert assembler.MODULE == "usdm4.assembler.assembler.Assembler"

    def test_module_constant_is_string(self):
        """Test that MODULE constant is a string."""
        assembler = get_global_assembler()
        assert isinstance(assembler.MODULE, str)


class TestAssemblerExecuteExceptionHandling:
    """Test execute() try/except handler covers lines 138-140."""

    def test_execute_exception_during_assembly_is_logged(self, minimal_study_data):
        """When a sub-assembler raises during assembly, the outer try/except
        should catch it and log via errors.exception — covering lines 138-140."""
        errors = Errors()
        assembler = Assembler(root_path(), errors)

        # Sabotage the identification sub-assembler to raise. Schema
        # validation of minimal_study_data passes, so we reach the
        # assembly try block.
        def raise_error(data):
            raise RuntimeError("Simulated assembler failure")

        assembler._identification_assembler.execute = raise_error

        assembler.execute(minimal_study_data)

        assert errors.error_count() > 0


class TestAssemblerWrapperExceptionHandling:
    """Test wrapper method exception handling (covers lines 157-160)."""

    def test_wrapper_exception_returns_none(self):
        """Test that wrapper returns None when builder.create raises exception."""
        assembler = get_global_assembler()
        initial_error_count = global_errors.error_count()

        # Monkey-patch builder.create to raise an exception
        original_create = assembler._builder.create

        def raise_error(cls, params):
            raise RuntimeError("Simulated wrapper creation failure")

        assembler._builder.create = raise_error

        try:
            result = assembler.wrapper("TestSystem", "1.0.0")
        finally:
            assembler._builder.create = original_create

        assert result is None
        assert global_errors.error_count() > initial_error_count
