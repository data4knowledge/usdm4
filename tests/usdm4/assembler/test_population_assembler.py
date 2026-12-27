import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.create_fails import create_fails
from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.characteristic import Characteristic
from usdm4.api.code import Code
from usdm4.api.eligibility_criterion import (
    EligibilityCriterion,
    EligibilityCriterionItem,
)
from usdm4.api.population_definition import StudyCohort, StudyDesignPopulation
from usdm4.api.quantity_range import Quantity
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema.population_schema import (
    InclusionExclusion,
    PopulationInput,
)
from usdm4.builder.builder import Builder


@pytest.fixture(scope="module")
def builder():
    """Create a Builder instance for testing."""
    return Builder(PACKAGE_ROOT, Errors())


@pytest.fixture
def errors():
    """Create an Errors instance for testing."""
    return Errors()


@pytest.fixture
def population_assembler(builder, errors):
    """Create a PopulationAssembler instance for testing."""
    builder.clear()  # Clear any existing cross-references to avoid conflicts
    return PopulationAssembler(builder, errors)


class TestPopulationAssembler:
    """Test suite for PopulationAssembler class."""

    def test_initialization_valid_builder_and_errors(self, builder, errors):
        """Test PopulationAssembler initialization with valid Builder and Errors instances."""
        assembler = PopulationAssembler(builder, errors)

        assert assembler._builder is builder
        assert assembler._errors is errors
        assert assembler._population is None
        assert assembler._cohorts == []
        assert assembler._ec_items == []
        assert assembler._eci_items == []
        assert (
            assembler.MODULE
            == "usdm4.assembler.population_assembler.PopulationAssembler"
        )

    def test_initialization_invalid_builder(self, errors):
        """Test PopulationAssembler initialization with invalid Builder instance."""
        # PopulationAssembler doesn't validate builder type at initialization
        # It will fail when methods are called on the invalid builder
        assembler = PopulationAssembler("not_a_builder", errors)
        assert assembler._builder == "not_a_builder"

    def test_initialization_invalid_errors(self, builder):
        """Test PopulationAssembler initialization with invalid Errors instance."""
        # PopulationAssembler doesn't validate errors type at initialization
        # It will fail when methods are called on the invalid errors object
        assembler = PopulationAssembler(builder, "not_errors")
        assert assembler._errors == "not_errors"

    def test_execute_valid_data_basic(self, population_assembler):
        """Test execute method with valid basic population data."""
        data = {
            "label": "Study Population",
            "inclusion_exclusion": {
                "inclusion": ["Age >= 18 years", "Signed informed consent"],
                "exclusion": ["Pregnancy", "Severe medical condition"],
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        # Check that population was created
        assert population_assembler.population is not None
        assert hasattr(population_assembler.population, "name")
        assert hasattr(population_assembler.population, "label")
        assert hasattr(population_assembler.population, "description")
        assert hasattr(population_assembler.population, "includesHealthySubjects")

        # Check population properties
        assert population_assembler.population.name == "STUDY-POPULATION"
        assert population_assembler.population.label == "Study Population"
        assert (
            population_assembler.population.description
            == "The study population, currently blank"
        )
        assert population_assembler.population.includesHealthySubjects is False

        # Check that criteria were created
        assert len(population_assembler._ec_items) == 4  # 2 inclusion + 2 exclusion
        assert len(population_assembler._eci_items) == 4  # 2 inclusion + 2 exclusion

    def test_execute_valid_data_empty_criteria(self, population_assembler):
        """Test execute method with valid data but empty inclusion/exclusion criteria."""
        data = {
            "label": "Empty Criteria Population",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population is not None
        assert population_assembler.population.name == "EMPTY-CRITERIA-POPULATION"
        assert population_assembler.population.label == "Empty Criteria Population"
        assert len(population_assembler._ec_items) == 0
        assert len(population_assembler._eci_items) == 0

    def test_execute_valid_data_single_word_label(self, population_assembler):
        """Test execute method with single word label."""
        data = {
            "label": "Population",
            "inclusion_exclusion": {"inclusion": ["Adult"], "exclusion": []},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population.name == "POPULATION"
        assert population_assembler.population.label == "Population"

    def test_execute_valid_data_complex_label(self, population_assembler):
        """Test execute method with complex label containing special characters."""
        data = {
            "label": "Phase II/III Study Population",
            "inclusion_exclusion": {
                "inclusion": ["Eligible patients"],
                "exclusion": [],
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population.name == "PHASE-II/III-STUDY-POPULATION"
        assert population_assembler.population.label == "Phase II/III Study Population"

    @pytest.mark.parametrize("label", ["", "  "])
    def test_no_label_takes_a_default_name(self, population_assembler, errors, label):
        """The name comes from the label, and a population must have one."""
        population_assembler.execute(PopulationInput(label=label))
        population = population_assembler.population
        assert (population.name, population.label) == ("POPULATION", None)
        assert "No label stated; the name 'POPULATION' is used" in [
            e["message"] for e in errors.to_dict(Errors.WARNING)
        ]

    def test_execute_empty_strings(self, population_assembler):
        """Test execute method with empty string criteria."""
        data = {
            "label": "Test Population",
            "inclusion_exclusion": {
                "inclusion": ["", "Valid criterion"],
                "exclusion": ["Valid exclusion", ""],
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        # Should create population and criteria, including empty strings
        assert population_assembler.population is not None
        assert len(population_assembler._ec_items) == 4
        assert len(population_assembler._eci_items) == 4

    def test_population_property(self, population_assembler):
        """Test population property getter."""
        # Initially None
        assert population_assembler.population is None

        # After successful execution
        data = {
            "label": "Test Population",
            "inclusion_exclusion": {"inclusion": ["Age >= 18"], "exclusion": []},
        }
        population_assembler.execute(PopulationInput.model_validate(data))

        population = population_assembler.population
        assert population is not None
        assert hasattr(population, "instanceType")

    def test_criteria_items_property(self, population_assembler):
        """Test criteria_items property getter."""
        # Initially empty
        assert population_assembler.criteria_items == []

        # After successful execution
        data = {
            "label": "Test Population",
            "inclusion_exclusion": {
                "inclusion": ["Age >= 18", "Signed consent"],
                "exclusion": ["Pregnancy"],
            },
        }
        population_assembler.execute(PopulationInput.model_validate(data))

        criteria_items = population_assembler.criteria_items
        assert len(criteria_items) == 3
        for item in criteria_items:
            assert hasattr(item, "instanceType")

    def test_ie_method_inclusion_only(self, population_assembler):
        """Test _ie method with inclusion criteria only."""
        criteria = {"inclusion": ["Age >= 18", "Signed consent"], "exclusion": []}

        population_assembler._ie(InclusionExclusion(**criteria))

        assert len(population_assembler._ec_items) == 2
        assert len(population_assembler._eci_items) == 2

        # Check inclusion criteria naming
        for i, ec_item in enumerate(population_assembler._ec_items):
            assert ec_item.name == f"INC{i + 1}"
            assert "Inclusion" in ec_item.label

    def test_ie_method_exclusion_only(self, population_assembler):
        """Test _ie method with exclusion criteria only."""
        criteria = {"inclusion": [], "exclusion": ["Pregnancy", "Severe illness"]}

        population_assembler._ie(InclusionExclusion(**criteria))

        assert len(population_assembler._ec_items) == 2
        assert len(population_assembler._eci_items) == 2

        # Check exclusion criteria naming
        for i, ec_item in enumerate(population_assembler._ec_items):
            assert ec_item.name == f"EXC{i + 1}"
            assert "Exclusion" in ec_item.label

    def test_ie_method_both_inclusion_and_exclusion(self, population_assembler):
        """Test _ie method with both inclusion and exclusion criteria."""
        criteria = {
            "inclusion": ["Age >= 18"],
            "exclusion": ["Pregnancy", "Severe illness"],
        }

        population_assembler._ie(InclusionExclusion(**criteria))

        assert len(population_assembler._ec_items) == 3
        assert len(population_assembler._eci_items) == 3

        # Check that inclusion comes first, then exclusion
        assert population_assembler._ec_items[0].name == "INC1"
        assert population_assembler._ec_items[1].name == "EXC1"
        assert population_assembler._ec_items[2].name == "EXC2"

    def test_collection_method_inclusion(self, population_assembler):
        """Test _collection method for inclusion criteria."""
        criteria = ["Age >= 18", "Signed informed consent"]

        population_assembler._collection(criteria, "C25532", "INC", "Inclusion")

        assert len(population_assembler._ec_items) == 2
        assert len(population_assembler._eci_items) == 2

        # Check first criterion
        assert population_assembler._ec_items[0].name == "INC1"
        assert population_assembler._ec_items[0].label == "Inclusion criterion 1 "
        assert population_assembler._ec_items[0].identifier == "1"

        # Check first criterion item
        assert population_assembler._eci_items[0].name == "INC-I1"
        assert population_assembler._eci_items[0].label == "Inclusion item 1 "
        assert population_assembler._eci_items[0].text == "Age >= 18"

    def test_collection_method_exclusion(self, population_assembler):
        """Test _collection method for exclusion criteria."""
        criteria = ["Pregnancy"]

        population_assembler._collection(criteria, "C25370", "EXC", "Exclusion")

        assert len(population_assembler._ec_items) == 1
        assert len(population_assembler._eci_items) == 1

        # Check criterion
        assert population_assembler._ec_items[0].name == "EXC1"
        assert population_assembler._ec_items[0].label == "Exclusion criterion 1 "
        assert population_assembler._ec_items[0].identifier == "1"

        # Check criterion item
        assert population_assembler._eci_items[0].name == "EXC-I1"
        assert population_assembler._eci_items[0].label == "Exclusion item 1 "
        assert population_assembler._eci_items[0].text == "Pregnancy"

    def test_collection_method_empty_list(self, population_assembler):
        """Test _collection method with empty criteria list."""
        criteria = []

        population_assembler._collection(criteria, "C25532", "INC", "Inclusion")

        assert len(population_assembler._ec_items) == 0
        assert len(population_assembler._eci_items) == 0

    def test_multiple_executions_state_management(self, population_assembler):
        """Test that multiple executions properly manage internal state."""
        # First execution
        data1 = {
            "label": "Population 1",
            "inclusion_exclusion": {"inclusion": ["Age >= 18"], "exclusion": []},
        }
        population_assembler.execute(PopulationInput.model_validate(data1))

        first_population = population_assembler.population
        first_criteria_count = len(population_assembler._ec_items)

        # Second execution should not clear previous state
        data2 = {
            "label": "Population 2",
            "inclusion_exclusion": {
                "inclusion": ["Age >= 21"],
                "exclusion": ["Pregnancy"],
            },
        }
        population_assembler.execute(PopulationInput.model_validate(data2))

        # Should have new population but accumulated criteria
        assert population_assembler.population != first_population
        assert population_assembler.population.label == "Population 2"
        assert len(population_assembler._ec_items) > first_criteria_count

    def test_builder_integration_no_mocking(self, population_assembler):
        """Test that Builder class is used without mocking."""
        data = {
            "label": "Integration Test Population",
            "inclusion_exclusion": {"inclusion": ["Test criterion"], "exclusion": []},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        # Verify actual Builder was used by checking created objects
        assert population_assembler.population is not None
        assert isinstance(population_assembler.population, StudyDesignPopulation)
        assert len(population_assembler._ec_items) == 1
        assert isinstance(population_assembler._ec_items[0], EligibilityCriterion)
        assert len(population_assembler._eci_items) == 1
        assert isinstance(population_assembler._eci_items[0], EligibilityCriterionItem)

    def test_inheritance_from_base_assembler(self, population_assembler):
        """Test that PopulationAssembler properly inherits from BaseAssembler."""
        # Test that inherited methods are available
        assert hasattr(population_assembler, "_label_to_name")

        # Test _label_to_name method
        result = population_assembler._label_to_name("Test Label")
        assert result == "TEST-LABEL"

    def test_edge_case_very_long_criteria_list(self, population_assembler):
        """Test handling of very long criteria lists."""
        long_inclusion = [f"Inclusion criterion {i}" for i in range(100)]
        long_exclusion = [f"Exclusion criterion {i}" for i in range(50)]

        data = {
            "label": "Long Criteria Population",
            "inclusion_exclusion": {
                "inclusion": long_inclusion,
                "exclusion": long_exclusion,
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population is not None
        assert len(population_assembler._ec_items) == 150
        assert len(population_assembler._eci_items) == 150

    def test_edge_case_unicode_criteria(self, population_assembler):
        """Test handling of Unicode characters in criteria."""
        data = {
            "label": "Unicode Population",
            "inclusion_exclusion": {
                "inclusion": ["Âge ≥ 18 années", "Consentement éclairé signé"],
                "exclusion": ["Grossesse", "Maladie grave"],
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population is not None
        assert len(population_assembler._ec_items) == 4

        # Check that Unicode text is preserved
        unicode_texts = [item.text for item in population_assembler._eci_items]
        assert "Âge ≥ 18 années" in unicode_texts
        assert "Consentement éclairé signé" in unicode_texts

    def test_edge_case_very_long_label(self, population_assembler):
        """Test handling of very long population labels."""
        long_label = "A" * 1000  # Very long label

        data = {
            "label": long_label,
            "inclusion_exclusion": {"inclusion": ["Test"], "exclusion": []},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        assert population_assembler.population is not None
        assert population_assembler.population.label == long_label
        assert (
            population_assembler.population.name == "A" * 1000
        )  # Should handle long names

    def test_cdisc_code_integration(self, population_assembler):
        """Test integration with CDISC code creation."""
        data = {
            "label": "CDISC Test Population",
            "inclusion_exclusion": {
                "inclusion": ["Test inclusion"],
                "exclusion": ["Test exclusion"],
            },
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        # Check that CDISC codes were properly created and assigned
        inclusion_criterion = None
        exclusion_criterion = None

        for criterion in population_assembler._ec_items:
            if criterion.name.startswith("INC"):
                inclusion_criterion = criterion
            elif criterion.name.startswith("EXC"):
                exclusion_criterion = criterion

        assert inclusion_criterion is not None
        assert exclusion_criterion is not None
        assert hasattr(inclusion_criterion, "category")
        assert hasattr(exclusion_criterion, "category")
        assert isinstance(inclusion_criterion.category, Code)
        assert isinstance(exclusion_criterion.category, Code)


# ---------------------------------------------------------------------------
# Scope C — demographics + cohorts wiring
# ---------------------------------------------------------------------------


class TestPopulationAssemblerWiring:
    """Integration tests covering the demographics + cohorts wiring."""

    def test_full_demographics_and_two_cohorts(self, population_assembler):
        """Demographics + cohorts produce populated plannedSex / plannedAge /
        plannedEnrollmentNumber / cohorts."""
        data = {
            "label": "Adult Population",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            "demographics": {
                "age_min": 18,
                "age_max": 65,
                "age_unit": "Years",
                "sex": "ALL",
                "healthy_volunteers": False,
            },
            "cohorts": [
                {
                    "name": "Naive",
                    "planned_enrollment": 40,
                    "characteristics": ["treatment-naive"],
                    "arm_names": ["Active"],
                },
                {
                    "name": "Experienced",
                    "planned_enrollment": 60,
                    "characteristics": ["prior-treatment"],
                    "arm_names": ["Active"],
                },
            ],
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        population = population_assembler.population
        assert population is not None
        assert population.includesHealthySubjects is False

        # plannedAge is a Range with min/max Quantities.
        assert population.plannedAge is not None
        assert population.plannedAge.minValue.value == 18.0
        assert population.plannedAge.maxValue.value == 65.0

        # Sex = "ALL" → two entries.
        assert len(population.plannedSex) == 2

        # Two cohorts with per-cohort planned enrollment.
        assert len(population.cohorts) == 2
        assert population.cohorts[0].label == "Naive"
        assert population.cohorts[0].plannedEnrollmentNumber.value == 40.0
        assert population.cohorts[0].characteristics[0].text == "treatment-naive"

        # The input states no overall number, so there is none (DDF00133).
        assert population.plannedEnrollmentNumber is None

    def test_partial_demographics_sex_only(self, population_assembler):
        """sex-only demographics → plannedSex set, plannedAge = None."""
        data = {
            "label": "Female Only",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            "demographics": {"sex": "FEMALE"},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        population = population_assembler.population
        assert population is not None
        assert len(population.plannedSex) == 1
        assert population.plannedSex[0].code == "C16576"  # Female
        assert population.plannedAge is None
        # healthy_volunteers is False unless the input says otherwise.
        assert population.includesHealthySubjects is False

    def test_planned_enrollment_of_population_and_cohorts(self, population_assembler):
        """Both are kept when the input states both."""
        data = {
            "label": "Pop",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            "planned_enrollment": 999,
            "cohorts": [
                {"name": "C1", "planned_enrollment": 10},
                {"name": "C2", "planned_enrollment": 20},
            ],
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        population = population_assembler.population
        assert population.plannedEnrollmentNumber.value == 999.0
        numbers = [c.plannedEnrollmentNumber.value for c in population.cohorts]
        assert numbers == [10.0, 20.0]

    @staticmethod
    def _enrollment(population_assembler, planned, cohorts=()):
        data = {
            "label": "Pop",
            "planned_enrollment": planned,
            "cohorts": [
                {"name": f"C{i}", "planned_enrollment": number}
                for i, number in enumerate(cohorts)
            ],
        }
        population_assembler.execute(PopulationInput.model_validate(data))
        return population_assembler.population

    @pytest.mark.parametrize(
        "planned, limits",
        [({"maximum": 300}, (0, 300)), ({"minimum": 200, "maximum": 300}, (200, 300))],
    )
    def test_planned_enrollment_with_an_upper_limit(
        self, population_assembler, planned, limits
    ):  # GitHub 124
        number = self._enrollment(population_assembler, planned).plannedEnrollmentNumber
        assert number.instanceType == "Range"
        assert (number.minValue.value, number.maxValue.value) == limits
        assert number.minValue.unit is None and number.maxValue.unit is None
        assert number.isApproximate is False

    def test_planned_enrollment_of_cohorts_only(self, population_assembler):
        """Not added up on the population (DDF00133, GitHub 124)."""
        population = self._enrollment(population_assembler, None, [40, {"maximum": 60}])
        assert population.plannedEnrollmentNumber is None
        first, second = [c.plannedEnrollmentNumber for c in population.cohorts]
        assert first.value == 40
        assert second.maxValue.value == 60

    def test_raw_cohorts_exposed_for_cross_wiring(self, population_assembler):
        """raw_cohorts preserves arm_names for StudyDesignAssembler."""
        data = {
            "label": "Pop",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
            "cohorts": [
                {"name": "C1", "arm_names": ["A1", "A2"]},
            ],
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        raw = population_assembler.raw_cohorts
        assert len(raw) == 1
        assert raw[0].arm_names == ["A1", "A2"]

    def test_legacy_payload_without_demographics(self, population_assembler):
        """No demographics and no cohorts: both sexes, no healthy subjects,
        no age, enrollment or cohorts."""
        data = {
            "label": "Legacy Pop",
            "inclusion_exclusion": {"inclusion": [], "exclusion": []},
        }

        population_assembler.execute(PopulationInput.model_validate(data))

        population = population_assembler.population
        assert population is not None
        assert population.includesHealthySubjects is False
        assert [s.decode for s in population.plannedSex] == ["Female", "Male"]
        assert population.plannedAge is None
        assert population.plannedEnrollmentNumber is None
        assert population.cohorts == []
        assert population_assembler.raw_cohorts == []


# ----------------------------------------------------------------------
# Structured criteria (issue 45)
# ----------------------------------------------------------------------


class TestStructuredCriteria:
    def _execute(self, population_assembler, inclusion, exclusion=None):
        population_assembler.execute(
            PopulationInput.model_validate(
                {
                    "label": "Pop",
                    "inclusion_exclusion": {
                        "inclusion": inclusion,
                        "exclusion": exclusion or [],
                    },
                }
            )
        )
        return population_assembler

    def test_plain_strings_unchanged(self, population_assembler):
        pa = self._execute(population_assembler, ["Age >= 18", "Consent"], ["Pregnant"])
        criteria = pa.criteria
        assert [c.name for c in criteria] == ["INC1", "INC2", "EXC1"]
        assert [c.identifier for c in criteria] == ["1", "2", "1"]
        assert criteria[0].label == "Inclusion criterion 1 "
        assert [i.name for i in pa.criteria_items] == [
            "INC-I1",
            "INC-I2",
            "EXC-I1",
        ]

    def test_structured_criteria_honour_source_fields(self, population_assembler):
        pa = self._execute(
            population_assembler,
            [
                {
                    "identifier": "03",
                    "name": "IN03",
                    "label": "Reliable",
                    "description": "Reliability criterion",
                    "text": "Reliable participants",
                }
            ],
            [{"identifier": "07", "text": "Pregnant"}],
        )
        inc, exc = pa.criteria
        assert inc.name == "IN03"
        assert inc.identifier == "03"
        assert inc.label == "Reliable"
        assert inc.description == "Reliability criterion"
        assert pa.criteria_items[0].name == "IN03-I"
        assert pa.criteria_items[0].text == "Reliable participants"
        # Identifier honoured verbatim; generated name/label defaults kept.
        assert exc.name == "EXC1"
        assert exc.identifier == "07"
        assert exc.label == "Exclusion criterion 1 "

    def test_identifier_gaps_preserved(self, population_assembler):
        # M11: deleted criteria are not renumbered — gaps must survive.
        pa = self._execute(
            population_assembler,
            [
                {"identifier": "01", "text": "First"},
                {"identifier": "04", "text": "Fourth (2 and 3 deleted)"},
            ],
        )
        assert [c.identifier for c in pa.criteria] == ["01", "04"]

    def test_mixed_forms(self, population_assembler):
        pa = self._execute(
            population_assembler,
            ["Plain", {"identifier": "05", "text": "Structured"}],
        )
        assert [c.identifier for c in pa.criteria] == ["1", "05"]
        assert pa.criteria[0].criterionItemId == pa.criteria_items[0].id
        assert pa.criteria[1].criterionItemId == pa.criteria_items[1].id


# ----------------------------------------------------------------------
# Criterion next/previous chaining (issue 46)
# ----------------------------------------------------------------------


class TestCriterionOrdering:
    def _execute(self, population_assembler, inclusion, exclusion):
        population_assembler.execute(
            PopulationInput.model_validate(
                {
                    "label": "Pop",
                    "inclusion_exclusion": {
                        "inclusion": inclusion,
                        "exclusion": exclusion,
                    },
                }
            )
        )
        return population_assembler.criteria

    def test_categories_form_separate_chains(self, population_assembler):
        criteria = self._execute(population_assembler, ["A", "B", "C"], ["X", "Y"])
        inc = criteria[:3]
        exc = criteria[3:]

        # Inclusion chain: A -> B -> C.
        assert inc[0].previousId is None
        assert inc[0].nextId == inc[1].id
        assert inc[1].previousId == inc[0].id
        assert inc[1].nextId == inc[2].id
        assert inc[2].previousId == inc[1].id
        assert inc[2].nextId is None

        # Exclusion chain is independent: X -> Y, not linked to inclusion.
        assert exc[0].previousId is None
        assert exc[0].nextId == exc[1].id
        assert exc[1].previousId == exc[0].id
        assert exc[1].nextId is None

    def test_single_criterion_has_null_ends(self, population_assembler):
        criteria = self._execute(population_assembler, ["Only"], [])
        assert criteria[0].previousId is None
        assert criteria[0].nextId is None

    def test_structured_criteria_chain_in_input_order(self, population_assembler):
        # Chain order follows input order, not identifier order.
        criteria = self._execute(
            population_assembler,
            [
                {"identifier": "04", "text": "Fourth"},
                {"identifier": "01", "text": "First"},
            ],
            [],
        )
        assert criteria[0].identifier == "04"
        assert criteria[0].nextId == criteria[1].id
        assert criteria[1].previousId == criteria[0].id


# ----------------------------------------------------------------------
# Cohort-level eligibility criteria (issue 47)
# ----------------------------------------------------------------------


class TestCohortCriteria:
    def _execute(self, population_assembler, cohorts):
        population_assembler.execute(
            PopulationInput.model_validate(
                {
                    "label": "Main population",
                    "inclusion_exclusion": {
                        "inclusion": ["Pop inc"],
                        "exclusion": ["Pop exc"],
                    },
                    "cohorts": cohorts,
                }
            )
        )
        return population_assembler

    def test_cohort_criteria_attached_and_namespaced(self, population_assembler):
        pa = self._execute(
            population_assembler,
            [
                {
                    "name": "Cohort A",
                    "inclusion_exclusion": {
                        "inclusion": [{"identifier": "01", "text": "Part A healthy"}],
                        "exclusion": ["Part A exclusion"],
                    },
                }
            ],
        )
        cohort = pa.population.cohorts[0]
        by_id = {c.id: c for c in pa.criteria}
        names = [by_id[i].name for i in cohort.criterionIds]
        assert names == ["COHORT-A-INC1", "COHORT-A-EXC1"]
        assert by_id[cohort.criterionIds[0]].identifier == "01"
        # Items are namespaced too and registered design-wide.
        assert "COHORT-A-INC-I1" in [i.name for i in pa.criteria_items]

    def test_population_ids_exclude_cohort_criteria(self, population_assembler):
        pa = self._execute(
            population_assembler,
            [
                {
                    "name": "Cohort A",
                    "inclusion_exclusion": {
                        "inclusion": ["Part A only"],
                        "exclusion": [],
                    },
                }
            ],
        )
        population = pa.population
        cohort = population.cohorts[0]
        assert len(population.criterionIds) == 2  # pop inc + pop exc only
        assert set(population.criterionIds).isdisjoint(cohort.criterionIds)
        # All criteria (population + cohort) live in the design-wide list.
        assert len(pa.criteria) == 3

    def test_cohort_without_criteria_unchanged(self, population_assembler):
        pa = self._execute(population_assembler, [{"name": "Cohort B"}])
        assert pa.population.cohorts[0].criterionIds == []
        assert len(pa.criteria) == 2

    def test_cohort_chains_independent_of_population(self, population_assembler):
        pa = self._execute(
            population_assembler,
            [
                {
                    "name": "Cohort A",
                    "inclusion_exclusion": {
                        "inclusion": ["A1", "A2"],
                        "exclusion": [],
                    },
                }
            ],
        )
        by_id = {c.id: c for c in pa.criteria}
        cohort = pa.population.cohorts[0]
        first, second = [by_id[i] for i in cohort.criterionIds]
        # Cohort chain is self-contained.
        assert first.previousId is None
        assert first.nextId == second.id
        assert second.previousId == first.id
        assert second.nextId is None
        # Population inclusion chain untouched by cohort criteria.
        pop_inc = by_id[pa.population.criterionIds[0]]
        assert pop_inc.nextId is None


def _population(**overrides) -> PopulationInput:
    return PopulationInput.model_validate({"label": "Study Population", **overrides})


def _problems(population_assembler) -> list[str]:
    """The warnings and errors logged, without the informational entries."""
    return [
        e["message"] for e in population_assembler._errors.to_dict(level=Errors.WARNING)
    ]


def test_execute_failure_is_logged(population_assembler):
    """A population whose create raises is logged at the execute() boundary."""
    with create_fails(population_assembler._builder, StudyDesignPopulation):
        population_assembler.execute(_population())

    assert population_assembler.population is None
    [message] = _problems(population_assembler)
    assert message.startswith("Failed during creation of population")


def test_criterion_failure_is_logged(population_assembler):
    """A criterion that fails to build is logged and the rest still build."""
    with create_fails(population_assembler._builder, EligibilityCriterion, "INC1"):
        population_assembler.execute(
            _population(inclusion_exclusion={"inclusion": ["A", "B"]})
        )

    assert [c.name for c in population_assembler.criteria] == ["INC2"]
    assert population_assembler.population.criterionIds == [
        population_assembler.criteria[0].id
    ]
    [message] = _problems(population_assembler)
    assert message.startswith("Failed during creation of criterion 'A'")


def test_partial_age_range_min_only_logs_warning(population_assembler):
    data = _population(demographics={"age_min": 18, "age_unit": "Years"})
    population_assembler.execute(data)
    assert population_assembler.population is not None
    assert population_assembler._errors.count() >= 1
    # Range is present; missing max is open-ended (200 years)
    age_range = population_assembler.population.plannedAge
    assert age_range is not None
    assert age_range.minValue.value == 18.0
    assert age_range.maxValue.value == 200.0
    assert age_range.maxValue.unit.standardCode.decode == "Year"


def test_partial_age_range_max_only_logs_warning(population_assembler):
    data = _population(demographics={"age_max": 65, "age_unit": "Years"})
    population_assembler.execute(data)
    assert population_assembler.population is not None
    assert population_assembler._errors.count() >= 1
    # Range is present; missing min is open-ended (0 years)
    age_range = population_assembler.population.plannedAge
    assert age_range is not None
    assert age_range.minValue.value == 0.0
    assert age_range.maxValue.value == 65.0
    assert age_range.minValue.unit.standardCode.decode == "Year"


def _age_units(population_assembler):
    age_range = population_assembler.population.plannedAge
    return [
        bound.unit.standardCode.decode
        for bound in (age_range.minValue, age_range.maxValue)
    ]


def test_age_range_with_a_unit_for_each_bound(population_assembler):
    data = _population(
        demographics={
            "age_min": 6,
            "age_min_unit": "Months",
            "age_max": 17,
            "age_max_unit": "Years",
        }
    )
    population_assembler.execute(data)
    assert _age_units(population_assembler) == ["Month", "Year"]


def test_age_bound_without_its_own_unit_takes_the_range_unit(population_assembler):
    data = _population(
        demographics={
            "age_min": 2,
            "age_min_unit": "Weeks",
            "age_max": 11,
            "age_unit": "Months",
        }
    )
    population_assembler.execute(data)
    assert _age_units(population_assembler) == ["Week", "Month"]


def test_no_age_range_returns_none(population_assembler):
    data = _population(demographics={"sex": "ALL"})
    population_assembler.execute(data)
    assert population_assembler.population is not None
    assert population_assembler.population.plannedAge is None


def test_all_cohorts_without_enrollment_results_in_none(population_assembler):
    """When cohorts exist but none supply planned_enrollment there is no total."""
    data = _population(cohorts=[{"name": "A"}, {"name": "B"}])
    population_assembler.execute(data)
    assert population_assembler.population is not None
    assert population_assembler.population.plannedEnrollmentNumber is None


def test_cohort_with_empty_name_is_skipped_with_warning(population_assembler):
    population_assembler.execute(_population(cohorts=[{"name": "Valid"}, {"name": ""}]))
    assert population_assembler.population is not None
    assert [c.name for c in population_assembler.cohorts] == ["VALID"]
    [message] = _problems(population_assembler)
    assert message.startswith("Cohort is missing 'name'")


def test_planned_age_returns_none_when_quantity_builder_fails(population_assembler):
    """_build_planned_age returns None when the builder can't create its
    Quantity objects."""
    with create_fails(population_assembler._builder, Quantity, raises=False):
        population_assembler.execute(
            _population(demographics={"age_min": 18, "age_max": 65})
        )

    assert population_assembler.population is not None
    assert population_assembler.population.plannedAge is None


def test_cohort_failure_is_logged(population_assembler):
    """A cohort that fails is logged and the rest are still built."""
    with create_fails(population_assembler._builder, StudyCohort, "BAD"):
        population_assembler.execute(
            _population(cohorts=[{"name": "Bad"}, {"name": "Good"}])
        )
    assert [c.name for c in population_assembler.cohorts] == ["GOOD"]
    [message] = _problems(population_assembler)
    assert message.startswith("Failed during creation of cohort 'Bad'")


def test_cohort_not_built_is_left_out(population_assembler):
    with create_fails(population_assembler._builder, StudyCohort, "BAD", raises=False):
        population_assembler.execute(
            _population(cohorts=[{"name": "Bad"}, {"name": "Good"}])
        )
    assert [c.name for c in population_assembler.cohorts] == ["GOOD"]


def test_characteristic_not_built_is_left_out(population_assembler):
    cohorts = [{"name": "A", "characteristics": ["c1", "c2"]}]
    with create_fails(
        population_assembler._builder, Characteristic, "A-CHAR-1", raises=False
    ):
        population_assembler.execute(_population(cohorts=cohorts))
    assert [c.text for c in population_assembler.cohorts[0].characteristics] == ["c2"]


@pytest.mark.parametrize(
    "klass, name, items",
    [
        # The text is kept: another design may share it.
        (EligibilityCriterion, "INC1", ["A", "B"]),
        # A criterion is nothing without its item.
        (EligibilityCriterionItem, "INC-I1", ["B"]),
    ],
)
def test_criterion_not_built_is_left_out(population_assembler, klass, name, items):
    with create_fails(population_assembler._builder, klass, name, raises=False):
        population_assembler.execute(
            _population(inclusion_exclusion={"inclusion": ["A", "B"]})
        )
    assert [c.name for c in population_assembler.criteria] == ["INC2"]
    assert [i.text for i in population_assembler.criteria_items] == items
    assert population_assembler.population.criterionIds == [
        population_assembler.criteria[0].id
    ]
