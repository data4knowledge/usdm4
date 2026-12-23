"""Every C-code that usdm4 sets is in the packaged controlled terminology."""

import os
import pathlib

import pytest
from simple_error_log.errors import Errors

from usdm4.assembler import m11_phase_aliases
from usdm4.builder.builder import Builder
from usdm4.ct import codes


def _root_path():
    base = pathlib.Path(__file__).parent.parent.parent.parent.resolve()
    return os.path.join(base, "src/usdm4")


def _named(kind: type) -> dict:
    """The upper case names in the module that hold a value of ``kind``."""
    return {
        name: value
        for name, value in vars(codes).items()
        if name.isupper() and isinstance(value, kind)
    }


# A list of texts, such as STRATIFIED_ASSIGNMENT, holds no codes.
TABLES = {
    name: table
    for name, table in _named(list).items()
    if all(isinstance(entry, tuple) for entry in table)
}
SINGLE = {
    name: code for name, code in _named(str).items() if not name.startswith("NCIT_")
}
BY_NAME = {
    name: table for name, table in _named(dict).items() if name != "IDENTIFIER_TYPE"
}
# The M11 terms are keyed by the C-code, the others hold it.
CODES = (
    [(name, code) for name, code in SINGLE.items()]
    + [(name, code) for name, table in TABLES.items() for _, code in table]
    + [
        (name, code)
        for name, table in BY_NAME.items()
        for code in (table if name == "M11_TRIAL_PHASE_PTS" else table.values())
    ]
)


@pytest.fixture(scope="module")
def builder():
    return Builder(_root_path(), Errors())


@pytest.mark.parametrize("name, code", CODES)
def test_the_code_is_in_the_ct(builder, name, code):
    built = builder.cdisc_code(code)
    assert built is not None, f"{name} {code}"
    assert built.code == code
    assert built.decode


@pytest.mark.parametrize("name", TABLES)
def test_a_label_means_one_code(name):
    labels = [label for labels, _ in TABLES[name] for label in labels]
    assert len(labels) == len(set(labels))
    assert labels == [label.upper() for label in labels]


@pytest.mark.parametrize("name", TABLES)
def test_a_code_has_one_entry(name):
    table_codes = [code for _, code in TABLES[name]]
    assert len(table_codes) == len(set(table_codes))


@pytest.mark.parametrize(
    "code, term", [codes.ACTIVE_INGREDIENT, *codes.IDENTIFIER_TYPE.values()]
)
def test_codes_with_their_own_term_are_not_in_the_ct(builder, code, term):
    """They carry their own term only because no codelist has them. When one
    does, the entry goes and the CT gives the term."""
    assert term
    assert builder.cdisc_ct_library.cl_by_term(code) is None


def test_code_for():
    assert codes.code_for(codes.SEX, "MALE") == "C20197"
    assert codes.code_for(codes.SEX, "OTHER") is None


class TestM11TrialPhaseTerms:
    def test_has_the_eleven_terms_of_the_codelist(self):
        assert len(codes.M11_TRIAL_PHASE_PTS) == 11

    def test_every_phase_can_be_read(self):
        phases = {code for _, code in codes.PHASE}
        assert set(codes.M11_TRIAL_PHASE_PTS) <= phases

    def test_terms_are_the_m11_ones(self):
        assert codes.M11_TRIAL_PHASE_PTS["C15600"] == "Phase 1"
        assert codes.M11_TRIAL_PHASE_PTS["C217024"] == "Phase 2/Phase 3/Phase 4"

    def test_still_importable_from_the_assembler(self):
        assert m11_phase_aliases.M11_TRIAL_PHASE_PTS is codes.M11_TRIAL_PHASE_PTS
