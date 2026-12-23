"""The <usdm:ref> tag, which points at an attribute of another instance.

    <usdm:ref klass="Activity" id="Activity_1" attribute="name"/>

The klass and attribute hold letters only and the order of the three is free.
The rules do not limit the characters of an id. Shared by DDF00124, DDF00137,
DDF00162 and DDF00244.
"""

import re

_START = "<usdm:ref"
_END = "</usdm:ref>"
_TAG = re.compile(r"<usdm:ref\b([^>]*?)(?:/>|>\s*</usdm:ref>)")
_ATTRIBUTES = {
    "klass": re.compile(r'\bklass="([A-Za-z]+)"'),
    "id": re.compile(r'\bid="([^"]+)"'),
    "attribute": re.compile(r'\battribute="([A-Za-z]+)"'),
}


def _parse(attributes: str) -> dict[str, str]:
    """The well-formed attributes of a tag, by name."""
    found = {name: regex.search(attributes) for name, regex in _ATTRIBUTES.items()}
    return {name: match.group(1) for name, match in found.items() if match}


def malformed_references(text: str | None):
    """Yield (tag, reason) for each tag in the text that is not well formed."""
    text = text or ""
    start = text.find(_START)
    while start >= 0:
        end = text.find(">", start)
        if end < 0:
            yield text[start:], "opening tag not closed with '>'"
            return
        tag = text[start : end + 1]
        missing = _ATTRIBUTES.keys() - _parse(tag).keys()
        if not (tag.endswith("/>") or text.startswith(_END, end + 1)):
            yield tag, f"does not end with '/>' or '>{_END}'"
        elif missing:
            yield (
                tag,
                f"missing or malformed attribute(s): {', '.join(sorted(missing))}",
            )
        start = text.find(_START, end)


def is_mixed(text: str | None) -> bool:
    """True when the text holds a tag and something else beside it."""
    return bool(text) and _START in text and not _TAG.fullmatch(text)


def unresolved_references(text: str | None, data):
    """Yield the reason for each tag in the text that points at nothing."""
    for match in _TAG.finditer(text or ""):
        reference = _parse(match.group(1))
        if reference.keys() != _ATTRIBUTES.keys():
            yield "ref is missing klass / id / attribute"
            continue
        klass, id, attribute = (reference[name] for name in _ATTRIBUTES)
        target = data.instance_by_id(id)
        if target is None:
            yield f"id {id!r} does not resolve to an instance"
        elif target.get("instanceType") != klass:
            yield f"id {id!r} resolves to {target.get('instanceType')} (expected {klass})"
        elif attribute not in target:
            yield f"attribute {attribute!r} not present on {klass} {id!r}"
