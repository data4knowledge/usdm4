"""Tests for RuleTemplate and ValidationLocation: what the rules on a real study
(test_rules_on_study_file.py) cannot show, such as a fault in the CT configuration."""

from unittest.mock import MagicMock

import pytest

from usdm4.ct.cdisc.library import MissingCodelistError
from usdm4.rules.rule_template import RuleTemplate, ValidationLocation


# ---------------------------------------------------------------------------
# ValidationLocation
# ---------------------------------------------------------------------------


def test_validation_location_str():
    loc = ValidationLocation(
        rule="DDF0001",
        rule_text="Sample rule",
        klass="Study",
        attribute="name",
        path="$.study.name",
    )
    s = str(loc)
    assert "DDF0001" in s
    assert "Sample rule" in s
    assert "Study.name" in s
    assert "$.study.name" in s


def test_validation_location_to_dict_and_headers():
    loc = ValidationLocation("R", "T", "K", "A", "P")
    assert loc.to_dict() == {
        "rule": "R",
        "rule_text": "T",
        "klass": "K",
        "attribute": "A",
        "path": "P",
    }
    assert ValidationLocation.headers() == [
        "rule",
        "rule_text",
        "klass",
        "attribute",
        "path",
    ]


# ---------------------------------------------------------------------------
# RuleTemplate base behaviour
# ---------------------------------------------------------------------------


def test_rule_template_validate_raises_not_implemented():
    rt = RuleTemplate("R001", RuleTemplate.ERROR, "rule text")
    with pytest.raises(NotImplementedError):
        rt.validate({})


def test_rule_template_result_initial_true():
    rt = RuleTemplate("R001", RuleTemplate.ERROR, "rule text")
    assert rt._result() is True
    assert rt.errors().count() == 0


# ---------------------------------------------------------------------------
# _ct_check
# ---------------------------------------------------------------------------


def test_ct_check_raises_when_the_attribute_has_no_codelist():
    rule = RuleTemplate("R100", RuleTemplate.ERROR, "no mapping")
    ct = MagicMock()
    ct.klass_and_attribute.return_value = None
    with pytest.raises(RuleTemplate.CTException, match="Failed to find code list"):
        rule._ct_check({"data": MagicMock(), "ct": ct}, "Study", "status")


def test_ct_check_raises_when_the_codelist_has_no_terms():
    rule = RuleTemplate("R100", RuleTemplate.ERROR, "no terms")
    ct = MagicMock()
    ct.klass_and_attribute.return_value = {"terms": []}
    with pytest.raises(RuleTemplate.CTException, match="has no terms"):
        rule._ct_check({"data": MagicMock(), "ct": ct}, "Study", "status")


def test_ct_check_passes_on_that_the_codelist_is_not_loaded():
    rule = RuleTemplate("R101", RuleTemplate.ERROR, "not loaded")
    ct = MagicMock()
    ct.klass_and_attribute.side_effect = MissingCodelistError("not loaded")
    with pytest.raises(MissingCodelistError, match="not loaded"):
        rule._ct_check({"data": MagicMock(), "ct": ct}, "Study", "status")
