"""Compare output with the copy saved in ``tests/usdm4/test_files``.

To save new expected files, run the tests once with ``USDM4_SAVE_EXPECTED=1``,
then again without it. Only ever re-save on purpose: a re-save is a statement
that the new output is the right output.
"""

import json
import os
from collections.abc import Iterator

from tests.usdm4.helpers.files import read_json_file, write_json_file
from usdm4.assembler.assembler import Assembler

SAVE_VARIABLE = "USDM4_SAVE_EXPECTED"
STUDY_DIR = "assembler_output"
MAX_SHOWN = 20


def assert_matches_saved(sub_dir: str, filename: str, actual: str) -> None:
    """``actual``, a JSON string, equals the saved file. A failure lists the
    places that differ, since two whole studies are too large to read."""
    if os.environ.get(SAVE_VARIABLE):
        write_json_file(sub_dir, filename, actual)
    expected = json.loads(read_json_file(sub_dir, filename))
    found = list(differences(expected, json.loads(actual)))
    shown = "\n".join(found[:MAX_SHOWN])
    assert not found, f"{filename}: {len(found)} differences\n{shown}"


def assert_study_matches_saved(assembler: Assembler, name: str) -> None:
    """The whole USDM the assembler built equals ``expected_<name>.json``. The
    study id is a new UUID on every run, so it is left out."""
    wrapper = json.loads(assembler.wrapper("usdm4-tests", "0.0.1").to_json())
    wrapper["study"]["id"] = None
    assert_matches_saved(STUDY_DIR, f"expected_{name}.json", json.dumps(wrapper))


def differences(expected, actual, path: str = "$") -> Iterator[str]:
    """Each place where two JSON values differ."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(expected.keys() | actual.keys()):
            if key not in actual:
                yield f"{path}.{key}: missing"
            elif key not in expected:
                yield f"{path}.{key}: not expected"
            else:
                yield from differences(expected[key], actual[key], f"{path}.{key}")
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            yield f"{path}: {len(expected)} items expected, {len(actual)} found"
        for index, pair in enumerate(zip(expected, actual)):
            yield from differences(*pair, f"{path}[{index}]")
    elif type(expected) is not type(actual) or expected != actual:
        yield f"{path}: {expected!r} expected, {actual!r} found"
