"""The tests import the package as ``usdm4`` only.

The repo root is on the path for ``tests`` and ``tools``, so the package can also
be imported through its ``src`` folder. That loads a second copy of every class,
and a patch on one copy does not reach the other.
"""

import pathlib
import re

import usdm4

ROOT = pathlib.Path(__file__).resolve().parents[2]
SECOND_PATH = re.compile(r"\bsrc(\.|\s+import\s+)usdm4\b")


def test_package_comes_from_the_repo():
    assert pathlib.Path(usdm4.__file__).resolve().parent == ROOT / "src" / "usdm4"


def test_no_test_uses_the_src_path():
    files = [ROOT / "conftest.py", *(ROOT / "tests").rglob("*.py")]
    assert len(files) > 1
    found = [
        str(f.relative_to(ROOT))
        for f in files
        if SECOND_PATH.search(f.read_text(encoding="utf-8"))
    ]
    assert found == []
