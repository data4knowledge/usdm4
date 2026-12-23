"""Shared fixtures for assembler-driven integration tests.

These tests cover the full pipeline:

    AssemblerInput dict
        -> Assembler.execute
        -> Wrapper.model_dump
        -> JSON file
        -> validate (d4k) / validate_core (CDISC CORE)

The fixtures here build a *minimal valid* AssemblerInput. It is not meant to
exercise every assembler feature; it is the smallest payload that:

  * passes ``AssemblerInput.model_validate``,
  * runs ``Assembler.execute`` end-to-end without errors,
  * produces a Wrapper that serialises to JSON,
  * is conformant enough that d4k reports zero failing rules.

If you find yourself adding fields to make a new test pass, prefer extending
the dict in a test-local helper rather than bloating the fixture — the value
of this fixture is that it stays small and obviously correct.
"""

from __future__ import annotations

import json
import os
import pathlib
from collections.abc import Callable

import pytest
from simple_error_log.errors import Errors

from usdm4 import USDM4
from usdm4.assembler.assembler import Assembler


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------


def _root_path() -> str:
    """Repository-relative path to ``src/usdm4`` (matches conftest.py)."""
    base = pathlib.Path(__file__).resolve().parents[3]
    return os.path.join(base, "src/usdm4")


# ---------------------------------------------------------------------------
# Input fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def minimum_assembler_input() -> dict:
    """The smallest AssemblerInput we expect to round-trip cleanly.

    Mirrors the existing unit-test fixture in
    ``tests/usdm4/assembler/test_assembler.py`` but with a single SOA timeline
    so we exercise the timeline branch as well.
    """
    return {
        "identification": {
            "titles": {
                "brief": "Integration Test Study",
                "official": "Integration Test Study — Official",
            },
            "identifiers": [
                {"identifier": "NCT99999999", "scope": {"standard": "nct"}}
            ],
        },
        "document": {
            "document": {
                "label": "Integration Test Protocol",
                "version": "1.0",
                "status": "final",
                "template": "Test Template",
                "version_date": "2026-01-01",
            },
            "sections": [
                {
                    "section_number": "1",
                    "section_title": "Introduction",
                    "text": "Hello, world.",
                }
            ],
        },
        "population": {
            "label": "Integration Test Population",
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
            "label": "Integration Test Study Design",
            "rationale": "Test rationale",
            "trial_phase": "phase-1",
        },
        "study": {
            "name": {"acronym": "ITST"},
            "label": "Integration Test Study",
            "version": "1.0",
            "rationale": "Integration test",
        },
        "soa": [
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
        ],
    }


@pytest.fixture
def protocol_input() -> Callable[[str], dict]:
    """Reads an input saved from a usdm4_protocol M11 import, by its stem."""
    folder = pathlib.Path(__file__).parents[1] / "test_files" / "integration"

    def read(stem: str) -> dict:
        path = folder / f"assembler_input_{stem}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    return read


# ---------------------------------------------------------------------------
# Assembled-study fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def assemble() -> Callable[[dict], Assembler]:
    """Runs the assembler over an input and returns it, its study built.

    Fails the test outright if the assembler can't build a study — that is
    itself a regression we want surfaced.
    """

    def run(source: dict) -> Assembler:
        errors = Errors()
        assembler = Assembler(_root_path(), errors)
        assembler.execute(source)
        assert assembler.study is not None, (
            f"Assembler produced no Study. "
            f"Errors:\n{errors.dump(level=Errors.ERROR)}"
        )
        return assembler

    return run


@pytest.fixture
def assembled_study_json_path(
    assemble: Callable[[dict], Assembler],
    minimum_assembler_input: dict,
    tmp_path: pathlib.Path,
) -> pathlib.Path:
    """Run the assembler over the minimum input and write Wrapper JSON to disk."""
    assembler = assemble(minimum_assembler_input)
    wrapper = assembler.wrapper(name="usdm4-integration-tests", version="0.0.1")
    assert wrapper is not None, "Assembler.wrapper returned None"

    out_path = tmp_path / "assembled_minimum.json"
    with out_path.open("w") as fh:
        json.dump(wrapper.model_dump(by_alias=True), fh, default=str)
    return out_path


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------


@pytest.fixture
def usdm4_facade() -> USDM4:
    """A USDM4 facade with default cache settings."""
    return USDM4()
