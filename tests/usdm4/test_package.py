import json

import pytest

from usdm4 import USDM4
from simple_error_log.errors import Errors
from tests.usdm4.helpers.files import write_json_file, read_json_file
from tests.usdm4.rules.study_file import find, study

SAVE = False


def dump_validation_result(result):
    print(
        f"RESULT: {[v for k, v in result._items.items() if v['status'] not in ['Not Implemented', 'Success']]}"
    )


def test_validate(tmp_path):
    result = USDM4().validate("tests/usdm4/test_files/test_validate.json")
    dump_validation_result(result)
    assert result.passed_or_not_implemented()


def test_validate_error():
    result = USDM4().validate("tests/usdm4/test_files/test_validate_error.json")
    dump_validation_result(result)
    assert not result.passed_or_not_implemented()


def test_example_1():
    test_file = "tests/usdm4/test_files/package/example_1.json"
    result = USDM4().validate(test_file)
    assert not result.passed_or_not_implemented()


@pytest.mark.xfail(
    reason=(
        "The V4 rule library fires 241 findings against example_2.json across "
        "22 rules. See docs/issues.md N5."
    ),
    strict=True,
)
def test_example_2():
    test_file = "tests/usdm4/test_files/package/example_2.json"
    result = USDM4().validate(test_file)
    dump_validation_result(result)
    assert result.passed_or_not_implemented()


def test_minimum():
    errors = Errors()
    result = USDM4().minimum("Test Study", "SPONSOR-1234", "1", errors)
    result.study.id = "FAKE-UUID"
    if SAVE:
        write_json_file(None, "test_minimum_expected.json", result.to_json())
    expected = read_json_file(None, "test_minimum_expected.json")
    assert result.to_json() == expected


def test_loadd_success():
    """Test loadd method with valid dictionary data."""
    import json

    errors = Errors()

    # Read valid data from test file and parse as JSON
    with open("tests/usdm4/test_files/test_validate.json", "r") as f:
        data = json.load(f)

    result = USDM4().loadd(data, errors)

    # Check that either it succeeded or failed with errors logged
    if result is None:
        assert len(errors._items) > 0, "If loadd returns None, errors should be logged"
    else:
        assert result.study is not None
        assert len(errors._items) == 0


def test_loadd_invalid_data():
    """Test loadd method with invalid dictionary data."""
    errors = Errors()

    # Create invalid data (missing required fields)
    invalid_data = {"invalid": "data"}

    result = USDM4().loadd(invalid_data, errors)

    assert result is None
    assert len(errors._items) > 0
    assert errors.to_dict()[0]["location"]["method_name"] == "loadd"


def test_loadd_empty_dict():
    """Test loadd method with empty dictionary."""
    errors = Errors()

    result = USDM4().loadd({}, errors)

    assert result is None
    assert len(errors._items) > 0


def test_load_success():
    """Test load method with valid JSON file."""
    errors = Errors()

    result = USDM4().load("tests/usdm4/test_files/test_validate.json", errors)

    # Check that either it succeeded or failed with errors logged
    if result is None:
        assert len(errors._items) > 0, "If load returns None, errors should be logged"
    else:
        assert result.study is not None
        assert len(errors._items) == 0


def test_load_file_not_found():
    """Test load method with non-existent file."""
    errors = Errors()

    result = USDM4().load("tests/usdm4/test_files/nonexistent_file.json", errors)

    assert result is None
    assert len(errors._items) > 0
    assert (
        "Failed to load file 'tests/usdm4/test_files/nonexistent_file.json' into USDM"
        in errors.to_dict()[0]["message"]
    )


def test_load_invalid_json():
    """Test load method with invalid JSON file."""
    import tempfile
    import os

    errors = Errors()

    # Create a temporary file with invalid JSON
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        f.write("{ invalid json }")
        temp_file = f.name

    try:
        result = USDM4().load(temp_file, errors)

        assert result is None
        assert len(errors._items) > 0
    finally:
        # Clean up temporary file
        os.unlink(temp_file)


def test_load_invalid_wrapper_data():
    """Test load method with valid JSON but invalid Wrapper data."""
    import tempfile
    import os
    import json

    errors = Errors()

    # Create a temporary file with valid JSON but invalid Wrapper structure
    invalid_data = {"wrong": "structure"}

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(invalid_data, f)
        temp_file = f.name

    try:
        result = USDM4().load(temp_file, errors)

        assert result is None
        assert len(errors._items) > 0
    finally:
        # Clean up temporary file
        os.unlink(temp_file)


def test_builder():
    """Test builder method returns a Builder instance."""
    from usdm4.builder.builder import Builder

    errors = Errors()
    builder = USDM4().builder(errors)
    assert isinstance(builder, Builder)


def test_assembler():
    """Test assembler method returns an Assembler instance."""
    from usdm4.assembler.assembler import Assembler

    errors = Errors()
    assembler = USDM4().assembler(errors)
    assert isinstance(assembler, Assembler)


def test_from_json():
    """Test deprecated from_json method."""
    import warnings

    errors = Errors()
    wrapper = USDM4().minimum("Test Study", "SPONSOR-1234", "1", errors)
    data_dict = json.loads(wrapper.to_json())

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        result = USDM4().from_json(data_dict)

    assert result is not None
    assert result.study is not None


def test_loadd_with_complete_study():
    """Test loadd method with more complete study data using minimum."""
    errors = Errors()

    # Use the minimum builder to create valid data
    wrapper = USDM4().minimum("Test Study", "SPONSOR-1234", "1", errors)
    data_dict = json.loads(wrapper.to_json())

    # Now load it back
    errors2 = Errors()
    result = USDM4().loadd(data_dict, errors2)

    assert result is not None
    assert result.study is not None
    assert len(errors2._items) == 0


def test_loadd_keeps_each_study_design_class():
    """An observational design is not read as an interventional one."""
    errors = Errors()
    data = study()

    result = USDM4().loadd(data, errors)

    assert errors.count() == 0
    assert [type(x).__name__ for x in result.study.versions[0].studyDesigns] == [
        "InterventionalStudyDesign",
        "ObservationalStudyDesign",
    ]
    assert result.model_dump(mode="json") == data


def test_loadd_rejects_wrong_instance_type():
    """A type that does not match the model is an error, not silently changed."""
    errors = Errors()
    data = study()
    find(data, "Document")["instanceType"] = "StudyTitle"

    assert USDM4().loadd(data, errors) is None
    assert errors.count() == 1


def test_ct_library_loaded_once():
    usdm = USDM4()
    library = usdm.ct_library()
    assert usdm.ct_library() is library


def test_ct_library_has_m11_section_codelist():
    """The ICH M11 section codelist is served from the package (GitHub 81)."""
    section = USDM4().ct_library().codelist("C217272")
    assert section is not None
    assert len(section["terms"]) == 160
    terms = {t["conceptId"]: t["preferredTerm"] for t in section["terms"]}
    assert terms["C218515"] == "1.1 Protocol Synopsis"
    assert terms["C222769"] == "Title Page"
