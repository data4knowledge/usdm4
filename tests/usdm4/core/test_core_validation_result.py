"""Direct tests for CoreRuleFinding and CoreValidationResult.

These are pure data classes — no IO, no engine calls — so the tests
exercise every branch with constructed dicts.
"""

from simple_error_log.errors import Errors

from usdm4.core.core_validation_result import (
    RULE_CRASHED,
    CoreRuleFinding,
    CoreValidationResult,
)
from usdm4.rules.results import RulesValidationResults


# ---------------------------------------------------------------------------
# CoreRuleFinding._sanitise_value — covers each type branch
# ---------------------------------------------------------------------------


def test_sanitise_value_passthrough_primitives():
    assert CoreRuleFinding._sanitise_value(None) is None
    assert CoreRuleFinding._sanitise_value(True) is True
    assert CoreRuleFinding._sanitise_value(1) == 1
    assert CoreRuleFinding._sanitise_value(1.5) == 1.5
    assert CoreRuleFinding._sanitise_value("x") == "x"


def test_sanitise_value_recurses_into_dict():
    result = CoreRuleFinding._sanitise_value({"a": 1, 2: [1, 2]})
    # Non-str keys coerced
    assert result == {"a": 1, "2": [1, 2]}


def test_sanitise_value_recurses_into_list_and_tuple():
    assert CoreRuleFinding._sanitise_value([1, "two", 3.0]) == [1, "two", 3.0]
    assert CoreRuleFinding._sanitise_value((1, 2)) == [1, 2]


def test_sanitise_value_falls_back_to_str_for_non_iterable():
    class NotIterable:
        def __str__(self):
            return "custom-obj"

        def __iter__(self):  # pragma: no cover - not called
            raise TypeError

    # Passing a non-iterable object -> str() fallback
    class WeirdObj:
        def __str__(self):
            return "weird"

    # Use a type that raises TypeError when iterated — int does this.
    assert CoreRuleFinding._sanitise_value(123) == 123
    # Custom object instance that isn't primitive or dict and raises TypeError
    # on iteration should fall back to str().
    obj = object()
    sanitised = CoreRuleFinding._sanitise_value(obj)
    assert isinstance(sanitised, str)


# ---------------------------------------------------------------------------
# CoreRuleFinding._format_error — each branch
# ---------------------------------------------------------------------------


def test_format_error_non_dict_wraps_in_detail():
    assert CoreRuleFinding._format_error("bad") == {"detail": "bad"}


def test_format_error_identity_fields():
    err = {
        "instance_id": "i1",
        "entity": "Study",
        "path": "$.study",
    }
    out = CoreRuleFinding._format_error(err)
    assert out == {"instance_id": "i1", "entity": "Study", "path": "$.study"}


def test_format_error_value_dict_extracts_name_section():
    err = {
        "instance_id": "i1",
        "value": {
            "name": "Section 1",
            "sectionNumber": "1",
            "sectionTitle": "Intro",
            "custom": "keep me",
            "instanceType": "Section",
            "id": "drop",
            "something.id": "drop",
            "something.name": "drop",
            "something.version": "drop",
        },
    }
    out = CoreRuleFinding._format_error(err)
    assert out["name"] == "Section 1"
    assert out["sectionNumber"] == "1"
    assert out["sectionTitle"] == "Intro"
    assert out["details"] == {"custom": "keep me"}


def test_format_error_value_dict_without_extras():
    err = {"value": {"name": "n"}}
    out = CoreRuleFinding._format_error(err)
    assert "details" not in out
    assert out["name"] == "n"


def test_format_error_scalar_value():
    err = {"value": "scalar"}
    out = CoreRuleFinding._format_error(err)
    assert out == {"value": "scalar"}


def test_format_error_error_and_message_fields():
    err = {"error": "bad", "message": "oops"}
    out = CoreRuleFinding._format_error(err)
    assert out == {"error": "bad", "message": "oops"}


def test_format_error_empty_dict_falls_back_to_raw():
    out = CoreRuleFinding._format_error({})
    assert out == {"raw": {}}


# ---------------------------------------------------------------------------
# CoreRuleFinding basics
# ---------------------------------------------------------------------------


def test_core_rule_finding_error_count():
    f = CoreRuleFinding(
        rule_id="R1",
        description="d",
        message="m",
        errors=[{"a": 1}, {"b": 2}],
    )
    assert f.error_count == 2


# ---------------------------------------------------------------------------
# CoreValidationResult — properties
# ---------------------------------------------------------------------------


def _make_finding(rule_id="R1", n=1):
    return CoreRuleFinding(
        rule_id=rule_id,
        description="desc",
        message="msg",
        errors=[{"instance_id": f"i{i}", "entity": "X"} for i in range(n)],
    )


def test_is_valid_true_when_no_findings():
    r = CoreValidationResult(rules_executed=1)
    assert r.is_valid is True
    assert r.finding_count == 0
    assert r.execution_error_count == 0


def test_is_valid_false_when_findings_present():
    r = CoreValidationResult(findings=[_make_finding(n=2)])
    assert r.is_valid is False
    assert r.finding_count == 2


def _warning():
    finding = _make_finding("CORE-1", n=2)
    finding.ddf_id = "DDF00088"
    finding.level = Errors.WARNING
    return finding


def test_warnings_alone_do_not_fail_a_file():
    r = CoreValidationResult(findings=[_warning()], rules_executed=3)
    assert r.is_valid is True
    text = r.format_text()
    assert "Validation PASSED - 2 warning(s):" in text
    assert "DDF rule: DDF00088" in text
    assert "Level: Warning" in text
    assert [e["level"] for e in r.to_errors().to_dict(level=Errors.DEBUG)] == [
        "Warning",
        "Warning",
    ]

    r.findings.append(_make_finding())
    assert r.is_valid is False


def test_report_has_the_layout_of_the_d4k_one():
    r = CoreValidationResult(
        findings=[_warning()],
        execution_errors=[
            {"rule_id": "CORE-2", "error": RULE_CRASHED, "detail": "x"},
            {"rule_id": "CORE-3", "error": "Outside scope"},
        ],
        rules_executed=3,
        file_path="study.json",
    )
    report = r.report()
    assert list(report)[:7] == list(RulesValidationResults().report())
    assert report == {
        "file": "study.json",
        "engine": "CORE",
        "is_valid": True,
        "rules_executed": 3,
        "finding_count": 2,
        "counts": {"success": 2, "failure": 1, "exception": 1, "not_implemented": 0},
        "outcomes": [
            {
                "rule_id": "CORE-1",
                "ddf_id": "DDF00088",
                "status": "Failure",
                "level": "Warning",
                "description": "desc",
                "message": "msg",
                "error_count": 2,
                "errors": [
                    {"instance_id": "i0", "entity": "X"},
                    {"instance_id": "i1", "entity": "X"},
                ],
            }
        ],
        "version": "4-0",
        "execution_error_count": 2,
        "load_errors": [],
        "ct_packages_available": 0,
        "ct_packages_loaded": [],
    }


def test_execution_error_count():
    r = CoreValidationResult(execution_errors=[{"x": 1}, {"x": 2}])
    assert r.execution_error_count == 2


# ---------------------------------------------------------------------------
# CoreValidationResult.format_text — every branch
# ---------------------------------------------------------------------------


def test_format_text_passed_no_exec_errors():
    r = CoreValidationResult(file_path="f.json", version="4-0", rules_executed=1)
    text = r.format_text()
    assert "Validation PASSED - No issues found." in text
    assert "f.json" in text


def test_format_text_passed_with_exec_errors():
    r = CoreValidationResult(
        file_path="f.json", execution_errors=[{"x": 1}], rules_executed=1
    )
    text = r.format_text()
    assert "Validation PASSED - No data issues found." in text
    assert "1 rule execution errors" in text


def test_format_text_failed_with_details_and_path():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="d",
        message="m",
        errors=[
            {
                "instance_id": "i1",
                "entity": "Study",
                "path": "$.study",
                "value": {"name": "N", "sectionNumber": "1"},
            }
        ],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    text = r.format_text()
    assert "Validation" in text
    assert "R1" in text
    assert "Study (i1)" in text
    assert "$.study" in text


def test_format_text_failed_without_path():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="",
        message="",
        errors=[{"value": {"custom": "xxx"}}],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    text = r.format_text()
    # details are present; entity/id missing so line falls through to 'extras'
    assert "custom=xxx" in text


def test_format_text_truncates_errors_beyond_ten():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="",
        message="",
        errors=[{"instance_id": f"i{i}", "entity": "X"} for i in range(15)],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    text = r.format_text()
    assert "and 5 more" in text


def test_format_text_lists_ct_packages_loaded():
    r = CoreValidationResult(
        file_path="f",
        ct_packages_available=5,
        ct_packages_loaded=["sdtmct", "adamct"],
    )
    text = r.format_text()
    assert "sdtmct, adamct" in text


def test_format_text_handles_empty_ct_packages():
    r = CoreValidationResult(ct_packages_loaded=[])
    assert "None" in r.format_text()


def test_format_text_failed_with_exec_errors():
    finding = _make_finding(n=1)
    r = CoreValidationResult(
        findings=[finding], execution_errors=[{"x": 1}], rules_executed=1
    )
    text = r.format_text()
    assert "Plus 1 rule execution errors" in text


def test_format_text_failed_without_parts_shows_raw_error():
    """Error without entity, instance_id, path, or details falls through to 'raw'."""
    finding = CoreRuleFinding(
        rule_id="R1", description="", message="", errors=[{"error": "boom"}]
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    text = r.format_text()
    # "error" field appears in the formatted error fallback
    assert "R1" in text
    assert "boom" in text


# ---------------------------------------------------------------------------
# CoreValidationResult.to_dict
# ---------------------------------------------------------------------------


def test_to_dict_shape():
    finding = _make_finding(n=2)
    r = CoreValidationResult(
        findings=[finding],
        execution_errors=[{"x": 1}],
        rules_executed=3,
        ct_packages_available=2,
        ct_packages_loaded=["sdtmct"],
        file_path="path.json",
        version="4-0",
    )
    d = r.to_dict()
    assert d["file"] == "path.json"
    assert d["version"] == "4-0"
    assert d["is_valid"] is False
    assert d["rules_executed"] == 3
    assert d["finding_count"] == 2
    assert d["execution_error_count"] == 1
    assert d["ct_packages_available"] == 2
    assert d["ct_packages_loaded"] == ["sdtmct"]
    assert len(d["findings"]) == 1
    assert d["findings"][0]["rule_id"] == "R1"


# ---------------------------------------------------------------------------
# CoreValidationResult.to_errors
# ---------------------------------------------------------------------------


def test_to_errors_with_entity_and_path():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="desc",
        message="msg",
        errors=[
            {
                "instance_id": "i1",
                "entity": "Study",
                "path": "$.study.name",
            }
        ],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    errs = r.to_errors()
    messages = [e["message"] for e in errs.to_dict()]
    assert any("Study (i1)" in m and "$.study.name" in m for m in messages)


def test_to_errors_with_instance_only():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="desc",
        message="",
        errors=[{"instance_id": "i1"}],  # no entity, no path
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    errs = r.to_errors()
    messages = [e["message"] for e in errs.to_dict()]
    assert any("i1" in m for m in messages)


def test_to_errors_with_detail_field():
    """Test that non-dict errors pass through the 'detail' path."""
    finding = CoreRuleFinding(
        rule_id="R1",
        description="desc",
        message="msg",
        errors=["scalar error"],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    errs = r.to_errors()
    messages = [e["message"] for e in errs.to_dict()]
    # description + ": scalar error" (from detail key) — no location trailer
    assert any("scalar error" in m for m in messages)


def test_to_errors_without_location_or_detail():
    finding = CoreRuleFinding(
        rule_id="R1",
        description="",
        message="simple",
        errors=[{"error": "boom"}],
    )
    r = CoreValidationResult(findings=[finding], rules_executed=1)
    errs = r.to_errors()
    messages = [e["message"] for e in errs.to_dict()]
    # Bare description comes through; no brackets
    assert any("simple" in m for m in messages)


# ---------------------------------------------------------------------------
# No rules ran / rules or CT not loaded
# ---------------------------------------------------------------------------

_RULES = {"rule_id": "", "error": "Rules not loaded", "detail": "timeout"}
_CT = {"rule_id": "", "error": "CT not loaded", "detail": "sdtmct-1: timeout"}


def test_no_rules_ran_is_not_valid():
    r = CoreValidationResult(execution_errors=[_RULES])
    assert r.is_valid is False
    assert r.to_dict()["is_valid"] is False
    assert r.to_dict()["load_errors"] == ["Rules not loaded: timeout"]
    text = r.format_text()
    assert "NOT VALIDATED - No rules ran." in text
    assert "Rules not loaded: timeout" in text
    assert "PASSED" not in text
    assert [e["message"] for e in r.to_errors().to_dict()] == [
        "Not validated: no rules ran",
        "Rules not loaded: timeout",
    ]


def test_ct_not_loaded_is_reported_and_validity_follows_the_findings():
    r = CoreValidationResult(execution_errors=[_CT], rules_executed=1)
    assert r.is_valid is True
    text = r.format_text()
    assert "CT not loaded: sdtmct-1: timeout" in text
    assert "Validation PASSED - No issues found." in text
    assert [e["message"] for e in r.to_errors().to_dict()] == [
        "CT not loaded: sdtmct-1: timeout"
    ]


def test_load_errors_are_not_counted_as_rule_execution_errors():
    r = CoreValidationResult(
        execution_errors=[_CT, {"rule_id": "CORE-1", "error": "crashed"}],
        rules_executed=1,
    )
    assert r.load_errors == ["CT not loaded: sdtmct-1: timeout"]
    assert "1 rule execution errors" in r.format_text()
