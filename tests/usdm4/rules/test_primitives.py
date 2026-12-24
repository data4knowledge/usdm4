"""Tests for the rule body primitives (src/usdm4/rules/primitives.py).

All functions are pure data helpers.
"""

from usdm4.rules.primitives import (
    children,
    code_of,
    duplicate_values,
    duplicates_by,
    ids_of,
    is_specified,
)


# ---------------------------------------------------------------------------
# children
# ---------------------------------------------------------------------------


def test_children_returns_list_when_present():
    assert children({"items": [1, 2]}, "items") == [1, 2]


def test_children_handles_missing_attr():
    assert children({}, "items") == []


def test_children_handles_none_value():
    assert children({"items": None}, "items") == []


# ---------------------------------------------------------------------------
# duplicates_by
# ---------------------------------------------------------------------------


def test_duplicates_by_returns_only_duplicated_groups():
    items = [
        {"name": "A"},
        {"name": "B"},
        {"name": "A"},  # dupe of first
        {"name": "C"},
    ]
    result = duplicates_by(items, lambda x: x["name"])
    assert len(result) == 2
    assert all(it["name"] == "A" for it in result)


def test_duplicates_by_ignores_none_and_empty_keys():
    items = [
        {"name": None},
        {"name": None},
        {"name": ""},
        {"name": ""},
        {"name": "X"},
    ]
    assert duplicates_by(items, lambda x: x["name"]) == []


def test_duplicates_by_empty_input():
    assert duplicates_by([], lambda x: x["name"]) == []


# ---------------------------------------------------------------------------
# duplicate_values
# ---------------------------------------------------------------------------


def test_duplicate_values_returns_values_seen_more_than_once():
    assert duplicate_values(["a", "b", "a", "c", "b", "b"]) == ["a", "b"]


def test_duplicate_values_no_duplicates():
    assert duplicate_values(["a", "b", "c"]) == []


def test_duplicate_values_empty_and_none():
    assert duplicate_values([]) == []
    assert duplicate_values(None) == []


# ---------------------------------------------------------------------------
# ids_of and code_of
# ---------------------------------------------------------------------------


def test_ids_of_reads_one_id_or_a_list():
    assert ids_of({"armId": "A"}, "armId") == ["A"]
    assert ids_of({"elementIds": ["A", "", "B"]}, "elementIds") == ["A", "", "B"]


def test_ids_of_missing_or_none():
    assert ids_of({}, "armId") == []
    assert ids_of({"armId": None}, "armId") == []


def test_code_of():
    assert code_of({"code": "C1"}) == "C1"
    assert code_of(None) is None


# ---------------------------------------------------------------------------
# is_specified
# ---------------------------------------------------------------------------


def test_is_specified_no_value():
    for value in (None, "", [], {}):
        assert is_specified(value) is False


def test_is_specified_value():
    for value in ("x", [1], {"a": 1}, 5, 0, False):
        assert is_specified(value) is True
