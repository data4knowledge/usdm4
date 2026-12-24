"""Tests for CoreValidator. The rules and the CDISC Library are faked, so no
rule of the engine runs here: that is in the integration tests."""

import json
import os
from unittest.mock import patch

import pytest
from simple_error_log.errors import Errors

from usdm4.core.core_validator import CoreValidator
from usdm4.utility.cdisc_library import CDISCLibraryError

FINDING = {"ds": {"errors": [{"value": "bad_data"}]}}


@pytest.fixture
def validator(tmp_path):
    return CoreValidator(cache_dir=str(tmp_path / "cache"), api_key="key")


@pytest.fixture
def usdm_file(tmp_path):
    """The smallest file that is accepted, with a code of one CT version."""
    file = tmp_path / "study.json"
    file.write_text(json.dumps({"study": {"codeSystemVersion": "2025-09-26"}}))
    return str(file)


@pytest.fixture
def run(validator, usdm_file):
    """Validate the file with these rules. ``answers`` gives what the engine
    answers for each, by rule id; an exception is raised."""

    def _run(rules, answers, version="4-0"):
        manager = validator.cache_manager
        manager.cache_rules("usdm", version, rules)
        manager.cache_ct_packages(["ddfct-2025-09-26", "sdtmct-2024-09-27"])
        manager.cache_ct_package_data("ddfct-2025-09-26", {"C1": {}})

        def answer(rule):
            result = answers.get(rule["core_id"], {})
            if isinstance(result, Exception):
                raise result
            return result

        with patch("cdisc_rules_engine.rules_engine.RulesEngine") as engine:
            engine.return_value.validate_single_rule.side_effect = answer
            result = validator.validate(usdm_file, version=version)
        assert result.ct_packages_loaded == ["ddfct-2025-09-26"]
        assert result.ct_packages_available == 2
        return result

    return _run


class TestFile:
    def test_missing(self, validator, tmp_path):
        with pytest.raises(FileNotFoundError):
            validator.validate(str(tmp_path / "nope.json"))

    def test_not_json(self, validator, tmp_path):
        file = tmp_path / "study.txt"
        file.write_text("{}")
        with pytest.raises(ValueError, match="Expected a JSON file"):
            validator.validate(str(file))

    def test_not_usdm(self, validator, tmp_path):
        file = tmp_path / "other.json"
        file.write_text(json.dumps({"other": "data"}))
        with pytest.raises(ValueError, match="missing 'study' key"):
            validator.validate(str(file))


class TestRun:
    def test_findings_and_execution_errors(self, run):
        rules = [
            {
                "core_id": "CORE-1",
                "description": "Rule 1",
                "actions": [
                    {"params": {"message": "Message 1"}},
                    {"params": {"message": "Second action"}},
                ],
            },
            {"core_id": "CORE-2"},
            {"core_id": "CORE-3", "actions": []},
            {"core_id": "CORE-4"},
        ]
        column_error = {"error": "Column not found in data"}
        answers = {
            "CORE-1": {"ds": {"errors": [{"value": "bad"}, column_error]}},
            "CORE-3": FINDING,
            "CORE-4": RuntimeError("crash"),
        }
        result = run(rules, answers)

        assert result.rules_executed == 3
        assert [(f.rule_id, f.description, f.message) for f in result.findings] == [
            ("CORE-1", "Rule 1", "Message 1"),
            ("CORE-3", "", ""),
        ]
        assert result.finding_count == 2
        assert result.execution_errors == [
            column_error,
            {
                "rule_id": "CORE-4",
                "error": "Rule execution crashed",
                "detail": "RuntimeError('crash')",
            },
        ]

    def test_every_rule_crashes(self, run):
        """Nothing was checked, so the result is not valid."""
        result = run([{"core_id": "CORE-1"}], {"CORE-1": RuntimeError("crash")})
        assert result.rules_executed == 0
        assert result.is_valid is False
        assert "NOT VALIDATED" in result.format_text()

    @pytest.mark.parametrize(
        "version, ddf_id, level",
        [
            ("4-0", "DDF00014", Errors.WARNING),
            ("4-0", "DDF00010", Errors.ERROR),
            ("4-0", "DDF99999", Errors.ERROR),
            ("3-0", "", Errors.ERROR),
        ],
        ids=["warning", "error", "not a d4k rule", "not in this USDM version"],
    )
    def test_finding_has_the_level_of_its_ddf_rule(self, run, version, ddf_id, level):
        references = [
            {"Origin": "USDM Conformance Rules", "Rule_Identifier": {"Id": ddf_id}}
        ]
        standard = {"Name": "USDM", "Version": "4.0", "References": references}
        rule = {"core_id": "CORE-1", "authorities": [{"Standards": [standard]}]}
        result = run([rule], {"CORE-1": FINDING}, version)
        assert [(f.ddf_id, f.level) for f in result.findings] == [(ddf_id, level)]
        assert result.is_valid is (level == Errors.WARNING)

    def test_not_loaded_is_not_valid_and_not_carried_over(self, validator, usdm_file):
        """The result says why nothing ran. A second run on the same validator
        starts with no load errors of its own."""
        manager = validator.cache_manager
        with patch.object(manager, "_fetch", side_effect=CDISCLibraryError("down")):
            for _ in range(2):
                result = validator.validate(usdm_file)
                assert result.is_valid is False
                assert result.load_errors == [
                    "CT not loaded: down",
                    "Rules not loaded: down",
                ]

    def test_one_ct_package_not_loaded(self, validator, usdm_file):
        manager = validator.cache_manager
        manager.cache_rules("usdm", "4-0", [{"core_id": "CORE-1"}])
        manager.cache_ct_packages(["ddfct-2025-09-26", "sdtmct-2025-09-26"])
        manager.cache_ct_package_data("sdtmct-2025-09-26", {"C1": {}})
        with (
            patch.object(manager, "_fetch", side_effect=CDISCLibraryError("down")),
            patch("cdisc_rules_engine.rules_engine.RulesEngine"),
        ):
            result = validator.validate(usdm_file)
        assert result.ct_packages_loaded == ["sdtmct-2025-09-26"]
        assert result.load_errors == ["CT not loaded: down"]

    def test_nothing_is_kept_from_the_last_file(self, run):
        """The engine's cache and its data service are single instances."""
        from cdisc_rules_engine.config import config
        from cdisc_rules_engine.services.cache import CacheServiceFactory
        from cdisc_rules_engine.services.data_services import USDMDataService

        cache = CacheServiceFactory(config).get_cache_service()
        cache.add("stale", "data")
        cache.dataset_cache["stale"] = "data"
        with patch.object(USDMDataService, "_instance", "stale"):
            run([], {})
            assert USDMDataService._instance is None
        assert cache.get("stale") is None
        assert "stale" not in cache.dataset_cache

    def test_environment_is_left_alone(self, run, monkeypatch):
        monkeypatch.delenv("CDISC_LIBRARY_API_KEY", raising=False)
        before = dict(os.environ)
        run([{"core_id": "CORE-1"}], {})
        assert "CDISC_LIBRARY_API_KEY" not in os.environ
        assert before.keys() <= os.environ.keys()


class TestExtractCTVersions:
    def test_nested(self):
        data = {
            "study": {
                "codeSystemVersion": "2023",
                "nested": [
                    {"codeSystemVersion": "2024"},
                    [{"codeSystemVersion": "2025"}, {"codeSystemVersion": "2025"}],
                    "text",
                ],
            }
        }
        assert CoreValidator._extract_ct_versions(data) == {"2023", "2024", "2025"}

    def test_empty(self):
        assert CoreValidator._extract_ct_versions({}) == set()


# ------------------------------------------------------------------
# _classify_errors
# ------------------------------------------------------------------


class TestClassifyErrorsEdgeCases:
    def test_non_dict_items_are_skipped(self):
        """Non-dict items in the results list should be silently skipped."""
        results = {
            "dataset": [
                "not a dict",
                42,
                {"errors": [{"value": "real"}]},
            ]
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 1
        assert real[0]["value"] == "real"

    def test_outside_scope_is_execution_error(self):
        """'Outside scope' should be classified as execution error."""
        results = {"ds": {"errors": [{"error": "Outside scope"}]}}
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 0
        assert len(exec_) == 1

    def test_operation_execution_error_is_execution_error(self):
        """'Error occurred during operation execution' should be classified as
        execution error.

        Added after a corpus run surfaced thousands of false 'findings' caused
        by a pandas merge bug inside the rules engine — those errors are not
        validation findings and must not surface as such.
        """
        results = {
            "ds": {
                "errors": [
                    {"error": "Error occurred during operation execution"},
                ]
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 0
        assert len(exec_) == 1

    def test_non_dict_errors_are_real(self):
        """Non-dict error entries should be treated as real errors."""
        results = {"ds": {"errors": ["string error"]}}
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 1
        assert real[0] == "string error"


# ------------------------------------------------------------------
# _classify_errors — executionStatus-based classification (issue #54)
# ------------------------------------------------------------------


class TestClassifyErrorsByExecutionStatus:
    """Classification must follow the engine's executionStatus, matching the
    CORE CLI report: skipped results are dropped, issue-reported errors are
    findings, execution-error errors are execution errors. Without this,
    every rule/entity mismatch ('Column not found in data' on a skipped
    result) floods execution_errors — 6,749 of them on one file."""

    def test_skipped_results_are_ignored(self):
        results = {
            "ds": {
                "executionStatus": "skipped",
                "errors": [{"error": "Column not found in data"}] * 100,
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert real == []
        assert exec_ == []

    def test_issue_reported_errors_are_findings(self):
        results = {
            "ds": {
                "executionStatus": "issue reported",
                "errors": [{"value": "a"}, {"value": "b"}],
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 2
        assert exec_ == []

    def test_issue_reported_wins_over_legacy_error_text(self):
        """An issue-reported result is a finding even if its error text
        happens to match the legacy execution-error string set."""
        results = {
            "ds": {
                "executionStatus": "issue reported",
                "errors": [{"error": "Domain not found"}],
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 1
        assert exec_ == []

    def test_execution_error_status(self):
        results = {
            "ds": {
                "executionStatus": "execution error",
                "errors": [{"error": "rule evaluation error - operation failed"}],
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert real == []
        assert len(exec_) == 1

    def test_missing_status_falls_back_to_error_text(self):
        results = {
            "ds": {
                "errors": [
                    {"error": "Outside scope"},
                    {"value": "real finding"},
                ]
            }
        }
        real, exec_ = CoreValidator._classify_errors(results)
        assert len(real) == 1
        assert len(exec_) == 1


# ------------------------------------------------------------------
# _load_standard_schema — bundled CORE USDM schemas (issue #54)
# ------------------------------------------------------------------


class TestLoadStandardSchema:
    def test_loads_bundled_4_0_schema(self):
        schema = CoreValidator._load_standard_schema("4-0")
        assert schema.get("title") == "Wrapper"
        assert "$defs" in schema and len(schema["$defs"]) > 50

    def test_loads_bundled_3_0_schema(self):
        schema = CoreValidator._load_standard_schema("3-0")
        assert schema.get("title") == "Wrapper"

    def test_unknown_version_returns_empty_dict(self):
        assert CoreValidator._load_standard_schema("9-9") == {}
