"""Tests for CoreCacheManager, CacheStatus, and default_cache_dir."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from usdm4.core.core_cache_manager import (
    CacheStatus,
    CoreCacheManager,
    default_cache_dir,
)
from usdm4.utility.cdisc_library import KEY_NAME, OLD_KEY_NAME, CDISCLibraryError


@pytest.fixture
def cache_dir(tmp_path):
    """Provide a temporary cache directory."""
    return str(tmp_path / "test_cache")


@pytest.fixture
def manager(cache_dir):
    """Provide a CoreCacheManager with a temp directory."""
    return CoreCacheManager(cache_dir)


# ------------------------------------------------------------------
# default_cache_dir
# ------------------------------------------------------------------


class TestDefaultCacheDir:
    def test_returns_path(self):
        result = default_cache_dir()
        assert isinstance(result, Path)

    def test_ends_with_core(self):
        result = default_cache_dir()
        assert result.name == "core"
        assert result.parent.name == "usdm4"

    def test_uses_platformdirs(self):
        """Verify we delegate to platformdirs.user_cache_dir."""
        with patch(
            "usdm4.core.core_cache_manager.user_cache_dir",
            return_value="/fake/cache/usdm4",
        ):
            result = default_cache_dir()
        assert result == Path("/fake/cache/usdm4") / "core"


# ------------------------------------------------------------------
# CacheStatus
# ------------------------------------------------------------------


class TestCacheStatus:
    def test_default_values(self):
        status = CacheStatus()
        assert status.ready is False
        assert status.has_rules is False
        assert status.has_ct_index is False
        assert status.cache_dir == ""
        assert status.details == []

    def test_ready_when_all_true(self):
        status = CacheStatus(
            ready=True,
            has_rules=True,
            has_ct_index=True,
            cache_dir="/some/dir",
        )
        assert status.ready is True
        assert status.details == []


# ------------------------------------------------------------------
# CoreCacheManager basics
# ------------------------------------------------------------------


class TestCoreCacheManager:
    def test_creates_cache_dir(self, cache_dir):
        CoreCacheManager(cache_dir)
        assert Path(cache_dir).exists()

    def test_default_cache_dir_uses_platformdirs(self, tmp_path):
        fake_cache = str(tmp_path / "fake_cache" / "usdm4")
        with patch(
            "usdm4.core.core_cache_manager.user_cache_dir", return_value=fake_cache
        ):
            mgr = CoreCacheManager()
            assert mgr.cache_dir == Path(fake_cache) / "core"

    def test_custom_cache_dir(self, cache_dir):
        mgr = CoreCacheManager(cache_dir)
        assert mgr.cache_dir == Path(cache_dir)

    def test_relative_cache_dir_survives_a_change_of_folder(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        assert CoreCacheManager("cache").cache_dir == tmp_path / "cache"

    def test_cache_and_load_rules(self, manager):
        rules = [
            {"core_id": "CORE-001", "description": "Test rule 1"},
            {"core_id": "CORE-002", "description": "Test rule 2"},
        ]
        manager.cache_rules("usdm", "4-0", rules)

        loaded = manager.load_cached_rules("usdm", "4-0")
        assert loaded is not None
        assert len(loaded) == 2
        assert loaded[0]["core_id"] == "CORE-001"

    def test_load_uncached_rules_returns_none(self, manager):
        assert manager.load_cached_rules("usdm", "4-0") is None

    def test_cache_and_load_ct_packages(self, manager):
        packages = ["sdtmct-2025-09-26", "ddfct-2025-09-26"]
        manager.cache_ct_packages(packages)

        loaded = manager.load_cached_ct_packages()
        assert loaded is not None
        assert len(loaded) == 2
        assert "sdtmct-2025-09-26" in loaded

    def test_load_uncached_ct_packages_returns_none(self, manager):
        assert manager.load_cached_ct_packages() is None

    def test_cache_and_load_ct_package_data(self, manager):
        data = {"C12345": {"code": "M", "decode": "Male"}}
        manager.cache_ct_package_data("sdtmct-2025-09-26", data)

        loaded = manager.load_cached_ct_package_data("sdtmct-2025-09-26")
        assert loaded is not None
        assert "C12345" in loaded

    def test_load_uncached_ct_package_data_returns_none(self, manager):
        assert manager.load_cached_ct_package_data("nonexistent") is None

    def test_clear(self, manager):
        # Create some cached data
        manager.cache_rules("usdm", "4-0", [{"core_id": "CORE-001"}])
        assert manager.load_cached_rules("usdm", "4-0") is not None

        # Clear
        manager.clear()

        # Should be gone
        assert manager.load_cached_rules("usdm", "4-0") is None
        # But the cache dir itself should still exist
        assert manager.cache_dir.exists()


# ------------------------------------------------------------------
# is_populated
# ------------------------------------------------------------------


class TestIsPopulated:
    def test_empty_cache_returns_not_ready(self, manager):
        status = manager.is_populated()
        assert status.ready is False
        assert status.has_rules is False
        assert status.has_ct_index is False
        assert len(status.details) > 0

    def test_cache_dir_in_status(self, manager, cache_dir):
        status = manager.is_populated()
        assert status.cache_dir == cache_dir

    def test_fully_populated(self, manager):
        manager.cache_rules("usdm", "4-0", [{"core_id": "CORE-001"}])
        assert manager.is_populated("4-0").details == ["CT package index"]

        manager.cache_ct_packages(["sdtmct-2025-09-26"])
        status = manager.is_populated("4-0")
        assert status.ready is True
        assert status.has_rules is True
        assert status.has_ct_index is True
        assert status.details == []

    def test_version_specific_rules(self, manager):
        """Rules cached for 4-0 should not satisfy a check for 3-0."""
        manager.cache_rules("usdm", "4-0", [{"core_id": "CORE-001"}])
        assert manager._has_rules("4-0") is True
        assert manager._has_rules("3-0") is False


# ------------------------------------------------------------------
# CoreCacheManager — corrupt file handling
# ------------------------------------------------------------------


class TestCoreCacheManagerCorruptFiles:
    """Tests for graceful handling of corrupt cached files."""

    def test_load_cached_rules_corrupt_json(self, manager):
        """Corrupt rules file should return None, not raise."""
        rules_dir = manager.cache_dir / "rules" / "usdm"
        rules_dir.mkdir(parents=True, exist_ok=True)
        (rules_dir / "4-0.json").write_text("NOT VALID JSON{{{")
        assert manager.load_cached_rules("usdm", "4-0") is None

    def test_load_cached_ct_packages_corrupt_json(self, manager):
        """Corrupt CT packages file should return None."""
        ct_dir = manager.cache_dir / "ct"
        ct_dir.mkdir(parents=True, exist_ok=True)
        (ct_dir / "published_packages.json").write_text("{broken")
        assert manager.load_cached_ct_packages() is None

    def test_load_cached_ct_package_data_corrupt_json(self, manager):
        """Corrupt CT package data file should return None."""
        ct_data_dir = manager.cache_dir / "ct" / "data"
        ct_data_dir.mkdir(parents=True, exist_ok=True)
        (ct_data_dir / "sdtmct-2025-09-26.json").write_text("bad")
        assert manager.load_cached_ct_package_data("sdtmct-2025-09-26") is None


# ------------------------------------------------------------------
# From the cache, or else from the CDISC Library
# ------------------------------------------------------------------


@pytest.fixture
def library(monkeypatch):
    """The CDISC Library, answering with one rule and one CT package."""
    monkeypatch.setenv(KEY_NAME, "key")
    monkeypatch.delenv(OLD_KEY_NAME, raising=False)
    library = MagicMock()
    library.get_rules_by_catalog.return_value = {"rules": [{"core_id": "CORE-001"}]}
    library.get_all_ct_packages.return_value = [{"href": "/mdr/ct/packages/ddfct-1"}]
    library.get_codelist_terms_map.return_value = {"C1": {"code": "M"}}
    with patch(
        "cdisc_rules_engine.services.cdisc_library_service.CDISCLibraryService",
        return_value=library,
    ) as service:
        library.service = service
        yield library


FETCHES = [
    (
        lambda manager, key=None: manager.rules("4-0", key),
        "get_rules_by_catalog",
        "rules for USDM 4-0",
        [{"core_id": "CORE-001"}],
    ),
    (
        lambda manager, key=None: manager.ct_packages(key),
        "get_all_ct_packages",
        "CT package list",
        ["ddfct-1"],
    ),
    (
        lambda manager, key=None: manager.ct_package_data("ddfct-1", key),
        "get_codelist_terms_map",
        "ddfct-1",
        {"C1": {"code": "M"}},
    ),
]


@pytest.mark.parametrize(
    "fetch, request_name, name, answer", FETCHES, ids=["rules", "ct list", "ct"]
)
class TestFetch:
    def test_downloaded_once_and_kept(
        self, manager, library, fetch, request_name, name, answer
    ):
        assert fetch(manager, "given") == answer
        assert library.service.call_args.args[0] == "given"
        assert fetch(manager) == answer
        getattr(library, request_name).assert_called_once()

    @pytest.mark.parametrize(
        "received, reason",
        [
            (RuntimeError("down"), "RuntimeError('down')"),
            ({"rules": []}, "the CDISC Library returned nothing"),
        ],
    )
    def test_not_received(
        self,
        manager,
        library,
        fetch,
        request_name,
        name,
        answer,
        received,
        reason,
    ):
        if request_name != "get_rules_by_catalog" and isinstance(received, dict):
            received = []
        getattr(library, request_name).side_effect = [received]
        with pytest.raises(CDISCLibraryError) as error:
            fetch(manager)
        assert str(error.value) == f"{name}: {reason}"

    def test_no_key(
        self, manager, library, monkeypatch, fetch, request_name, name, answer
    ):
        monkeypatch.delenv(KEY_NAME)
        with pytest.raises(CDISCLibraryError, match="no CDISC Library API key"):
            fetch(manager)
        library.service.assert_not_called()


class TestPrepare:
    def test_downloads_only_what_is_missing(self, manager, library):
        manager.cache_rules("usdm", "4-0", [{"core_id": "CORE-002"}])
        assert manager.prepare().ready is True
        library.get_rules_by_catalog.assert_not_called()

        library.get_all_ct_packages.reset_mock()
        assert manager.prepare().ready is True
        library.get_all_ct_packages.assert_not_called()

    def test_failure_is_logged_and_the_rest_is_downloaded(
        self, manager, library, caplog
    ):
        library.get_rules_by_catalog.side_effect = RuntimeError("down")
        status = manager.prepare()
        assert status.details == ["USDM validation rules (version 4-0)"]
        assert status.has_ct_index is True
        assert "rules for USDM 4-0: RuntimeError('down')" in caplog.text
