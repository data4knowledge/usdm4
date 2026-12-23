"""Every assembler input block refuses a field it does not know (GitHub 124)."""

import inspect
from importlib import import_module
from pkgutil import iter_modules

import pytest
from pydantic import BaseModel

import usdm4.assembler.schema as schema
from usdm4.assembler.schema.input_model import InputModel, as_list


def input_blocks() -> list[type[BaseModel]]:
    """Every model defined in the schema package."""
    modules = [
        import_module(f"{schema.__name__}.{m.name}")
        for m in iter_modules(schema.__path__)
    ]
    return [
        klass
        for module in modules
        for _, klass in inspect.getmembers(module, inspect.isclass)
        if issubclass(klass, BaseModel) and klass.__module__ == module.__name__
    ]


@pytest.mark.parametrize("block", input_blocks(), ids=lambda b: b.__name__)
def test_unknown_fields_refused(block):
    assert issubclass(block, InputModel)
    assert block.model_config["extra"] == "forbid"


@pytest.mark.parametrize(
    "value, expected", [(None, []), ("a", ["a"]), (["a", "b"], ["a", "b"])]
)
def test_as_list(value, expected):
    assert as_list(value) == expected
