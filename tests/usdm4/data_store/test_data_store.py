"""Direct tests for DataStore, DataStoreErrorLocation, and DecompositionError.

Exercises the load/decompose happy path and every error branch with
small, hand-built JSON documents written to a tmp_path.
"""

import json

import pytest

from usdm4.data_store.data_store import (
    DataStore,
    DataStoreErrorLocation,
    DecompositionError,
)


# ---------------------------------------------------------------------------
# DataStoreErrorLocation
# ---------------------------------------------------------------------------


def test_error_location_to_dict_and_str():
    loc = DataStoreErrorLocation("$.a", "Klass", "attr")
    assert loc.to_dict() == {"path": "$.a", "klass": "Klass", "attribute": "attr"}
    # __str__ includes all three fields
    s = str(loc)
    assert "Klass" in s
    assert "attr" in s
    assert "$.a" in s


# ---------------------------------------------------------------------------
# DecompositionError
# ---------------------------------------------------------------------------


def test_decomposition_error_str_includes_message():
    loc = DataStoreErrorLocation("$", "Study", "id")
    err = DecompositionError(loc, "missing id attribute")
    assert "missing id attribute" in str(err)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write(tmp_path, payload):
    p = tmp_path / "study.json"
    p.write_text(json.dumps(payload))
    return str(p)


def _valid_study_payload():
    """Minimal decomposable study doc with a handful of nested instances."""
    return {
        "study": {
            "id": "S1",
            "instanceType": "Study",
            "versions": [
                {"id": "V1", "instanceType": "StudyVersion"},
                {"id": "V2", "instanceType": "StudyVersion"},
            ],
            "sponsor": {"id": "SP1", "instanceType": "Sponsor"},
        }
    }


# ---------------------------------------------------------------------------
# Happy path — decompose builds the indexes
# ---------------------------------------------------------------------------


def test_decompose_builds_indexes(tmp_path):
    path = _write(tmp_path, _valid_study_payload())
    ds = DataStore(path)
    ds.decompose()

    # Instance lookup by id
    assert ds.instance_by_id("V1")["id"] == "V1"
    assert ds.instance_by_id("SP1")["id"] == "SP1"
    assert ds.instance_by_id("unknown") is None

    # Instances by klass
    versions = ds.instances_by_klass("StudyVersion")
    assert len(versions) == 2
    assert ds.instances_by_klass("not-a-klass") == []

    # Where each one is
    assert ds.path_of(ds.data) == "$"
    assert ds.path_of(ds.instance_by_id("V2")) == "$.Study.StudyVersion[1]"
    assert ds.parent_of(ds.instance_by_id("V2")) is ds.data["study"]
    assert ds.parent_of(ds.data["study"]) is ds.data

    # Every instance, a parent before its children
    assert [i["id"] for i in ds.all_instances()] == ["S1", "V1", "V2", "SP1"]


def test_decompose_null_study_id_rewritten(tmp_path):
    payload = _valid_study_payload()
    payload["study"]["id"] = None
    path = _write(tmp_path, payload)
    ds = DataStore(path)
    ds.decompose()
    assert ds.data["study"]["id"] == "$root.study.id"


# ---------------------------------------------------------------------------
# nearest — the instance itself or the nearest one around it
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "klasses, expected",
    [
        ("Study", "S1"),
        (["Study"], "S1"),
        (["Study", "StudyVersion"], "V1"),
        ("NoSuchKlass", None),
    ],
)
def test_nearest(tmp_path, klasses, expected):
    ds = DataStore(_write(tmp_path, _valid_study_payload()))
    ds.decompose()
    found = ds.nearest(ds.instance_by_id("V1"), klasses)
    assert (found or {}).get("id") == expected


# ---------------------------------------------------------------------------
# decompose — error branches
# ---------------------------------------------------------------------------


def test_decompose_missing_study_raises(tmp_path):
    path = _write(tmp_path, {"notstudy": {}})
    ds = DataStore(path)
    with pytest.raises(DecompositionError) as ex:
        ds.decompose()
    assert "missing study attribute" in str(ex.value)


def test_decompose_missing_study_id_raises(tmp_path):
    path = _write(tmp_path, {"study": {"instanceType": "Study"}})
    ds = DataStore(path)
    with pytest.raises(DecompositionError) as ex:
        ds.decompose()
    assert "missing id attribute" in str(ex.value)


def test_decompose_child_missing_id_raises(tmp_path):
    payload = {
        "study": {
            "id": "S1",
            "instanceType": "Study",
            "versions": [
                {"instanceType": "StudyVersion"}  # no id
            ],
        }
    }
    path = _write(tmp_path, payload)
    ds = DataStore(path)
    with pytest.raises(DecompositionError) as ex:
        ds.decompose()
    assert "missing id attribute" in str(ex.value)


def test_decompose_child_missing_instance_type_raises(tmp_path):
    payload = {
        "study": {
            "id": "S1",
            "instanceType": "Study",
            "versions": [
                {"id": "V1"}  # no instanceType
            ],
        }
    }
    path = _write(tmp_path, payload)
    ds = DataStore(path)
    with pytest.raises(DecompositionError) as ex:
        ds.decompose()
    assert "missing instanceType attribute" in str(ex.value)


def test_every_instance_with_the_same_id_is_kept(tmp_path):
    payload = _valid_study_payload()
    payload["study"]["versions"] = [
        {
            "id": "V1",
            "instanceType": "StudyVersion",
            "titles": [{"id": f"T{n}", "instanceType": "StudyTitle"}],
        }
        for n in (1, 2)
    ]
    ds = DataStore(_write(tmp_path, payload))
    ds.decompose()
    first, second = ds.instances_by_klass("StudyVersion")
    assert ds.instances_by_id("V1") == [first, second]
    assert ds.instance_by_id("V1") is second
    assert ds.path_of(first) == "$.Study.StudyVersion[0]"
    assert ds.path_of(second) == "$.Study.StudyVersion[1]"
    assert ds.nearest(ds.instance_by_id("T1"), "StudyVersion") is first
    assert ds.nearest(ds.instance_by_id("T2"), "StudyVersion") is second
