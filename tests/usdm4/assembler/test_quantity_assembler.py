"""Tests for value and unit text read into Quantity and Duration objects."""

import os
import pathlib

import pytest
from simple_error_log.errors import Errors

from usdm4.assembler.quantity_assembler import QuantityAssembler
from usdm4.assembler.schema.study_design_schema import AdministrationDurationInput
from usdm4.builder.builder import Builder


def _root_path():
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


@pytest.fixture(scope="module")
def builder():
    # Module-scoped: first CT lookup on a fresh Builder is expensive.
    return Builder(_root_path(), Errors())


@pytest.fixture
def errors():
    return Errors()


@pytest.fixture
def assembler(builder, errors):
    builder.clear()
    return QuantityAssembler(builder, errors)


def _warnings(errors):
    return [e["message"] for e in errors.to_dict(Errors.WARNING)]


class TestQuantity:
    @pytest.mark.parametrize(
        "text, value, unit",
        [
            ("10 mg", 10.0, "Milligram"),
            ("1mg", 1.0, "Milligram"),
            ("  2.5 mg/kg ", 2.5, "Milligram per Kilogram"),
            ("5 mcg", 5.0, "Microgram"),
            ("5 \u00b5g", 5.0, "Microgram"),
            ("5 \u03bcg", 5.0, "Microgram"),
            ("6 weeks", 6.0, "Week"),
        ],
    )
    def test_value_and_unit(self, assembler, errors, text, value, unit):
        quantity = assembler.quantity(text, "dose")
        assert quantity.value == value
        assert quantity.unit.standardCode.decode == unit
        assert _warnings(errors) == []

    @pytest.mark.parametrize("text", [None, ""])
    def test_no_text(self, assembler, errors, text):
        assert assembler.quantity(text, "dose", warn_no_match=True) is None
        assert _warnings(errors) == []

    def test_free_text_warned_only_when_asked(self, assembler, errors):
        assert assembler.quantity("as required", "dose") is None
        assert _warnings(errors) == []
        assert assembler.quantity("as required", "dose", warn_no_match=True) is None
        assert _warnings(errors) == [
            "Could not parse dose 'as required' as value+unit; keeping raw text."
        ]

    def test_unknown_unit_always_warned(self, assembler, errors):
        assert assembler.quantity("10 zorbs", "dose") is None
        assert _warnings(errors) == [
            "Dose unit 'zorbs' not recognised; keeping raw text."
        ]


class TestUnit:
    def test_one_of_the_unit(self, assembler):
        quantity = assembler.unit(" mL ")
        assert quantity.value == 1.0
        assert quantity.unit.standardCode.decode == "Milliliter"

    def test_unknown_unit(self, assembler):
        assert assembler.unit("zorb") is None


class TestDuration:
    @pytest.mark.parametrize(
        "data, text, value",
        [
            ({"quantity": "2 weeks"}, None, 2.0),
            ({"description": "Two weeks", "quantity": "2 weeks"}, "Two weeks", 2.0),
            ({"quantity": "until progression"}, "until progression", None),
            (
                {"description": "Treatment", "quantity": "until progression"},
                "Treatment (until progression)",
                None,
            ),
        ],
    )
    def test_text_and_quantity(self, assembler, errors, data, text, value):
        duration = assembler.duration(AdministrationDurationInput(**data), "a dose")
        assert duration.text == text
        assert (duration.quantity.value if duration.quantity else None) == value
        assert duration.durationWillVary is False
        assert _warnings(errors) == []

    def test_will_vary(self, assembler):
        duration = assembler.duration(
            AdministrationDurationInput(will_vary=True, will_vary_reason="Weight"),
            "a dose",
        )
        assert duration.text == "Not stated"
        assert duration.durationWillVary is True
        assert duration.reasonDurationWillVary == "Weight"

    @pytest.mark.parametrize(
        "data",
        [
            None,
            AdministrationDurationInput(),
            AdministrationDurationInput(description=" ", quantity=" "),
        ],
    )
    def test_none_stated(self, assembler, errors, data):
        """DDF00033: a duration has a text or a quantity."""
        duration = assembler.duration(data, "a dose")
        assert duration.text == "Not stated"
        assert duration.quantity is None
        assert duration.durationWillVary is False
        assert duration.reasonDurationWillVary is None
        assert _warnings(errors) == [
            "No duration stated for a dose; recorded as 'Not stated'"
        ]
