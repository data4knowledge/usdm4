"""The USDM API as a JSON schema, shared by DDF00081, 82, 125 and 126.

The schema is the one CORE validates against (``core/data``), so the two
engines hold a file to the same definition.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

_SCHEMA = Path(__file__).parents[2] / "core" / "data" / "usdm-4-0-schema.json"


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(_SCHEMA.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class SchemaError:
    """One place where a file does not match the schema. The keyword is the part
    of the JSON schema that was not met, such as ``type`` or ``required``."""

    keyword: str
    message: str
    klass: str
    attribute: str
    path: str


def schema_errors(data: dict) -> Iterator[SchemaError]:
    """Every place where the content of a USDM file does not match the schema."""
    for error in _validator().iter_errors(data):
        for leaf in _leaves(error):
            attribute = _attribute(leaf)
            yield SchemaError(
                leaf.validator,
                _message(leaf, attribute),
                _klass(data, leaf),
                attribute,
                leaf.json_path,
            )


def _attribute(error: ValidationError) -> str:
    if error.validator == "required":
        return error.message.split("'")[1]
    if error.validator == "additionalProperties":
        return ", ".join(sorted(error.instance.keys() - error.schema["properties"]))
    return next(
        (part for part in reversed(error.absolute_path) if isinstance(part, str)), ""
    )


def _message(error: ValidationError, attribute: str) -> str:
    """The message, without the content of a whole instance or list."""
    if error.instance and isinstance(error.instance, (dict, list)):
        return error.message.replace(str(error.instance), f"[value of {attribute}]")
    return error.message


def _klass(data: dict, error: ValidationError) -> str:
    """The class of the closest instance around the error."""
    klass, node = "Wrapper", data
    for part in error.absolute_path:
        node = node[part]
        if isinstance(node, dict):
            klass = node.get("instanceType", klass)
    return klass


def _leaves(error: ValidationError) -> Iterator[ValidationError]:
    """The errors behind an attribute that allows several classes. The classes the
    instance does not claim to be, and null, are left out."""
    if error.validator != "anyOf":
        yield error
        return
    classes = {
        option.get("$ref", "").split("/")[-1] for option in error.schema["anyOf"]
    }
    skipped = {
        cause.schema_path[0]
        for cause in error.context
        if _is_other_class(cause, classes) or _is_null_option(cause)
    }
    for cause in error.context:
        if cause.schema_path[0] not in skipped:
            yield from _leaves(cause)


def _is_other_class(cause: ValidationError, classes: set[str]) -> bool:
    return (
        cause.validator == "const"
        and list(cause.relative_path) == ["instanceType"]
        and cause.instance in classes
    )


def _is_null_option(cause: ValidationError) -> bool:
    return cause.validator_value == "null" and not cause.relative_path
