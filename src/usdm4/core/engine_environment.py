"""Where the CDISC Rules Engine runs: its folder, its output and its turn."""

import io
import logging
import shutil
import threading
from collections.abc import Iterator
from contextlib import chdir, contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

# The version of cdisc-rules-engine that the files in ``_PACKAGE_FILES`` come
# from. Its pip package does not have them.
FILES_VERSION = "1.0.0"

_PACKAGE_ROOT = Path(__file__).parents[1]
# The folders of this package that the engine reads, by the place in its
# ``resources`` folder where it looks for each
_PACKAGE_FILES = {
    "jsonata": _PACKAGE_ROOT / "core/data/jsonata",
    "schema/xml": _PACKAGE_ROOT / "rules/library/schema/xml",
}

# The one file that the engine's package does have
_ENGINE_FILE = "resources/schema/USDM.yaml"

_turn = threading.Lock()


@contextmanager
def engine_environment(verbose: bool = False) -> Iterator[None]:
    """
    Run the engine inside this, and the process is as it was afterwards.

    The engine reads its files from ``resources`` in the working directory, so
    that is a temporary folder while it runs. Its log and console output are
    hidden unless ``verbose``.

    The working directory, the output and the memory of the engine belong to
    the whole process, so one run waits for another to finish.
    """
    with _turn, TemporaryDirectory(prefix="usdm4_core_") as folder:
        _add_resources(Path(folder) / "resources")
        with chdir(folder):
            if verbose:
                yield
            else:
                with _silenced():
                    yield


def _add_resources(resources: Path) -> None:
    """Put together the ``resources`` folder that the engine expects."""
    import cdisc_rules_engine

    for place, source in _PACKAGE_FILES.items():
        shutil.copytree(source, resources / place)
    site_packages = Path(cdisc_rules_engine.__file__).parents[1]
    shutil.copy(site_packages / _ENGINE_FILE, resources / "schema")


@contextmanager
def _silenced() -> Iterator[None]:
    log_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            yield
    finally:
        logging.disable(log_level)
