import os
import pathlib
import pytest
from simple_error_log.errors import Errors
from usdm4.assembler.amendments_assembler import AmendmentsAssembler
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.schema import AmendmentsInput, DocumentInput, PopulationInput
from usdm4.assembler.schema.amendments_schema import (
    AmendmentEnrollment,
    AmendmentReasons,
    AmendmentScope,
    PriorAmendmentInput,
)
from usdm4.builder.builder import Builder


def root_path():
    """Get the root path for the usdm4 package."""
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


@pytest.fixture(scope="module")
def builder():
    """Create a Builder instance for testing."""
    return Builder(root_path(), Errors())


@pytest.fixture(scope="module")
def errors():
    """Create an Errors instance for testing."""
    return Errors()


@pytest.fixture
def document(builder, errors):
    """The protocol document that the changed sections refer to."""
    assembler = DocumentAssembler(builder, errors)
    # Execute with minimal document data to create a real document with an id
    document_data = {
        "document": {
            "label": "Test Protocol Document",
            "version": "1.0",
            "status": "final",
            "template": "Protocol Template",
            "version_date": "2024-01-01",
        },
        "sections": [
            {
                "section_number": "1",
                "section_title": "Introduction",
                "text": "This is the introduction section.",
            }
        ],
    }
    assembler.execute(DocumentInput.model_validate(document_data))
    return assembler.document


@pytest.fixture
def amendments_assembler(builder, errors):
    """Create an AmendmentsAssembler instance for testing."""
    # Clear the builder to avoid cross-reference conflicts
    builder.clear()
    return AmendmentsAssembler(builder, errors)


class TestAmendmentsAssemblerInitialization:
    """Test AmendmentsAssembler initialization."""

    def test_init_with_valid_parameters(self, builder, errors):
        """Test AmendmentsAssembler initialization with valid parameters."""
        assembler = AmendmentsAssembler(builder, errors)

        assert assembler._builder is builder
        assert assembler._errors is errors
        assert (
            assembler.MODULE
            == "usdm4.assembler.amendments_assembler.AmendmentsAssembler"
        )

        # Test initial state
        assert assembler._amendment is None
        assert assembler._encoder is not None

    def test_amendment_property_initial_state(self, amendments_assembler):
        """Test that amendment property returns None initially."""
        assert amendments_assembler.amendment is None

    def test_encoder_initialization(self, amendments_assembler):
        """Test that encoder is properly initialized."""
        assert amendments_assembler._encoder is not None
        assert hasattr(amendments_assembler._encoder, "amendment_reason")


def make_impact(safety=False, rights=False, reliability=False, robustness=False):
    """Helper to create the new impact data structure."""
    return {
        "safety_and_rights": {
            "safety": {
                "substantial": safety,
                "reason": "Safety reason" if safety else "",
            },
            "rights": {
                "substantial": rights,
                "reason": "Rights reason" if rights else "",
            },
        },
        "reliability_and_robustness": {
            "reliability": {
                "substantial": reliability,
                "reason": "Reliability reason" if reliability else "",
            },
            "robustness": {
                "substantial": robustness,
                "reason": "Robustness reason" if robustness else "",
            },
        },
    }


def make_changes():
    """Helper to create default changes data."""
    return []


class TestAmendmentsAssemblerValidData:
    """Test AmendmentsAssembler with valid data."""

    def test_execute_with_complete_valid_data(self, amendments_assembler, document):
        """Test execute with complete valid amendment data."""
        data = {
            "identifier": "1",
            "summary": "Amendment to add new safety monitoring procedures",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 150, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should have created an amendment
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment

        # Verify amendment properties
        assert amendment.name == "AMENDMENT 1"
        assert amendment.number == "1"
        assert amendment.summary == "Amendment to add new safety monitoring procedures"

        # Verify reasons
        assert amendment.primaryReason is not None
        assert amendment.secondaryReasons is not None
        assert len(amendment.secondaryReasons) == 1

        # Verify enrollments
        assert amendment.enrollments is not None
        assert len(amendment.enrollments) == 1

        # Verify geographic scopes
        assert amendment.geographicScopes is not None
        assert len(amendment.geographicScopes) == 1

    def test_execute_with_minimal_valid_data(self, amendments_assembler, document):
        """Test execute with minimal valid amendment data."""
        data = {
            "identifier": "1",
            "summary": "Minor protocol clarification",
            "reasons": {
                "primary": "Inconsistency And/Or Error In The Protocol",
                "secondary": "Other",
            },
            "impact": make_impact(reliability=True),
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should have created an amendment
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment

        # Verify basic properties
        assert amendment.name == "AMENDMENT 1"
        assert amendment.number == "1"
        assert amendment.summary == "Minor protocol clarification"

        # No enrollment given: no enrollment, never a 0 (GitHub 105)
        assert amendment.enrollments == []

    def test_execute_with_safety_impact_true(self, amendments_assembler, document):
        """Test execute with safety impact set to true."""
        data = {
            "identifier": "1",
            "summary": "Safety-related amendment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "Regulatory Agency Request To Amend",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 200, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        _ = amendments_assembler.amendment

    def test_execute_with_reliability_impact_true(self, amendments_assembler, document):
        """Test execute with reliability impact set to true."""
        data = {
            "identifier": "1",
            "summary": "Reliability-related amendment",
            "reasons": {
                "primary": "Protocol Design Error",
                "secondary": "Change In Strategy",
            },
            "impact": make_impact(reliability=True),
            "enrollment": {"value": 100, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        _ = amendments_assembler.amendment

    def test_execute_with_both_impacts_false(self, amendments_assembler, document):
        """Test execute with both safety and reliability impacts false."""
        data = {
            "identifier": "1",
            "summary": "Minor administrative change",
            "reasons": {
                "primary": "Other",
                "secondary": "Not Applicable",
            },
            "impact": make_impact(),
            "enrollment": {"value": 75, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        _ = amendments_assembler.amendment

    def test_execute_with_both_impacts_true(self, amendments_assembler, document):
        """Test execute with both safety and reliability impacts true."""
        data = {
            "identifier": "1",
            "summary": "Major protocol amendment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "Protocol Design Error",
            },
            "impact": make_impact(safety=True, reliability=True),
            "enrollment": {"value": 300, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        _ = amendments_assembler.amendment

    def test_execute_with_different_enrollment_units(
        self, amendments_assembler, document
    ):
        """Test execute with different enrollment unit values."""
        # Test with percentage unit
        data = {
            "identifier": "1",
            "summary": "Test amendment with percentage enrollment",
            "reasons": {
                "primary": "Change In Strategy",
                "secondary": "Other",
            },
            "impact": make_impact(reliability=True),
            "enrollment": {"value": 125, "unit": "%"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        enrollment = amendment.enrollments[0]
        assert enrollment.quantity.value == 125
        assert enrollment.quantity.unit is not None  # Should have percentage unit

    def test_execute_with_non_percentage_enrollment_unit(
        self, amendments_assembler, document
    ):
        """Test execute with non-percentage enrollment unit."""
        data = {
            "identifier": "1",
            "summary": "Test amendment with non-percentage enrollment",
            "reasons": {
                "primary": "IMP Addition",
                "secondary": "Investigator/Site Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 50, "unit": "subjects"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        enrollment = amendment.enrollments[0]
        assert enrollment.quantity.value == 50
        assert (
            enrollment.quantity.unit is None
        )  # Should be None for non-percentage units

    def test_execute_with_percent_word_enrollment_unit(
        self, amendments_assembler, document
    ):
        """Test execute with 'percent' as unit string (AI extraction path)."""
        data = {
            "identifier": "1",
            "summary": "Test amendment with AI-style percent enrollment",
            "reasons": {
                "primary": "Change In Strategy",
                "secondary": "Other",
            },
            "impact": make_impact(),
            "enrollment": {"value": 66, "unit": "percent"},
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        enrollment = amendment.enrollments[0]
        assert enrollment.quantity.value == 66
        assert enrollment.quantity.unit is not None  # Should have percentage unit

    def test_execute_with_all_valid_reason_codes(self, amendments_assembler, document):
        """Test execute with various valid amendment reason codes."""
        valid_reasons = [
            "Regulatory Agency Request To Amend",
            "New Regulatory Guidance",
            "IRB/IEC Feedback",
            "New Safety Information Available",
            "Manufacturing Change",
            "IMP Addition",
            "Change In Strategy",
            "Change In Standard Of Care",
            "New Data Available (Other Than Safety Data)",
            "Investigator/Site Feedback",
            "Recruitment Difficulty",
            "Inconsistency And/Or Error In The Protocol",
            "Protocol Design Error",
            "Other",
            "Not Applicable",
        ]

        for i, reason in enumerate(
            valid_reasons[:5]
        ):  # Test first 5 to avoid too many iterations
            # Clear previous amendment and builder state
            amendments_assembler._amendment = None
            amendments_assembler._builder.clear()

            data = {
                "identifier": "1",
                "summary": f"Test amendment {i + 1}",
                "reasons": {"primary": reason, "secondary": "Other"},
                "impact": make_impact(safety=i % 2 == 0, reliability=i % 2 == 1),
                "enrollment": {"value": 100 + i * 10, "unit": "%"},
                "changes": make_changes(),
            }

            amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

            assert amendments_assembler.amendment is not None
            amendment = amendments_assembler.amendment
            assert amendment.summary == f"Test amendment {i + 1}"


class TestAmendmentsAssemblerMissingData:
    """What the schema's defaults give when the input leaves something out."""

    def test_nothing_stated(self, amendments_assembler, document):
        amendments_assembler.execute(AmendmentsInput(), document)
        amendment = amendments_assembler.amendment
        assert amendment.number == ""
        assert amendment.summary == ""
        assert amendment.primaryReason.code.code == "C17649"
        assert amendment.primaryReason.otherReason == "No reason text found"
        assert amendment.secondaryReasons == []
        assert amendment.enrollments == []
        assert amendment.changes == []
        assert [i.isSubstantial for i in amendment.impacts] == [False] * 4

    def test_reason_not_in_codelist_kept_as_other(self, amendments_assembler, document):
        data = AmendmentsInput(reasons={"primary": "A reason (special: @#$%)"})
        amendments_assembler.execute(data, document)
        reason = amendments_assembler.amendment.primaryReason
        assert reason.code.code == "C17649"
        assert reason.otherReason == "A reason (special: @#$%)"

    def test_enrollment_without_value(self, amendments_assembler, document):
        data = AmendmentsInput(enrollment={"unit": "%"})
        amendments_assembler.execute(data, document)
        assert amendments_assembler.amendment.enrollments == []

    def test_enrollment_without_unit(self, amendments_assembler, document):
        data = AmendmentsInput(enrollment={"value": 100})
        amendments_assembler.execute(data, document)
        quantity = amendments_assembler.amendment.enrollments[0].quantity
        assert quantity.value == 100
        assert quantity.unit is None


class TestAmendmentsAssemblerImpacts:
    def test_one_impact_per_area(self, amendments_assembler, document):
        data = AmendmentsInput(impact=make_impact(rights=True, robustness=True))
        amendments_assembler.execute(data, document)
        impacts = amendments_assembler.amendment.impacts
        assert [(i.type.code, i.isSubstantial, i.text) for i in impacts] == [
            ("C215665", False, ""),
            ("C215666", True, "Rights reason"),
            ("C215667", False, ""),
            ("C215668", True, "Robustness reason"),
        ]


class TestAmendmentsAssemblerEdgeCases:
    """Test AmendmentsAssembler edge cases."""

    def test_execute_with_empty_summary(self, amendments_assembler, document):
        """Test execute with empty summary string."""
        data = {
            "summary": "",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle empty summary
        assert amendments_assembler.amendment is not None
        assert amendments_assembler.amendment.summary == ""

    def test_execute_with_very_long_summary(self, amendments_assembler, document):
        """Test execute with very long summary text."""
        long_summary = "A" * 1000  # 1000 character summary
        data = {
            "summary": long_summary,
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle long summary
        assert amendments_assembler.amendment is not None
        assert amendments_assembler.amendment.summary == long_summary

    def test_execute_with_unicode_summary(self, amendments_assembler, document):
        """Test execute with unicode characters in summary."""
        unicode_summary = (
            "Amendment with émojis 🧬💊 and special characters: àáâãäåæçèéêë"
        )
        data = {
            "summary": unicode_summary,
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle unicode characters
        assert amendments_assembler.amendment is not None
        assert amendments_assembler.amendment.summary == unicode_summary

    def test_execute_with_zero_enrollment_value(self, amendments_assembler, document):
        """Test execute with zero enrollment value."""
        data = {
            "summary": "Amendment with zero enrollment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 0, "unit": "%"},
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle zero enrollment value
        assert amendments_assembler.amendment is not None
        enrollment = amendments_assembler.amendment.enrollments[0]
        assert enrollment.quantity.value == 0

    def test_execute_with_negative_enrollment_value(
        self, amendments_assembler, document
    ):
        """Test execute with negative enrollment value."""
        data = {
            "summary": "Amendment with negative enrollment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": -50, "unit": "%"},
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle negative enrollment value
        assert amendments_assembler.amendment is not None
        enrollment = amendments_assembler.amendment.enrollments[0]
        assert enrollment.quantity.value == -50

    def test_execute_with_very_large_enrollment_value(
        self, amendments_assembler, document
    ):
        """Test execute with very large enrollment value."""
        data = {
            "summary": "Amendment with large enrollment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 999999, "unit": "%"},
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle large enrollment value
        assert amendments_assembler.amendment is not None
        enrollment = amendments_assembler.amendment.enrollments[0]
        assert enrollment.quantity.value == 999999

    def test_execute_with_float_enrollment_value(self, amendments_assembler, document):
        """Test execute with float enrollment value."""
        data = {
            "summary": "Amendment with float enrollment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 123.45, "unit": "%"},
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle float enrollment value
        assert amendments_assembler.amendment is not None
        enrollment = amendments_assembler.amendment.enrollments[0]
        assert enrollment.quantity.value == 123.45

    def test_second_study_replaces_the_amendment(self, amendments_assembler, document):
        """Between studies the builder and the assembler are both cleared."""
        amendments_assembler.execute(AmendmentsInput(summary="First"), document)
        assert amendments_assembler.amendment.summary == "First"

        amendments_assembler._builder.clear()
        amendments_assembler.clear()
        amendments_assembler.execute(AmendmentsInput(summary="Second"), document)
        assert amendments_assembler.amendment.summary == "Second"


class TestAmendmentsAssemblerEnrollment:
    """_create_enrollment."""

    @staticmethod
    def create(assembler, value, unit):
        return assembler._create_enrollment(
            AmendmentEnrollment(value=value, unit=unit), None
        )

    @pytest.mark.parametrize("unit", ["%", "percent", "percentage"])
    def test_percentage(self, amendments_assembler, unit):
        enrollment = self.create(amendments_assembler, 66, unit)
        assert enrollment.instanceType == "SubjectEnrollment"
        assert enrollment.name == "ENROLLMENT"
        assert enrollment.quantity.value == 66
        assert enrollment.quantity.unit.standardCode.code == "C25613"

    def test_other_unit(self, amendments_assembler):
        enrollment = self.create(amendments_assembler, 75, "subjects")
        assert enrollment.quantity.value == 75
        assert enrollment.quantity.unit is None


class TestAmendmentsAssemblerErrorHandling:
    def test_no_document_no_sections(self, amendments_assembler, errors):
        """The change is kept without them."""
        change = {"section": "1 Introduction", "description": "d", "rationale": "r"}
        amendments_assembler.execute(AmendmentsInput(changes=[change]), None)
        (built,) = amendments_assembler.amendment.changes
        assert built.changedSections == []
        assert "changed sections not recorded: '1 Introduction'" in errors.dump(0)

    def test_failed_amendment_logged(
        self, amendments_assembler, document, errors, monkeypatch
    ):
        def fail(scope):
            raise RuntimeError("boom")

        monkeypatch.setattr(amendments_assembler, "_create_scopes", fail)
        before = errors.error_count()
        amendments_assembler.execute(AmendmentsInput(), document)
        assert amendments_assembler.amendment is None
        assert errors.error_count() == before + 1


class TestAmendmentsAssemblerBuilderIntegration:
    """Test AmendmentsAssembler integration with Builder (without mocking)."""

    def test_builder_cdisc_code_integration(self, amendments_assembler, document):
        """Test integration with Builder's cdisc_code method."""
        data = {
            "summary": "Test builder integration",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should integrate with Builder's cdisc_code functionality
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.primaryReason is not None

    def test_builder_create_method_integration(self, amendments_assembler, document):
        """Test integration with Builder's create method."""
        data = {
            "summary": "Test create method integration",
            "reasons": {
                "primary": "Protocol Design Error",
                "secondary": "Change In Strategy",
            },
            "impact": make_impact(reliability=True),
            "enrollment": {"value": 200, "unit": "%"},
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should use Builder's create method to create objects
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert hasattr(amendment, "id")  # Objects created by Builder should have IDs
        assert amendment.summary == "Test create method integration"

        # Check enrollment object creation
        enrollment = amendment.enrollments[0]
        assert hasattr(enrollment, "id")
        assert enrollment.name == "ENROLLMENT"

    def test_encoder_integration(self, amendments_assembler, document):
        """Test integration with Encoder for amendment reasons."""
        data = {
            "summary": "Test encoder integration",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "This should fall back to Other",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should use Encoder to process amendment reasons
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.primaryReason is not None
        assert amendment.secondaryReasons is not None
        assert len(amendment.secondaryReasons) == 1


class TestAmendmentsAssemblerStateManagement:
    """Test AmendmentsAssembler state management."""

    def test_amendment_property_reflects_current_state(
        self, amendments_assembler, document
    ):
        """Test that amendment property reflects current state after operations."""
        # Initially None
        assert amendments_assembler.amendment is None

        data = {
            "summary": "Test state management",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should reflect current state
        assert amendments_assembler.amendment is not None
        assert amendments_assembler.amendment.summary == "Test state management"
        # Property should return the same object
        assert amendments_assembler.amendment is amendments_assembler._amendment

    def test_inheritance_from_base_assembler(self, amendments_assembler):
        """Test that AmendmentsAssembler properly inherits BaseAssembler methods."""
        # Test _label_to_name method inheritance
        result = amendments_assembler._label_to_name("Test Amendment Name")
        assert result == "TEST-AMENDMENT-NAME"

        # Test that MODULE constant is properly set
        assert (
            amendments_assembler.MODULE
            == "usdm4.assembler.amendments_assembler.AmendmentsAssembler"
        )


class TestAmendmentsAssemblerScopeCreation:
    """Test AmendmentsAssembler scope creation methods for coverage of lines 101-143, 168-176, 188."""

    def test_create_scopes_with_global_scope(self, amendments_assembler, document):
        """Test _create_scopes with GLOBAL scope (covers lines 106-107)."""
        data = {
            "identifier": "1",
            "summary": "Test with global scope",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": True,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.geographicScopes is not None
        assert len(amendment.geographicScopes) >= 1

    def test_create_scopes_with_not_applicable_scope(
        self, amendments_assembler, document
    ):
        """Test _create_scopes with NOT APPLICABLE scope (treated as global)."""
        data = {
            "identifier": "1",
            "summary": "Test with not applicable scope",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": True,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.geographicScopes is not None
        assert len(amendment.geographicScopes) >= 1

    def test_create_scopes_with_not_global_country(
        self, amendments_assembler, document
    ):
        """Test _create_scopes with country in countries array (covers lines 108-122)."""
        data = {
            "identifier": "1",
            "summary": "Test with not global country scope",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": ["US"],
                "regions": [],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.geographicScopes is not None

    def test_create_scopes_with_local_country(self, amendments_assembler, document):
        """Test _create_scopes with LOCAL country code (covers lines 108-122)."""
        data = {
            "identifier": "1",
            "summary": "Test with local country scope",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": ["GB"],
                "regions": [],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.geographicScopes is not None

    def test_create_scopes_with_multiple_countries(
        self, amendments_assembler, document
    ):
        """Test _create_scopes with multiple country codes (covers lines 114-122)."""
        data = {
            "identifier": "1",
            "summary": "Test with multiple country scopes",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": ["US", "GB", "DE"],
                "regions": [],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.geographicScopes is not None

    def test_create_scopes_with_region_code(self, amendments_assembler, document):
        """Test _create_scopes with region code (covers lines 124-129)."""
        data = {
            "identifier": "1",
            "summary": "Test with region scope",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": ["Europe"],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None

    def test_create_scopes_with_unrecognized_scope_format(
        self, amendments_assembler, document, errors
    ):
        """Test _create_scopes with unrecognized scope in unknown array - now creates site scope extension."""
        data = {
            "identifier": "1",
            "summary": "Test with unrecognized scope format",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": ["SomeUnknownCode"],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Unknown codes that are not countries or regions are now treated as site identifiers
        # and create site scope extensions instead of logging errors
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        # Should have site scope extension attribute created for the unknown code
        assert amendment.extensionAttributes is not None
        assert len(amendment.extensionAttributes) == 1

    def test_no_scope_is_global_with_an_error(
        self, amendments_assembler, document, errors
    ):
        before = errors.error_count()
        amendments_assembler.execute(AmendmentsInput(), document)
        scopes = amendments_assembler.amendment.geographicScopes
        assert [s.type.code for s in scopes] == ["C68846"]
        assert errors.error_count() == before + 1
        assert "Empty scope found" in errors.dump(0)


class TestAmendmentsAssemblerCreateScopeMethod:
    """_create_scope and the scopes built with it."""

    def test_country(self, amendments_assembler):
        scope = amendments_assembler._create_scope("COUNTRY", "USA")
        assert scope.type.decode == "Country"
        assert scope.code.standardCode.code == "USA"

    def test_region(self, amendments_assembler):
        scope = amendments_assembler._create_scope("REGION", "150")
        assert scope.type.decode == "Region"
        assert scope.code.standardCode.code == "150"
        assert scope.code.standardCode.decode == "Europe"

    def test_global(self, amendments_assembler):
        scope = amendments_assembler._global_scope()
        assert scope.type.decode == "Global"
        assert scope.code is None

    def test_unknown_country_code_logged(self, amendments_assembler, errors):
        before = errors.error_count()
        amendments_assembler._create_scope("COUNTRY", "ZZZZ")
        assert errors.error_count() > before
        assert "Failed to create standard code for 'ZZZZ'" in errors.dump(0)

    def test_failure_logged(self, amendments_assembler, errors, monkeypatch):
        monkeypatch.setattr(
            amendments_assembler._builder, "create", lambda klass, params: None
        )
        assert amendments_assembler._create_scope("COUNTRY", "USA") is None
        assert "Failed to create COUNTRY scope 'USA'" in errors.dump(0)


class TestAmendmentsAssemblerExceptionHandling:
    """Test exception handling in execute method (covers lines 29-31)."""

    def test_execute_exception_logged(self, amendments_assembler, document, errors):
        """Test that exceptions in execute are properly caught and logged (covers lines 29-31)."""
        # Force an exception by passing data that will cause _create_amendment to fail
        # We need data that passes the initial check but fails during processing
        initial_error_count = errors.error_count()

        # Create a mock that will raise an exception
        original_create_amendment = amendments_assembler._create_amendment

        def raise_exception(data, previous_id):
            raise RuntimeError("Test exception for coverage")

        amendments_assembler._create_amendment = raise_exception

        try:
            data = {
                "identifier": "1",
                "summary": "Test exception handling",
                "reasons": {
                    "primary": "New Safety Information Available",
                    "secondary": "IRB/IEC Feedback",
                },
                "impact": make_impact(safety=True),
            }

            amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

            # Exception should have been caught and logged
            assert errors.error_count() > initial_error_count
            assert amendments_assembler.amendment is None
        finally:
            # Restore original method
            amendments_assembler._create_amendment = original_create_amendment


class TestAmendmentsAssemblerAdditionalCoverage:
    """Additional test cases to improve coverage."""

    def test_execute_with_complex_mixed_data(self, amendments_assembler, document):
        """Test execute with complex mixed valid and invalid data."""
        data = {
            "summary": "Complex mixed data test",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "This will be handled by encoder",
            },
            "impact": make_impact(safety=True),
            "enrollment": {
                "value": 150.5,  # Float value
                "unit": "%",
            },
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should process valid data and handle invalid data gracefully
        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.summary == "Complex mixed data test"
        # Test that amendment was created successfully

        # Check enrollment with float value
        enrollment = amendment.enrollments[0]
        assert enrollment.quantity.value == 150.5

    def test_execute_with_whitespace_in_summary(self, amendments_assembler, document):
        """Test execute with whitespace in summary."""
        data = {
            "summary": "  Amendment with leading and trailing spaces  ",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should preserve whitespace in summary
        assert amendments_assembler.amendment is not None
        assert (
            amendments_assembler.amendment.summary
            == "  Amendment with leading and trailing spaces  "
        )

    def test_execute_with_newlines_in_summary(self, amendments_assembler, document):
        """Test execute with newlines in summary."""
        multiline_summary = "Amendment summary\nwith multiple\nlines of text"
        data = {
            "summary": multiline_summary,
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should handle multiline summary
        assert amendments_assembler.amendment is not None
        assert amendments_assembler.amendment.summary == multiline_summary


class TestAmendmentsAssemblerChanges:
    """Test AmendmentsAssembler _create_changes and _extract_section_number_and_title methods."""

    def test_create_changes_with_valid_section_data(
        self, amendments_assembler, document
    ):
        """Test _create_changes with valid section data (covers lines 125-133)."""
        data = {
            "identifier": "1",
            "summary": "Test with changes",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "changes": [
                {
                    "section": "1.1 Introduction",
                    "description": "Updated introduction text",
                    "rationale": "Clarify study objectives",
                }
            ],
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.changes is not None
        assert len(amendment.changes) == 1
        change = amendment.changes[0]
        assert change.summary == "Updated introduction text"
        assert change.rationale == "Clarify study objectives"

    def test_create_changes_with_multiple_changes(self, amendments_assembler, document):
        """Test _create_changes with multiple change items."""
        data = {
            "identifier": "1",
            "summary": "Test with multiple changes",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "changes": [
                {
                    "section": "1.1 Introduction",
                    "description": "First change description",
                    "rationale": "First rationale",
                },
                {
                    "section": "2.3.1 Procedures",
                    "description": "Second change description",
                    "rationale": "Second rationale",
                },
            ],
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.changes is not None
        assert len(amendment.changes) == 2

    def test_create_changes_with_section_prefix(self, amendments_assembler, document):
        """Test _create_changes with 'Section' prefix in section text."""
        data = {
            "identifier": "1",
            "summary": "Test with Section prefix",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "changes": [
                {
                    "section": "Section 3.2 Safety Monitoring",
                    "description": "Added safety monitoring procedures",
                    "rationale": "Required by regulatory agency",
                }
            ],
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.changes is not None
        assert len(amendment.changes) == 1
        # Verify the section reference was created
        change = amendment.changes[0]
        assert len(change.changedSections) == 1
        section_ref = change.changedSections[0]
        assert section_ref.sectionNumber == "3.2"
        # The title is the C217272 title for 3.2, not the document's wording
        assert (
            section_ref.sectionTitle
            == "Secondary Objective(s) and Associated Estimand(s)"
        )

    def test_create_changes_with_multiline_sections(
        self, amendments_assembler, document
    ):
        """Test _create_changes with multiple section references in one change."""
        data = {
            "identifier": "1",
            "summary": "Test with multiline sections",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "changes": [
                {
                    "section": "1.1 Introduction\n2.3 Methods\n3.4.5 Analysis",
                    "description": "Multiple sections updated",
                    "rationale": "Comprehensive revision",
                }
            ],
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert amendment.changes is not None
        assert len(amendment.changes) == 1
        change = amendment.changes[0]
        # Should have 3 section references
        assert len(change.changedSections) == 3

    def test_extract_section_with_invalid_format(
        self, amendments_assembler, document, errors
    ):
        """Test _extract_section_number_and_title with invalid section format (covers line 150-151)."""
        initial_error_count = errors.error_count()
        data = {
            "identifier": "1",
            "summary": "Test with invalid section format",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "changes": [
                {
                    "section": "Invalid section without number",
                    "description": "Test description",
                    "rationale": "Test rationale",
                }
            ],
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        # Should log an error for invalid section format
        assert errors.error_count() > initial_error_count

    def test_extract_section_direct_call(self, amendments_assembler, document):
        """Test _extract_section_number_and_title directly with various formats."""
        # Set up the _document attribute needed by _extract_section_number_and_title
        amendments_assembler._document = document

        # Valid section number without prefix
        result = amendments_assembler._extract_section_number_and_title(
            "1.2.3 Title Here"
        )
        assert len(result) == 1
        assert result[0].sectionNumber == "1.2.3"
        assert result[0].sectionTitle == "Title Here"

        # Valid section with 'Section' prefix
        result = amendments_assembler._extract_section_number_and_title(
            "Section 4.5 Another Title"
        )
        assert len(result) == 1
        assert result[0].sectionNumber == "4.5"
        assert (
            result[0].sectionTitle == "Access to Trial Intervention After End of Trial"
        )

        # Section number with comma separator
        result = amendments_assembler._extract_section_number_and_title(
            "6.7, Some Title"
        )
        assert len(result) == 1
        assert result[0].sectionNumber == "6.7"
        assert (
            result[0].sectionTitle
            == "Investigational Trial Intervention Assignment, Randomisation and Blinding"
        )

    def test_extract_section_with_mixed_valid_invalid(
        self, amendments_assembler, document, errors
    ):
        """Test _extract_section_number_and_title with mix of valid and invalid lines."""
        # Set up the _document attribute needed by _extract_section_number_and_title
        amendments_assembler._document = document

        initial_error_count = errors.error_count()

        # Multiple lines with one invalid
        result = amendments_assembler._extract_section_number_and_title(
            "1.1 Valid Section\nNo number here\n2.2 Another Valid"
        )

        # Should have 2 valid results
        assert len(result) == 2
        # Should have logged error for invalid line
        assert errors.error_count() > initial_error_count


class TestAmendmentsAssemblerRegionScope:
    """Test region scope creation specifically (covers lines 282-283)."""

    def test_region_given_as_a_code(self, amendments_assembler):
        """A region read back from FHIR arrives as its code (GitHub 101)."""
        scopes, _ = amendments_assembler._create_scopes(AmendmentScope(regions=["150"]))
        assert [s.code.standardCode.decode for s in scopes] == ["Europe"]

    def test_execute_with_region_scope_in_amendment(
        self, amendments_assembler, document
    ):
        """Test full amendment creation with region scope (covers lines 282-283)."""
        data = {
            "identifier": "1",
            "summary": "Test with Europe region",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": ["Europe"],
                "sites": [],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        # Should have region scope created
        assert amendment.geographicScopes is not None
        assert len(amendment.geographicScopes) >= 1


class TestAmendmentsAssemblerEnrollmentValue:
    """_enrollment_value (GitHub 115): an integer for a number, one decimal
    place for a percentage; never 0 for a value that is not a number."""

    def test_integer_and_integer_text(self, amendments_assembler):
        assert amendments_assembler._enrollment_value(42, False) == 42
        assert amendments_assembler._enrollment_value("123", False) == 123

    def test_whole_float_is_int(self, amendments_assembler):
        value = amendments_assembler._enrollment_value(66.0, True)
        assert value == 66 and isinstance(value, int)

    def test_percentage_keeps_decimal(self, amendments_assembler):
        assert amendments_assembler._enrollment_value(12.5, True) == 12.5
        assert amendments_assembler._enrollment_value(" 12.5 ", True) == 12.5

    def test_count_with_fraction_is_none(self, amendments_assembler):
        assert amendments_assembler._enrollment_value(12.5, False) is None

    def test_not_a_number_is_none(self, amendments_assembler):
        assert amendments_assembler._enrollment_value("not_a_number", False) is None
        assert amendments_assembler._enrollment_value("", True) is None

    def test_decimal_percentage_enrollment(self, amendments_assembler):
        enrollment = amendments_assembler._create_enrollment(
            AmendmentEnrollment(value=12.5, unit="%"), None
        )
        assert enrollment.quantity.value == 12.5
        assert enrollment.quantity.unit.standardCode.code == "C25613"

    def test_not_a_number_no_enrollment(self, amendments_assembler, errors):
        enrollment = amendments_assembler._create_enrollment(
            AmendmentEnrollment(value="invalid_number", unit="%"), None
        )
        assert enrollment is None
        assert "ENROLLMENT 'invalid_number' is not a number" in errors.dump(0)


class TestAmendmentsAssemblerUnknownScopeResolution:
    """Test unknown scope resolution to country/region codes (covers lines 319, 323-324, 329-330, 344)."""

    def test_create_scopes_unknown_empty_string_skipped(
        self, amendments_assembler, document
    ):
        """Test that empty strings in unknown array are skipped (covers line 318-319)."""
        data = {
            "identifier": "1",
            "summary": "Test with empty unknown",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": ["", "  "],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None

    def test_create_scopes_unknown_resolved_as_country(
        self, amendments_assembler, document
    ):
        """Test unknown item resolved as country code (covers lines 321-324)."""
        data = {
            "identifier": "1",
            "summary": "Test unknown as country",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": ["US"],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        # Should have a country scope
        assert len(amendment.geographicScopes) >= 1

    def test_create_scopes_unknown_resolved_as_region(
        self, amendments_assembler, document
    ):
        """Test unknown item resolved as region code (covers lines 327-330)."""
        data = {
            "identifier": "1",
            "summary": "Test unknown as region",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": [],
                "regions": [],
                "sites": [],
                "unknown": ["Europe"],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        assert len(amendment.geographicScopes) >= 1

    def test_create_scopes_with_sites_array(self, amendments_assembler, document):
        """Test scope with sites array creates site scope extensions (covers line 344)."""
        data = {
            "identifier": "1",
            "summary": "Test with sites",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": "IRB/IEC Feedback",
            },
            "impact": make_impact(safety=True),
            "scope": {
                "global": False,
                "countries": ["US"],
                "regions": [],
                "sites": ["Site-001", "Site-002"],
                "unknown": [],
            },
            "changes": make_changes(),
        }

        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)

        assert amendments_assembler.amendment is not None
        amendment = amendments_assembler.amendment
        # Should have site scope extensions
        assert amendment.extensionAttributes is not None
        assert len(amendment.extensionAttributes) >= 1


class TestAmendmentsAssemblerNamedSections:
    """Test that the two non-numbered C217272 members (Title Page and
    Amendment Details) are recognised by name and stored with an empty
    section number, instead of being discarded like unparseable text."""

    def test_title_page_named_section(self, amendments_assembler, document):
        amendments_assembler._document = document

        result = amendments_assembler._extract_section_number_and_title("Title Page")

        assert len(result) == 1
        assert result[0].sectionNumber == ""
        assert result[0].sectionTitle == "Title Page"

    def test_amendment_details_named_section(self, amendments_assembler, document):
        amendments_assembler._document = document

        result = amendments_assembler._extract_section_number_and_title(
            "Amendment Details"
        )

        assert len(result) == 1
        assert result[0].sectionNumber == ""
        assert result[0].sectionTitle == "Amendment Details"

    def test_named_section_is_case_insensitive(self, amendments_assembler, document):
        amendments_assembler._document = document

        result = amendments_assembler._extract_section_number_and_title("TITLE PAGE")

        assert len(result) == 1
        assert result[0].sectionNumber == ""
        # Canonical casing is stored regardless of input casing
        assert result[0].sectionTitle == "Title Page"

    def test_numbered_and_named_sections_mix(self, amendments_assembler, document):
        amendments_assembler._document = document

        result = amendments_assembler._extract_section_number_and_title(
            "5.2 Inclusion Criteria\nTitle Page"
        )

        assert len(result) == 2
        assert (result[0].sectionNumber, result[0].sectionTitle) == (
            "5.2",
            "Inclusion Criteria",
        )
        assert (result[1].sectionNumber, result[1].sectionTitle) == (
            "",
            "Title Page",
        )

    def test_unrecognised_unnumbered_line_still_drops(
        self, amendments_assembler, document, errors
    ):
        amendments_assembler._document = document
        initial_error_count = errors.error_count()

        result = amendments_assembler._extract_section_number_and_title(
            "Some free text that is not a section"
        )

        assert result == []
        assert errors.error_count() > initial_error_count


class TestAmendmentsAssemblerMultiSection:
    """A single change row may cite several sections, either as a plural
    list ("Sections 3.1, 4.1 and 6.1") or one per line. Each must become
    its own DocumentContentReference."""

    def test_plural_sections_comma_list(self, amendments_assembler, document):
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title(
            "Sections 3.1, 4.1, 6.1, 9.5"
        )
        # Titles come from C217272; 9.5 is not in it, so it keeps its (empty) title
        assert [(r.sectionNumber, r.sectionTitle) for r in result] == [
            ("3.1", "Primary Objective(s) and Associated Estimand(s)"),
            ("4.1", "Description of Trial Design"),
            ("6.1", "Description of Investigational Trial Intervention"),
            ("9.5", ""),
        ]

    def test_plural_sections_with_and(self, amendments_assembler, document):
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title(
            "Sections 6.1 and 6.4.1"
        )
        assert [(r.sectionNumber, r.sectionTitle) for r in result] == [
            ("6.1", "Description of Investigational Trial Intervention"),
            ("6.4.1", ""),
        ]

    def test_multiple_sections_one_per_line(self, amendments_assembler, document):
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title(
            "Section 1.3\nSection 6.4"
        )
        assert [(r.sectionNumber, r.sectionTitle) for r in result] == [
            ("1.3", "Schedule of Activities"),
            ("6.4", "Investigational Trial Intervention Dose Modification"),
        ]

    def test_singular_section_with_comma_title_is_not_split(
        self, amendments_assembler, document
    ):
        # "Section 5.3, criteria 2 and 17" is ONE section whose title text
        # happens to contain commas and 'and' — it must not be split.
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title(
            "Section 5.3, criteria 2 and 17"
        )
        assert len(result) == 1
        assert result[0].sectionNumber == "5.3"
        # The title is C217272's for 5.3, not the trailing text
        assert result[0].sectionTitle == "Exclusion Criteria"


class TestAmendmentsAssemblerSectionTitles:
    """Section # and Name of Change takes its value from the ICH M11 section
    codelist C217272: the title is the codelist's title for the number
    (GitHub 81)."""

    def test_document_title_corrected(self, amendments_assembler, document):
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title("1.1 Synopsis")
        assert (result[0].sectionNumber, result[0].sectionTitle) == (
            "1.1",
            "Protocol Synopsis",
        )

    def test_number_not_in_codelist_keeps_title_and_warns(
        self, amendments_assembler, document, errors
    ):
        amendments_assembler._document = document
        before = errors.count()
        result = amendments_assembler._extract_section_number_and_title(
            "4.2.1.1.1 Sponsor Sub-section"
        )
        assert (result[0].sectionNumber, result[0].sectionTitle) == (
            "4.2.1.1.1",
            "Sponsor Sub-section",
        )
        assert errors.count() > before

    def test_named_section_unchanged(self, amendments_assembler, document):
        amendments_assembler._document = document
        result = amendments_assembler._extract_section_number_and_title(
            "Amendment Details"
        )
        assert (result[0].sectionNumber, result[0].sectionTitle) == (
            "",
            "Amendment Details",
        )

    def test_codelist_not_loaded_keeps_titles_and_logs(
        self, amendments_assembler, document, errors, monkeypatch
    ):
        amendments_assembler._document = document
        monkeypatch.setattr(
            amendments_assembler._builder, "codelist", lambda codelist_id: None
        )
        amendments_assembler._section_titles = None
        before = errors.error_count()
        result = amendments_assembler._extract_section_number_and_title("1.1 Synopsis")
        assert result[0].sectionTitle == "Synopsis"
        assert errors.error_count() > before
        amendments_assembler._section_titles = None

    def test_titles_read_once(self, amendments_assembler, monkeypatch):
        amendments_assembler._section_titles = None
        calls = []
        real = amendments_assembler._builder.codelist

        def counting(codelist_id):
            calls.append(codelist_id)
            return real(codelist_id)

        monkeypatch.setattr(amendments_assembler._builder, "codelist", counting)
        amendments_assembler._section_title("1.1", "x")
        amendments_assembler._section_title("5.2", "y")
        assert calls == ["C217272"]
        amendments_assembler._section_titles = None


class TestAmendmentsAssemblerSecondaryReasons:  # GitHub 99
    @staticmethod
    def secondary(amendments_assembler, document, value) -> list[str]:
        data = {
            "identifier": "1",
            "summary": "Amendment",
            "reasons": {
                "primary": "New Safety Information Available",
                "secondary": value,
            },
            "impact": make_impact(safety=True),
            "enrollment": {"value": 150, "unit": "%"},
            "changes": make_changes(),
        }
        amendments_assembler.execute(AmendmentsInput.model_validate(data), document)
        return amendments_assembler.amendment.secondary_reasons_as_text()

    def test_one_string(self, amendments_assembler, document):
        result = self.secondary(amendments_assembler, document, "IRB/IEC Feedback")
        assert result == ["IRB/IEC Feedback"]

    def test_list_in_order(self, amendments_assembler, document):
        result = self.secondary(
            amendments_assembler,
            document,
            ["IRB/IEC Feedback", "Change In Strategy"],
        )
        assert result == ["IRB/IEC Feedback", "Change In Strategy"]

    def test_empty_entries_dropped(self, amendments_assembler, document):
        result = self.secondary(
            amendments_assembler, document, ["", "IRB/IEC Feedback"]
        )
        assert result == ["IRB/IEC Feedback"]

    @pytest.mark.parametrize("value", ["", []])
    def test_none_stated(self, amendments_assembler, document, value):
        result = self.secondary(amendments_assembler, document, value)
        assert result == []

    def test_failed_reason_left_out(self, amendments_assembler, monkeypatch):
        monkeypatch.setattr(amendments_assembler, "_create_reason", lambda text: None)
        reasons = AmendmentReasons(secondary=["IRB/IEC Feedback"])
        assert amendments_assembler._create_reasons(reasons) == (None, [])


class TestAmendmentsAssemblerEnrollmentScope:
    """Enrollment scope derived from a non-global amendment scope."""

    @staticmethod
    def scope(assembler, **scope):
        enrollment = AmendmentEnrollment(value=40, unit="%")
        return assembler._create_enrollment(
            enrollment, AmendmentScope(**scope)
        ).forGeographicScope

    def test_country(self, amendments_assembler):
        scope = self.scope(amendments_assembler, countries=["Nowhere", "France"])
        assert scope.type.decode == "Country"
        assert scope.code.standardCode.code == "FRA"

    def test_country_from_unknown(self, amendments_assembler):
        scope = self.scope(amendments_assembler, unknown=["Denmark"])
        assert scope.code.standardCode.code == "DNK"

    def test_region(self, amendments_assembler):
        scope = self.scope(amendments_assembler, regions=["Nowhere", "Europe"])
        assert scope.type.decode == "Region"
        assert scope.code.standardCode.code == "150"

    def test_unresolvable_falls_back_to_global(self, amendments_assembler):
        scope = self.scope(amendments_assembler, sites=["Site 1"], unknown=["Nowhere"])
        assert scope.type.decode == "Global"
        assert scope.code is None
        assert "defaulting to global" in amendments_assembler._errors.dump(0)


class TestEnrollmentByCohort:  # GitHub 124
    @pytest.fixture
    def cohorts(self, amendments_assembler, builder, errors):
        assembler = PopulationAssembler(builder, errors)
        cohorts = [{"name": "Cohort A"}, {"name": "Cohort B"}]
        assembler.execute(PopulationInput(label="Pop", cohorts=cohorts))
        return assembler.cohorts

    @staticmethod
    def enrollments(assembler, document, cohorts, enrollment):
        data = AmendmentsInput(enrollment=enrollment, scope={"global": True})
        assembler.execute(data, document, cohorts)
        return assembler.amendment.enrollments

    def test_one_cohort(self, amendments_assembler, document, cohorts):
        (enrollment,) = self.enrollments(
            amendments_assembler,
            document,
            cohorts,
            {"value": 150, "cohort": "cohort b"},
        )
        assert enrollment.forStudyCohortId == cohorts[1].id
        assert enrollment.forGeographicScope is None
        assert enrollment.quantity.value == 150

    def test_each_cohort(self, amendments_assembler, document, cohorts):
        result = self.enrollments(
            amendments_assembler,
            document,
            cohorts,
            [{"value": 150, "cohort": "Cohort A"}, {"value": 40, "cohort": "Cohort B"}],
        )
        assert [e.forStudyCohortId for e in result] == [c.id for c in cohorts]
        assert [e.name for e in result] == ["ENROLLMENT", "ENROLLMENT-2"]

    @pytest.mark.parametrize("twice, matches", [(False, 0), (True, 2)])
    def test_not_one_cohort_falls_back_to_scope(
        self, amendments_assembler, document, cohorts, errors, twice, matches
    ):
        """An unknown cohort, or one of that name in each of two designs."""
        name = "Cohort A" if twice else "Cohort Z"
        (enrollment,) = self.enrollments(
            amendments_assembler,
            document,
            cohorts * 2 if twice else cohorts,
            {"value": 150, "cohort": name},
        )
        assert enrollment.forStudyCohortId is None
        assert enrollment.forGeographicScope.type.decode == "Global"
        assert f"cohort '{name}' matches {matches} of the study's" in errors.dump(0)

    def test_prior_amendment(self, amendments_assembler, document, cohorts):
        enrollment = {"value": 10, "cohort": "Cohort A"}
        data = current_with([prior("Amendment 1", enrollment=enrollment)])
        amendments_assembler.execute(data, document, cohorts)
        (result,) = amendments_assembler.amendments[1].enrollments
        assert result.forStudyCohortId == cohorts[0].id
        assert result.name == "PRIOR-1-ENROLLMENT"


def test_country_scope_on_a_fresh_builder():
    """The ISO 3166 library loads on first access, so the assembler resolves
    a country before anything else has used the builder (GitHub 107)."""
    errors = Errors()
    assembler = AmendmentsAssembler(Builder(root_path(), errors), errors)
    scope = assembler._enrollment_geographic_scope(AmendmentScope(countries=["France"]))
    assert scope.code.standardCode.code == "FRA"


# ---------------------------------------------------------------------------
# Prior amendments (M11 12.3, GitHub 112)


def prior(identifier, date="", enrollment=None, changes=None):
    return {
        "identifier": identifier,
        "approval_date": date,
        "enrollment": enrollment,
        "changes": changes or [],
    }


def current_with(prior_amendments, **others) -> AmendmentsInput:
    return AmendmentsInput.model_validate(
        {
            "identifier": "Amendment 4",
            "summary": "Current",
            "reasons": {"primary": "Change In Strategy", "secondary": ""},
            "impact": make_impact(),
            "enrollment": None,
            "scope": {"global": True},
            "changes": [
                {"section": "4.1 Overall Design", "description": "a", "rationale": "b"}
            ],
            "prior_amendments": prior_amendments,
            **others,
        }
    )


class TestPriorAmendments:
    def test_chain_most_recent_first(self, amendments_assembler, document):
        amendments_assembler.execute(
            current_with(
                [prior("Amendment 3"), prior("Amendment 2"), prior("Amendment 1")]
            ),
            document,
        )
        result = amendments_assembler.amendments
        assert [a.number for a in result] == [
            "Amendment 4",
            "Amendment 3",
            "Amendment 2",
            "Amendment 1",
        ]
        assert [a.previousId for a in result] == [
            result[1].id,
            result[2].id,
            result[3].id,
            None,
        ]
        assert amendments_assembler.amendment is result[0]

    def test_reason_scope_and_no_impacts(self, amendments_assembler, document):
        amendments_assembler.execute(current_with([prior("Amendment 1")]), document)
        amendment = amendments_assembler.amendments[1]
        assert amendment.primaryReason.code.code == "C17649"
        assert amendment.primaryReason.otherReason == "Not in source document"
        assert [s.type.code for s in amendment.geographicScopes] == ["C68846"]
        assert amendment.secondaryReasons == []
        assert amendment.impacts == []
        assert amendment.summary == ""

    def test_approval_date(self, amendments_assembler, document):
        amendments_assembler.execute(
            current_with([prior("Amendment 1", "13 SEP 2022")]), document
        )
        date = amendments_assembler.amendments[1].dateValues[0]
        assert date.type.code == "C71476"
        assert str(date.dateValue) == "2022-09-13"
        assert [s.type.code for s in date.geographicScopes] == ["C68846"]

    def test_unparsed_date_left_out(self, amendments_assembler, document):
        amendments_assembler.execute(
            current_with([prior("Amendment 1", "Not stated")]), document
        )
        assert amendments_assembler.amendments[1].dateValues == []

    def test_enrollment_number(self, amendments_assembler, document):
        amendments_assembler.execute(
            current_with(
                [
                    prior("Amendment 2", enrollment={"value": "250", "unit": ""}),
                    prior("Amendment 1", enrollment={"value": 10, "unit": "%"}),
                ]
            ),
            document,
        )
        first, second = amendments_assembler.amendments[1:]
        assert first.enrollments[0].quantity.value == 250
        assert second.enrollments[0].quantity.unit.standardCode.code == "C25613"

    def test_enrollment_decimal_percentage(self, amendments_assembler, document):
        amendments_assembler.execute(
            current_with(
                [prior("Amendment 1", enrollment={"value": "12.5", "unit": "%"})]
            ),
            document,
        )
        assert amendments_assembler.amendments[1].enrollments[0].quantity.value == 12.5

    def test_enrollment_text_left_out(self, amendments_assembler, document, errors):
        amendments_assembler.execute(
            current_with(
                [
                    prior(
                        "Amendment 1",
                        enrollment={"value": "Data available upon request", "unit": ""},
                    )
                ]
            ),
            document,
        )
        assert amendments_assembler.amendments[1].enrollments == []
        assert "is not a number" in errors.dump(0)

    def test_changes_named_apart(self, amendments_assembler, document):
        change = {
            "section": "5.2 Inclusion Criteria",
            "description": "c",
            "rationale": "d",
        }
        amendments_assembler.execute(
            current_with([prior("Amendment 1", changes=[change])]), document
        )
        current, previous = amendments_assembler.amendments
        assert [c.name for c in current.changes] == ["CHANGE_1"]
        assert [c.name for c in previous.changes] == ["PRIOR_1_CHANGE_1"]
        assert previous.changes[0].summary == "c"

    def test_no_identifier_left_out(self, amendments_assembler, document, errors):
        amendments_assembler.execute(
            current_with([prior(" "), prior("Amendment 1")]), document
        )
        assert [a.number for a in amendments_assembler.amendments] == [
            "Amendment 4",
            "Amendment 1",
        ]
        assert "no identifier" in errors.dump(0)

    def test_none_given(self, amendments_assembler, document):
        amendments_assembler.execute(current_with([]), document)
        assert len(amendments_assembler.amendments) == 1
        assert amendments_assembler.amendment.previousId is None

    def test_failed_prior_amendment_skipped(self, amendments_assembler, document):
        original = amendments_assembler._create_prior_amendment
        amendments_assembler._create_prior_amendment = lambda item, index, previous: (
            None
            if item.identifier == "Amendment 2"
            else original(item, index, previous)
        )
        amendments_assembler.execute(
            current_with(
                [prior("Amendment 3"), prior("Amendment 2"), prior("Amendment 1")]
            ),
            document,
        )
        result = amendments_assembler.amendments
        assert [a.number for a in result] == [
            "Amendment 4",
            "Amendment 3",
            "Amendment 1",
        ]
        assert result[1].previousId == result[2].id

    def test_exception_logged(self, amendments_assembler, errors):
        def fail():
            raise ValueError("boom")

        amendments_assembler._global_scope = fail
        item = PriorAmendmentInput(identifier="Amendment 1")
        assert amendments_assembler._create_prior_amendment(item, 0, None) is None
        assert "Failed during creation of prior amendment" in errors.dump(0)

    def test_clear(self, amendments_assembler, document):
        amendments_assembler.execute(current_with([prior("Amendment 1")]), document)
        amendments_assembler.clear()
        assert amendments_assembler.amendments == []


class TestPriorAmendmentsLocation:
    """GitHub 114: M11 12.3 "specify alternative location"."""

    @pytest.mark.parametrize(
        "text, expected",
        [
            ("  In the Clinical Study Report  ", "In the Clinical Study Report"),
            ("   ", None),
            ("", None),
        ],
    )
    def test_location(self, amendments_assembler, document, text, expected):
        data = current_with([], prior_amendments_location=text)
        amendments_assembler.execute(data, document)
        assert amendments_assembler.prior_amendments_location == expected
