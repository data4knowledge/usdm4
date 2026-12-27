"""The d4k extension names and addresses: one name and one address each."""

import ast
from pathlib import Path

from usdm4.api import extensions_d4k


def _extensions() -> list[tuple[str, str]]:
    """Each ``<name>_EXT_URL = <address>`` in the file, repeats included: the
    module keeps only the last of two with one name."""
    tree = ast.parse(Path(extensions_d4k.__file__).read_text(encoding="utf-8"))
    return [
        (node.targets[0].id, ast.literal_eval(node.value))
        for node in tree.body
        if isinstance(node, ast.Assign) and node.targets[0].id.endswith("_EXT_URL")
    ]


def test_no_name_or_address_is_used_twice():
    names, addresses = zip(*_extensions(), strict=True)
    assert len(set(names)) == len(names)
    assert len(set(addresses)) == len(addresses)
