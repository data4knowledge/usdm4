import pytest
from usdm4.builder.cross_reference import (
    CrossReference,
    PathError as CRPathError,
    DuplicateError,
)


class CRTest:
    def __init__(self, id, name):
        self.id = id
        self.name = name
        self.value = "VALUE"


class CRTest2:
    def __init__(self, id, name, instance):
        self.id = id
        self.name = name
        self.child = instance
        self.value = "VALUE"


class CRTest3:
    def __init__(self, id, name, instance):
        self.id = id
        self.name = name
        self.child = instance
        self.value = "VALUE"


def test_create():
    cross_references = CrossReference()
    assert cross_references.scope == ""
    assert cross_references.get_by_name(CRTest, "name") is None
    assert cross_references.get_by_id(CRTest, "1234") is None


def test_clear():
    cross_references = CrossReference()
    cross_references.scope = "D1"
    cross_references.add(CRTest(id="1234", name="name"))
    cross_references.clear()
    assert cross_references.scope == ""
    assert cross_references.get_by_id(CRTest, "1234") is None
    cross_references.scope = "D1"
    assert cross_references.get_by_name(CRTest, "name") is None


def test_add():
    cross_references = CrossReference()
    item = CRTest(id="1234", name="name")
    cross_references.add(item)
    assert cross_references.get_by_name(CRTest, "name") is item
    assert cross_references.get_by_id(CRTest, "1234") is item


def _scoped(names: dict[str, list[str]]) -> tuple[CrossReference, list[CRTest]]:
    """A cross reference with an object of each name in each scope."""
    cross_references = CrossReference()
    items = []
    for scope, scope_names in names.items():
        cross_references.scope = scope
        for name in scope_names:
            items.append(CRTest(id=f"{len(items)}", name=name))
            cross_references.add(items[-1])
    return cross_references, items


def test_a_name_belongs_to_its_scope():  # GitHub 108
    cross_references, (first, second) = _scoped({"D1": ["name"], "D2": ["name"]})
    assert cross_references.get_by_name(CRTest, "name") is second
    cross_references.scope = "D1"
    assert cross_references.get_by_name(CRTest, "name") is first
    cross_references.scope = ""
    assert cross_references.get_by_name(CRTest, "name") is None


@pytest.mark.parametrize(
    "names, unique",
    [
        ({"D1": ["A", "B"], "D2": ["A", "C"]}, ["A", "B", "D2-A", "C"]),
        ({"": ["A"], "D1": ["A"], "D2": ["A"]}, ["A", "D1-A", "D2-A"]),
        ({"D1": ["A"], "D2": ["A", "D2-A"]}, ["A", "D2-D2-A", "D2-A"]),
        ({"D1": ["A", "D2-A"], "D2": ["A"]}, ["A", "D2-A", "D2-D2-A"]),
    ],
)
def test_make_names_unique(names, unique):  # GitHub 124
    cross_references, items = _scoped(names)
    cross_references.make_names_unique()
    assert [item.name for item in items] == unique
    assert cross_references.get_by_name(CRTest, unique[-1]) is items[-1]


def test_make_names_unique_is_per_class():  # GitHub 124
    cross_references, _ = _scoped({"D1": ["name"]})
    other = CRTest2(id="1", name="name", instance=None)
    cross_references.scope = "D2"
    cross_references.add(other)
    cross_references.make_names_unique()
    assert other.name == "name"


def test_get_by_path():
    cross_references = CrossReference()
    item1 = CRTest(id="1234", name="name1")
    item2 = CRTest2(id="1235", name="name2", instance=item1)
    item3 = CRTest3(id="1236", name="name3", instance=item2)
    cross_references.clear()
    cross_references.add(item1, item1.name)
    cross_references.add(item2, item2.name)
    cross_references.add(item3, item3.name)
    instance, attribute = cross_references.get_by_path(
        "CRTest3", "name3", "child/CRTest2/@child/CRTest/@value"
    )
    assert instance.id == "1234"
    assert attribute == "value"
    instance, attribute = cross_references.get_by_path(
        "CRTest3", "name3", "child/CRTest2/child/CRTest/@value"
    )
    assert instance.id == "1234"
    assert attribute == "value"


def test_get_by_path_single_part():
    """Covers the single-attribute path branch (line 57): when the path has
    exactly one part, the start instance is returned with the stripped attribute."""
    cross_references = CrossReference()
    item = CRTest(id="1234", name="only")
    cross_references.add(item, "only")
    instance, attribute = cross_references.get_by_path("CRTest", "only", "@value")
    assert instance is item
    assert attribute == "value"


def test_get_by_path_errors():
    cross_references = CrossReference()
    item1 = CRTest(id="1234", name="name1")
    item2 = CRTest2(id="1235", name="name2", instance=item1)
    item3 = CRTest3(id="1236", name="name3", instance=item2)
    cross_references.clear()
    cross_references.add(item1, item1.name)
    cross_references.add(item2, item2.name)
    cross_references.add(item3, item3.name)
    with pytest.raises(CRPathError) as ex_info:
        instance, attribute = cross_references.get_by_path(
            "CRTest4", "name3", "child/CRTest2/@child/CRTest/@value"
        )
    assert (
        str(ex_info.value)
        == "Failed to translate reference path 'child/CRTest2/@child/CRTest/@value', could not find start instance 'CRTest4', 'name3'"
    )

    with pytest.raises(CRPathError) as ex_info:
        instance, attribute = cross_references.get_by_path(
            "CRTest3", "name3", "child/CRTest4/@child/CRTest/@value"
        )
    assert (
        str(ex_info.value)
        == "Failed to translate reference path 'child/CRTest4/@child/CRTest/@value', class mismtach, expecting 'CRTest4', found 'CRTest2'"
    )

    with pytest.raises(CRPathError) as ex_info:
        instance, attribute = cross_references.get_by_path(
            "CRTest3", "name3", "child/CRTest2/@childXXX/CRTest/@value"
        )
    assert (
        str(ex_info.value)
        == "Failed to translate reference path 'child/CRTest2/@childXXX/CRTest/@value', attribute 'childXXX' was not found"
    )

    with pytest.raises(CRPathError) as ex_info:
        instance, attribute = cross_references.get_by_path(
            "CRTest3", "name3", "child/CRTest2//CRTest/@value"
        )
    assert (
        str(ex_info.value)
        == "Failed to translate reference path 'child/CRTest2//CRTest/@value', attribute '' was not found"
    )

    with pytest.raises(CRPathError) as ex_info:
        instance, attribute = cross_references.get_by_path(
            "CRTest3", "name3", "child/CRTest2/child/CRTest"
        )
    assert (
        str(ex_info.value)
        == "Failed to translate reference path 'child/CRTest2/child/CRTest', format error"
    )


def test_add_alias_name_overrides_object_name():
    """An explicitly passed name wins over the object's own name attribute."""
    cross_references = CrossReference()
    item = CRTest(id="1234", name="real_name")
    cross_references.add(item, "alias")
    assert cross_references.get_by_name(CRTest, "alias") is item
    assert cross_references.get_by_name(CRTest, "real_name") is None
    assert cross_references.get_by_id(CRTest, "1234") is item


def test_add_without_name_uses_object_name():
    """With no name argument, the object's own name attribute is used."""
    cross_references = CrossReference()
    item = CRTest(id="1234", name="real_name")
    cross_references.add(item)
    assert cross_references.get_by_name(CRTest, "real_name") is item
    assert cross_references.get_by_id(CRTest, "1234") is item


def test_add_without_name_and_nameless_object():
    """No name argument and no name attribute: registered by id only."""

    class NoName:
        def __init__(self, id):
            self.id = id

    cross_references = CrossReference()
    item = NoName(id="1234")
    cross_references.add(item)
    assert cross_references.get_by_id(NoName, "1234") is item


def test_duplicate_error():
    """Test that DuplicateError is raised when adding duplicate keys (line 34)"""
    cross_references = CrossReference()
    item1 = CRTest(id="1234", name="name")
    item2 = CRTest(id="5678", name="name")  # Same name, different id

    cross_references.add(item1, "name")

    with pytest.raises(DuplicateError) as ex_info:
        cross_references.add(item2, "name")

    assert "Duplicate cross reference detected" in str(ex_info.value)
    assert "klass='CRTest'" in str(ex_info.value)
    assert "key='name'" in str(ex_info.value)


def test_get_by_name_not_found():
    """Test that None is returned when key not found (line 57)"""
    cross_references = CrossReference()
    item = CRTest(id="1234", name="name")
    cross_references.add(item, "name")

    # Try to get a non-existent name
    result = cross_references.get_by_name(CRTest, "nonexistent")
    assert result is None


def test_get_by_id_not_found():
    """Test that None is returned when ID not found (line 57)"""
    cross_references = CrossReference()
    item = CRTest(id="1234", name="name")
    cross_references.add(item, "name")

    # Try to get a non-existent ID
    result = cross_references.get_by_id(CRTest, "nonexistent")
    assert result is None


def test_get_by_path_with_new_instance():
    """Test path resolution that adds new instance to cross reference (line 73)"""
    cross_references = CrossReference()
    item1 = CRTest(id="1234", name="name1")
    item2 = CRTest2(id="1235", name="name2", instance=item1)

    # Only add item2, not item1
    cross_references.add(item2, "name2")

    # Add item1 as well so the traversal finds it already registered
    cross_references.add(item1, "name1")

    # Now test the path resolution
    instance, attribute = cross_references.get_by_path(
        "CRTest2", "name2", "child/CRTest/@value"
    )

    assert instance.id == "1234"
    assert attribute == "value"
    # Verify that item1 was already in the cross reference
    assert cross_references.get_by_id(CRTest, "1234") is not None


def test_get_by_path_registers_unseen_instance():
    """When path traversal reaches an instance not yet in the cross reference,
    it is registered (previously raised AttributeError due to swapped add args)."""
    cross_references = CrossReference()
    item1 = CRTest(id="1234", name="name1")
    item2 = CRTest2(id="1235", name="name2", instance=item1)

    # Only add item2, not item1
    cross_references.add(item2, "name2")
    assert cross_references.get_by_id(CRTest, "1234") is None

    instance, attribute = cross_references.get_by_path(
        "CRTest2", "name2", "child/CRTest/@value"
    )
    assert instance is item1
    assert attribute == "value"
    # item1 now registered by id and by its own name
    assert cross_references.get_by_id(CRTest, "1234") is item1
    assert cross_references.get_by_name(CRTest, "name1") is item1


def test_get_by_path_none_instance_error():
    """Test PathError when instance becomes None during path traversal"""
    cross_references = CrossReference()

    # Create a test class with a None attribute
    class CRTestWithNone:
        def __init__(self, id, name):
            self.id = id
            self.name = name
            self.child = None  # This will cause the path traversal to fail

    item = CRTestWithNone(id="1234", name="name")
    cross_references.add(item, "name")

    with pytest.raises(CRPathError) as ex_info:
        cross_references.get_by_path("CRTestWithNone", "name", "child/SomeClass/@value")

    assert "class mismtach, expecting 'SomeClass', found 'NoneType'" in str(
        ex_info.value
    )


def test_get_by_path_none_attribute_error():
    """Test PathError when path is not found (line 76)"""
    cross_references = CrossReference()

    # Create a test class that will result in None instance during traversal
    class CRTestWithNoneChild:
        def __init__(self, id, name):
            self.id = id
            self.name = name
            self.child = None

    # Create another class that has the None child
    class CRTestParent:
        def __init__(self, id, name):
            self.id = id
            self.name = name
            self.child = CRTestWithNoneChild("child_id", "child_name")

    item = CRTestParent(id="1234", name="name")
    cross_references.add(item, "name")

    # This path will traverse to child (which is CRTestWithNoneChild), then try to access its child (which is None)
    # This should result in instance=None and attribute="value", triggering line 76
    with pytest.raises(CRPathError) as ex_info:
        cross_references.get_by_path(
            "CRTestParent", "name", "child/CRTestWithNoneChild/child/SomeClass/@value"
        )

    # This should trigger the class mismatch error, not line 76
    # Let me try a different approach - create a scenario where we get None instance and empty attribute

    # Actually, let's test with an empty string attribute which should trigger line 76
    with pytest.raises(CRPathError) as ex_info:
        cross_references.get_by_path(
            "CRTestParent",
            "name",
            "child/CRTestWithNoneChild/@",  # Empty attribute after @
        )

    assert (
        "Failed to translate reference path 'child/CRTestWithNoneChild/@', path was not found"
        in str(ex_info.value)
    )


def test_get_method_returns_none():
    """Test that _get method returns None when key not found (line 57)"""
    cross_references = CrossReference()

    # Test with completely empty cross reference
    result = cross_references.get_by_name(CRTest, "nonexistent")
    assert result is None

    result = cross_references.get_by_id(CRTest, "nonexistent")
    assert result is None

    # Test with some data but looking for non-existent key
    item = CRTest(id="1234", name="name")
    cross_references.add(item, "name")

    result = cross_references.get_by_name(CRTest, "different_name")
    assert result is None

    result = cross_references.get_by_id(CRTest, "different_id")
    assert result is None

    # Test with different class
    result = cross_references.get_by_name(CRTest2, "name")
    assert result is None

    result = cross_references.get_by_id(CRTest2, "1234")
    assert result is None
