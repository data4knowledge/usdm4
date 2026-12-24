"""A forced refresh of the CORE cache replaces it only when everything was
received (GitHub 120). The CDISC Library is answered here."""

import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from tools import prepare_core_cache
from usdm4.core.core_cache_manager import CoreCacheManager
from usdm4.utility.cdisc_library import KEY_NAME, OLD_KEY_NAME, CDISCLibraryError

RULES = [{"core_id": "NEW"}]
PACKAGES = [{"href": "/mdr/ct/packages/sdtmct-2026-03-27"}]


@contextmanager
def answers(rules=RULES, packages=PACKAGES):
    """The CDISC Library; an exception given is raised."""
    library = MagicMock()
    library.get_rules_by_catalog.side_effect = [
        {"rules": rules} if isinstance(rules, list) else rules
    ]
    library.get_all_ct_packages.side_effect = [packages]
    with patch(
        "cdisc_rules_engine.services.cdisc_library_service.CDISCLibraryService",
        return_value=library,
    ):
        yield library


def content(folder: Path) -> dict[str, str]:
    return {
        str(path.relative_to(folder)): path.read_text()
        for path in folder.rglob("*")
        if path.is_file()
    }


@pytest.fixture(autouse=True)
def key(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(KEY_NAME, "key")
    monkeypatch.delenv(OLD_KEY_NAME, raising=False)


@pytest.fixture
def manager(tmp_path):
    """A complete cache holding old content."""
    manager = CoreCacheManager(str(tmp_path / "area" / "core"))
    manager.cache_rules("usdm", "4-0", [{"core_id": "OLD"}])
    manager.cache_ct_packages(["sdtmct-2025-09-26"])
    manager.cache_ct_package_data("sdtmct-2025-09-26", {"old": 1})
    assert manager.is_populated().ready
    return manager


def assert_only_the_cache(manager):
    """No folder of the refresh is left beside the cache."""
    assert list(manager.cache_dir.parent.iterdir()) == [manager.cache_dir]


def test_complete_download_replaces_the_cache(manager):
    with answers():
        status = manager.refresh()

    assert status.ready
    assert status.details == []
    assert status.cache_dir == str(manager.cache_dir)
    assert manager.load_cached_rules("usdm", "4-0") == RULES
    assert manager.load_cached_ct_packages() == ["sdtmct-2026-03-27"]
    assert manager.load_cached_ct_package_data("sdtmct-2025-09-26") is None
    assert_only_the_cache(manager)


@pytest.mark.parametrize(
    "received, missing",
    [
        ({"rules": RuntimeError("down")}, "USDM validation rules (version 4-0)"),
        ({"rules": {}}, "USDM validation rules (version 4-0)"),
        ({"rules": []}, "USDM validation rules (version 4-0)"),
        ({"packages": RuntimeError("down")}, "CT package index"),
        ({"packages": []}, "CT package index"),
    ],
)
def test_incomplete_download_leaves_the_cache_as_it_was(manager, received, missing):
    before = content(manager.cache_dir)
    with answers(**received):
        status = manager.refresh()

    assert not status.ready
    assert status.details == [missing]
    assert content(manager.cache_dir) == before
    assert_only_the_cache(manager)


def test_failed_swap_leaves_the_cache_as_it_was(manager):
    before = content(manager.cache_dir)
    rename = Path.rename

    def fail_for_new(self, target):
        if self.name.endswith(".new"):
            raise OSError("in use")
        return rename(self, target)

    with (
        answers(),
        patch.object(Path, "rename", fail_for_new),
        pytest.raises(OSError, match="in use"),
    ):
        manager.refresh()

    assert content(manager.cache_dir) == before
    assert_only_the_cache(manager)


def test_leftovers_of_a_stopped_refresh_are_not_used(manager):
    for suffix in ("new", "old"):
        folder = manager.cache_dir.with_name(f"core.{suffix}")
        folder.mkdir()
        (folder / "leftover.txt").write_text("x")
    with answers():
        assert manager.refresh().ready
    assert not (manager.cache_dir / "leftover.txt").exists()
    assert_only_the_cache(manager)


def test_no_key_stops_before_any_download(manager, monkeypatch):
    monkeypatch.delenv(KEY_NAME)
    before = content(manager.cache_dir)
    with answers() as library, pytest.raises(CDISCLibraryError):
        manager.refresh()
    library.get_rules_by_catalog.assert_not_called()
    assert content(manager.cache_dir) == before


def test_empty_lists_on_disk_count_as_missing(manager):
    manager.cache_rules("usdm", "4-0", [])
    manager.cache_ct_packages([])
    status = manager.is_populated()
    assert not status.ready
    assert not status.has_rules
    assert not status.has_ct_index


def run_tool(monkeypatch, manager, *args) -> int:
    monkeypatch.setattr(
        sys, "argv", ["prepare", "--cache-dir", str(manager.cache_dir), *args]
    )
    return prepare_core_cache.main()


def test_tool_force_replaces_the_cache(manager, monkeypatch):
    with answers():
        assert run_tool(monkeypatch, manager, "--force") == 0
    assert manager.load_cached_rules("usdm", "4-0") == RULES


def test_tool_force_incomplete_is_an_error(manager, monkeypatch, capsys):
    before = content(manager.cache_dir)
    with answers(rules={}):
        assert run_tool(monkeypatch, manager, "--force") == 1
    assert "it is as it was. Not received: USDM validation rules" in (
        capsys.readouterr().err
    )
    assert content(manager.cache_dir) == before


def test_tool_without_force_downloads_only_what_is_missing(manager, monkeypatch):
    manager.cache_rules("usdm", "4-0", [])
    with answers() as library:
        assert run_tool(monkeypatch, manager) == 0
    library.get_all_ct_packages.assert_not_called()
    assert manager.load_cached_rules("usdm", "4-0") == RULES
