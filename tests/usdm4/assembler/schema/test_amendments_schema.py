import pytest
from pydantic import ValidationError
from usdm4.assembler.schema.amendments_schema import (
    AmendmentsInput,
    AmendmentScope,
    AmendmentImpact,
    AmendmentEnrollment,
)


class TestAmendmentsInput:
    def test_defaults(self):
        a = AmendmentsInput()
        assert a.identifier == ""
        assert a.enrollment is None
        assert a.scope is None
        assert a.changes == []

    def test_full_amendment(self):
        data = {
            "identifier": "AMD-001",
            "summary": "Safety update",
            "reasons": {"primary": "Safety signal", "secondary": "Efficacy review"},
            "impact": {
                "safety_and_rights": {
                    "safety": {"substantial": True, "reason": "New adverse event"},
                    "rights": {"substantial": False, "reason": ""},
                },
                "reliability_and_robustness": {
                    "reliability": {"substantial": False, "reason": ""},
                    "robustness": {"substantial": False, "reason": ""},
                },
            },
            "enrollment": {"value": 100, "unit": "%"},
            "scope": {"global": True},
            "changes": [
                {
                    "section": "1.2, Background",
                    "description": "Updated safety info",
                    "rationale": "New data",
                },
            ],
        }
        result = AmendmentsInput.model_validate(data)
        assert result.identifier == "AMD-001"
        assert result.enrollment.value == 100
        assert len(result.changes) == 1

    @pytest.mark.parametrize(
        "data",
        [
            {"summary": None},
            {"reasons": "not a dict"},
            {"reasons": {"primary": None}},
            {"reasons": {"secondary": None}},
            {"impact": ["not", "a", "dict"]},
            {"impact": {"safety_and_rights": {"safety": {"substantial": "maybe"}}}},
            {"enrollment": "not a dict"},
            {"scope": ""},
            {"scope": "Not Global"},
        ],
    )
    def test_rejected(self, data):
        with pytest.raises(ValidationError):
            AmendmentsInput.model_validate(data)


class TestAmendmentScope:
    def test_global_alias(self):
        """Test that 'global' key in dict maps to global_ field."""
        s = AmendmentScope.model_validate({"global": True, "countries": ["US", "UK"]})
        assert s.global_ is True
        assert s.countries == ["US", "UK"]

    def test_defaults(self):
        s = AmendmentScope()
        assert s.global_ is False
        assert s.countries == []
        assert s.sites == []


class TestAmendmentImpact:
    def test_defaults(self):
        i = AmendmentImpact()
        assert i.safety_and_rights.safety.substantial is False
        assert i.reliability_and_robustness.robustness.reason == ""

    def test_flat_impact_ignored_gracefully(self):
        """Test data with flat structure (as in existing test fixtures) doesn't crash."""
        i = AmendmentImpact.model_validate({"safety": False, "reliability": False})
        assert i.safety_and_rights.safety.substantial is False

    def test_prior_amendments(self):  # GitHub 112
        result = AmendmentsInput.model_validate(
            {
                "identifier": "Amendment 2",
                "prior_amendments": [
                    {
                        "identifier": "Amendment 1",
                        "approval_date": "15 Aug 2025",
                        "enrollment": {"value": "0", "unit": ""},
                        "changes": [
                            {"section": "5.2", "description": "d", "rationale": "r"}
                        ],
                    }
                ],
            }
        )
        assert result.prior_amendments[0].identifier == "Amendment 1"
        assert result.prior_amendments[0].changes[0].section == "5.2"
        assert AmendmentsInput().prior_amendments == []

    def test_prior_amendments_location(self):  # GitHub 114
        result = AmendmentsInput.model_validate(
            {"prior_amendments_location": "In the Clinical Study Report"}
        )
        assert result.prior_amendments_location == "In the Clinical Study Report"
        assert AmendmentsInput().prior_amendments_location == ""


class TestAmendmentEnrollment:
    """GitHub 115: a percentage may have one decimal place."""

    def test_decimal_value(self):
        assert AmendmentEnrollment(value=12.5, unit="%").value == 12.5

    def test_whole_and_text_values(self):
        assert AmendmentEnrollment(value=250).value == 250
        assert AmendmentEnrollment(value="12.5").value == "12.5"
