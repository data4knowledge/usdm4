"""
Helpers shared by the rules.

They sit on top of usdm4.data_store.DataStore, which has the index lookups
(instances_by_klass, instance_by_id, parent_by_klass, path_by_id). A helper
that only one rule uses lives in that rule. A whole check that several rules
share is a method of RuleTemplate.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Iterable, Optional


# v4 files hold the two subclasses; StudyDesign itself is found only in v3 files.
STUDY_DESIGN_KLASSES = [
    "StudyDesign",
    "InterventionalStudyDesign",
    "ObservationalStudyDesign",
]


def ids_of(instance: dict, attribute: str) -> list[str]:
    """The ids in an attribute that holds one id or a list of them."""
    value = instance.get(attribute) or []
    return value if isinstance(value, list) else [value]


def code_of(code: Optional[dict]) -> Optional[str]:
    """The code value of a Code, or None when there is no Code."""
    return (code or {}).get("code")


def is_specified(value: Any) -> bool:
    """True when an attribute has a value. Empty text, an empty list and an empty
    object are no value; zero and False are."""
    return value is not None and value not in ("", [], {})


def is_global(scope: dict) -> bool:
    """True for a GeographicScope that covers the whole world."""
    kind = scope.get("type") or {}
    return code_of(kind) == "C68846" or (kind.get("decode") or "").lower() == "global"


def study_designs(data_store) -> list[dict]:
    """Every study design in the file, whatever its class."""
    return [
        design
        for klass in STUDY_DESIGN_KLASSES
        for design in data_store.instances_by_klass(klass)
    ]


def children(instance: dict, attr: str) -> list:
    """
    Safe iteration of an instance's child-list attribute.

    Equivalent to JSONata `$p.<attr>` where the attribute may be None,
    missing, or empty.
    """
    return instance.get(attr) or []


def blinding_code(design: dict) -> Optional[str]:
    """The code of the blinding schema of a study design, or None without one."""
    return code_of((design.get("blindingSchema") or {}).get("standardCode"))


def masked_roles(version: dict, designs: list[dict]) -> list[dict]:
    """The roles with masking that apply to the study version or to one of the
    study designs."""
    scope_ids = {version["id"], *(design["id"] for design in designs)}
    return [
        role
        for role in children(version, "roles")
        if scope_ids.intersection(ids_of(role, "appliesToIds"))
        and (role.get("masking") or {}).get("isMasked")
    ]


def duplicates_by(items: Iterable[dict], key_fn: Callable[[dict], Any]) -> list[dict]:
    """
    Return items whose `key_fn(item)` value occurs more than once.

    JSONata equivalent:
        $filter($a, function($v,$i,$a){$count($a[key=$v.key])>1})
    """
    buckets: dict[Any, list[dict]] = defaultdict(list)
    for it in items:
        k = key_fn(it)
        if k is None or k == "":
            continue
        buckets[k].append(it)
    return [it for group in buckets.values() if len(group) > 1 for it in group]


def duplicate_values(values: Iterable) -> list:
    """
    Return values that appear more than once in the input list.

    JSONata equivalent for intra-attribute duplicates:
        $filter($arr, function($v,$i,$a){$count($a[$=$v])>1})
    """
    counts: dict[Any, int] = defaultdict(int)
    for v in values or []:
        counts[v] += 1
    return [v for v, n in counts.items() if n > 1]
