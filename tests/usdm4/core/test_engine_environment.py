"""The engine runs in its own folder and leaves the process as it was."""

import logging
import os
import sys
import threading
from importlib.metadata import version
from pathlib import Path

import pytest

from usdm4.core.engine_environment import FILES_VERSION, engine_environment


def _process_state() -> tuple:
    return os.getcwd(), sys.stdout, sys.stderr, logging.root.manager.disable


def test_files_are_those_of_the_installed_engine():
    """An upgrade of the engine needs the files of that version: the JSONata
    functions, the XSD files and the JSON schemas in ``core/data``. Take them
    from its GitHub tag and set ``FILES_VERSION``."""
    assert version("cdisc-rules-engine") == FILES_VERSION


def test_folder_has_every_file_the_engine_reads():
    from cdisc_rules_engine.enums.default_file_paths import DefaultFilePaths as Paths

    with engine_environment():
        folder = Path.cwd()
        assert len(list(Path(Paths.JSONATA_UTILS.value).glob("*.jsonata"))) == 2
        for name in Paths.LOCAL_XSD_FILE_MAP.value.values():
            assert (Path(Paths.LOCAL_XSD_FILE_DIR.value) / name).is_file()
        assert Path("resources/schema/USDM.yaml").is_file()
    assert not folder.exists()


@pytest.mark.parametrize("verbose", [False, True])
def test_process_is_as_it_was_after_a_failure(verbose):
    before = _process_state()
    with pytest.raises(RuntimeError, match="boom"), engine_environment(verbose):
        hidden = sys.stdout is not before[1] and sys.stderr is not before[2]
        assert hidden is not verbose
        assert (logging.root.manager.disable == logging.CRITICAL) is not verbose
        raise RuntimeError("boom")
    assert _process_state() == before


def test_second_run_waits_for_the_first():
    order = []
    started = threading.Event()

    def second():
        started.set()
        with engine_environment():
            order.append("second")

    thread = threading.Thread(target=second)
    with engine_environment():
        thread.start()
        started.wait()
        thread.join(timeout=0.2)
        order.append("first")
    thread.join()
    assert order == ["first", "second"]
