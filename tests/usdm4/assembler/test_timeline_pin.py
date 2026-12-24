"""Pin of the timeline assembler's output — issue 63, parts 63.1 and 63.5.

63.1 recorded what ``TimelineAssembler`` built BEFORE the restructure, from
inputs in the old ``TimelineInput`` shape. 63.5 rewrote those inputs once,
mechanically, into ``ScheduleTimelineInput``; the restructured assembler
reproduces the 63.1 output exactly, apart from the differences listed in
the retired ``docs/timeline_assembler_plan.md`` 63.5 (git history), each
recorded with its reason.

Inputs live in ``tests/usdm4/test_files/timeline_pin/input_*.json`` (a
``source`` note, a ``converted`` note, and the ``soa`` list). Expected output
is written next to them as ``expected_*.json``.

To re-create the expected files, see ``tests/usdm4/helpers/saved_output.py``.
"""

import json

import pytest
from simple_error_log.errors import Errors

from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.api.serialize import serialize_as_json
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.builder.builder import Builder
from tests.usdm4.assembler.timeline.helpers import saved_timelines
from tests.usdm4.helpers.saved_output import assert_matches_saved

SUB_DIR = "timeline_pin"
CASES = [
    "minimal",
    "features",
    "nct05565742",
    "nct06454630",
    "nct04557384",
    "nct05197426",
    "nct05565742_r6",
    "nct02674152_r7",
    "nct03069989_r8",
]


@pytest.fixture(scope="module")
def builder():
    return Builder(PACKAGE_ROOT, Errors())


def _output(assembler: TimelineAssembler) -> str:
    """Everything the other assemblers read from the timeline assembler."""
    return json.dumps(
        {
            "timelines": assembler.timelines,
            "epochs": assembler.epochs,
            "encounters": assembler.encounters,
            "activities": assembler.activities,
            "conditions": assembler.conditions,
            "biomedical_concepts": assembler.biomedical_concepts,
            "biomedical_concept_surrogates": assembler.biomedical_concept_surrogates,
        },
        default=serialize_as_json,
    )


@pytest.mark.parametrize("case", CASES)
def test_timeline_pin(builder, case):
    builder.clear()
    assembler = TimelineAssembler(builder, Errors())
    assembler.execute(saved_timelines(case))
    assert_matches_saved(SUB_DIR, f"expected_{case}.json", _output(assembler))


def test_pin_is_deterministic(builder):
    """The pin is only worth having if the same input gives the same output
    twice — ids come from the builder's counter, reset by ``clear``."""
    outputs = []
    for _ in range(2):
        builder.clear()
        assembler = TimelineAssembler(builder, Errors())
        assembler.execute(saved_timelines("features"))
        outputs.append(_output(assembler))
    assert outputs[0] == outputs[1]
