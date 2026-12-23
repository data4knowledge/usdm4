"""The whole USDM for each saved input, compared with the saved output.

Any change to what the assembler builds shows here (GitHub 124). Studies with
several arms, devices or designs are compared where they are built, in
``tests/usdm4/assembler``; ``test_timeline_pin.py`` does the same for the
timeline alone.
"""

import pytest

from tests.usdm4.helpers.saved_output import assert_study_matches_saved


def test_minimum(assemble, minimum_assembler_input) -> None:
    assert_study_matches_saved(assemble(minimum_assembler_input), "minimum")


@pytest.mark.parametrize("stem", ["IG_Example_Source_CPT", "TCBCPT_02", "full"])
def test_saved_input(assemble, protocol_input, stem) -> None:
    assert_study_matches_saved(assemble(protocol_input(stem)), stem)
