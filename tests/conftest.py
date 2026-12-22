"""Parse the CT and BC library caches once per test run.

Each new ``Builder`` loads the CDISC CT and BC libraries the first time it needs
them, which means parsing several MB of YAML, many seconds each time. A test
that builds its own ``Assembler`` or ``Builder`` pays that again. This fixture
keeps the first parse of each packaged cache file and gives every later read its
own copy (the CT library adds to what it reads), so such a test costs little.

Only the packaged cache files are held. Any other ``FileCache`` file reads from
disk as usual, so the ``file_cache`` tests are not affected.
"""

import os
import pathlib
import pickle

import pytest

from usdm4.file_cache.file_cache import FileCache
from usdm4.utility.cdisc_library import KEY_NAME, OLD_KEY_NAME

PACKAGE_ROOT = str(pathlib.Path(__file__).resolve().parents[1] / "src" / "usdm4")
CACHE_FILES = (
    "library_cache.yaml",
    "library_cache_all.yaml",
    "library_cache_usdm.yaml",
)


def parse_once(read, parsed: dict):
    def wrapper(self) -> dict:
        path = os.path.realpath(self._full_filepath())
        if self.filename not in CACHE_FILES or not path.startswith(PACKAGE_ROOT):
            return read(self)
        if path not in parsed:
            parsed[path] = pickle.dumps(read(self))
        return pickle.loads(parsed[path])

    return wrapper


@pytest.fixture(scope="session", autouse=True)
def library_caches_parsed_once():
    patch = pytest.MonkeyPatch()
    patch.setattr(FileCache, "read", parse_once(FileCache.read, {}))
    yield
    patch.undo()


@pytest.fixture(scope="session", autouse=True)
def no_cdisc_library_key():
    """No test sees the key of the person running the tests, under either name.
    A test that needs a key sets its own."""
    patch = pytest.MonkeyPatch()
    patch.delenv(KEY_NAME, raising=False)
    patch.delenv(OLD_KEY_NAME, raising=False)
    yield
    patch.undo()
