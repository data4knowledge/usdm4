"""The dates, durations and booleans read from the input's text."""

import datetime

import pytest
from simple_error_log.errors import Errors

from usdm4.assembler import parsing
from usdm4.assembler.parsing import iso8601_duration, to_boolean, to_date


@pytest.fixture
def errors():
    return Errors()


class TestToDate:
    @pytest.mark.parametrize(
        "text, expected",
        [
            ("2024-01-15", datetime.datetime(2024, 1, 15)),
            ("01/15/2024", datetime.datetime(2024, 1, 15)),
            ("  15 January 2024  ", datetime.datetime(2024, 1, 15)),
            ("2024-01-15 14:30:00", datetime.datetime(2024, 1, 15, 14, 30)),
        ],
    )
    def test_date(self, errors, text, expected):
        assert to_date(text, errors) == expected
        assert errors.count() == 0

    @pytest.mark.parametrize(
        "text", ["2024-01", "March 2024", "2024", "4 June", "10:30"]
    )
    def test_part_of_a_date_is_not_a_date(self, errors, text):
        """No part is made up, whatever day the test runs on."""
        assert to_date(text, errors) is None
        assert errors.error_count() == 0
        assert f"'{text}' is not a full date" in errors.dump(Errors.WARNING)

    @pytest.mark.parametrize("text", [None, "", "   "])
    def test_no_text_is_silent(self, errors, text):
        assert to_date(text, errors) is None
        assert errors.count() == 0

    def test_other_text_is_a_warning(self, errors):
        assert to_date("Not applicable", errors) is None
        assert errors.error_count() == 0
        assert "No date detected for 'Not applicable'" in errors.dump(Errors.WARNING)

    def test_long_text_is_cut_in_the_warning(self, errors):
        assert to_date("x" * 100, errors) is None
        assert f"'{'x' * 80}…'" in errors.dump(Errors.WARNING)

    def test_unexpected_exception_is_an_error(self, errors, monkeypatch):
        def fail(text, **kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(parsing.parser, "parse", fail)
        assert to_date("2024-01-15", errors) is None
        assert errors.error_count() == 1


class TestIso8601Duration:
    @pytest.mark.parametrize(
        "units, expected",
        [
            (["Y", "YR", "YRS", "YEAR", "YEARS"], "P5Y"),
            (["MTH", "MTHS", "MONTH", "MONTHS"], "P5M"),
            (["W", "WK", "WKS", "WEEK", "WEEKS"], "P5W"),
            (["D", "DY", "DYS", "DAY", "DAYS"], "P5D"),
            (["H", "HR", "HRS", "HOUR", "HOURS"], "PT5H"),
            (["M", "MIN", "MINS", "MINUTE", "MINUTES"], "PT5M"),
            (["S", "SEC", "SECS", "SECOND", "SECONDS"], "PT5S"),
        ],
    )
    def test_units(self, errors, units, expected):
        for unit in units:
            assert iso8601_duration(5, unit, errors) == expected
            assert iso8601_duration(5, f" {unit.lower()} ", errors) == expected
        assert errors.count() == 0

    @pytest.mark.parametrize("unit", ["DAYS", "", "   ", None])
    def test_zero_needs_no_unit(self, errors, unit):
        assert iso8601_duration(0, unit, errors) == "PT0M"
        assert errors.count() == 0

    @pytest.mark.parametrize("unit", ["fortnight", "", None])
    def test_unknown_unit_is_a_warning(self, errors, unit):
        assert iso8601_duration(5, unit, errors) == "PT0M"
        assert "Failed to encode ISO8601 duration" in errors.dump(Errors.WARNING)


class TestToBoolean:
    @pytest.mark.parametrize("text", ["true", "TRUE", "1", "yes", "Yes", "y"])
    def test_true(self, text):
        assert to_boolean(text) is True

    @pytest.mark.parametrize("text", ["false", "0", "no", "n", "maybe", "", None])
    def test_false(self, text):
        assert to_boolean(text) is False
