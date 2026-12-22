"""The assembler run on input saved from usdm4_protocol M11 imports.

The minimum fixture shows that a study can be built. These tests check that the
values a real import sends are still there, correctly held, when the USDM has
been written to JSON and loaded back (GitHub 119). Both protocols are made-up
examples.
"""

import json
import pathlib

import pytest
from simple_error_log.errors import Errors

from usdm4 import USDM4
from usdm4.api.extensions_d4k import CS_EXT_URL, OV_EXT_URL, SAL_EXT_URL
from usdm4.api.study_version import StudyVersion
from usdm4.api.wrapper import Wrapper

INPUTS = pathlib.Path(__file__).parents[1] / "test_files" / "integration"


@pytest.fixture
def study_version(tmp_path: pathlib.Path):
    """Assembles a saved input, writes the USDM, and returns the loaded version."""

    def build(stem: str) -> StudyVersion:
        source = json.loads(
            (INPUTS / f"assembler_input_{stem}.json").read_text(encoding="utf-8")
        )
        errors = Errors()
        assembler = USDM4().assembler(errors)
        assembler.execute(source)
        assert assembler.study is not None, errors.dump(level=Errors.ERROR)
        path = tmp_path / f"{stem}_usdm.json"
        path.write_text(
            assembler.wrapper("usdm4-integration-tests", "0.0.1").to_json(),
            encoding="utf-8",
        )
        wrapper = Wrapper.model_validate_json(path.read_text(encoding="utf-8"))
        return wrapper.study.first_version()

    return build


def test_ig_example_cpt(study_version) -> None:
    """A medical expert with contact lines, a confidentiality statement and no
    sponsor approval date."""
    version = study_version("IG_Example_Source_CPT")

    expert = version.medical_expert()
    assert expert.personName.text == "Dr Exemplar Consultant"
    assert expert.contact_details() == (
        "Mobile: +44 7999 999 999\neMail: Ex.Consultant@ExemplarHospital.nhs.uk"
    )
    assert version.confidentiality_statement() == "All data is confidential"
    assert version.approval_date_text() is None
    assert version.get_extension(SAL_EXT_URL) is None


def test_tcbcpt_02(study_version) -> None:
    """A sponsor approval date, no confidentiality statement and an original
    protocol answer of "No"."""
    version = study_version("TCBCPT_02")

    assert [d.name for d in version.dateValues] == ["SPONSOR-APPROVAL-DATE"]
    assert version.approval_date_text() == "2025-10-14"
    assert version.get_extension(CS_EXT_URL) is None
    assert version.get_extension(OV_EXT_URL).valueBoolean is False
