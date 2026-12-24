"""The CDISC Library API key, read in one place (GitHub 120)."""

import warnings
from unittest.mock import patch

import pytest

from usdm4.bc.cdisc.library_api import LibraryAPI as BcLibraryAPI
from usdm4.core.core_cache_manager import CoreCacheManager
from usdm4.ct.cdisc.library_api import LibraryAPI as CtLibraryAPI
from usdm4.utility.cdisc_library import (
    KEY_NAME,
    OLD_KEY_NAME,
    CDISCLibraryError,
    cdisc_api_key,
    require_api_key,
)


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    monkeypatch.delenv(KEY_NAME, raising=False)
    monkeypatch.delenv(OLD_KEY_NAME, raising=False)


@pytest.fixture
def no_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        yield


def test_the_key_name(monkeypatch, no_warning):
    monkeypatch.setenv(KEY_NAME, "new")
    assert cdisc_api_key() == "new"


def test_the_old_name_works_with_a_warning(monkeypatch):
    monkeypatch.setenv(OLD_KEY_NAME, "old")
    with pytest.warns(FutureWarning, match=f"Set {KEY_NAME} instead"):
        assert cdisc_api_key() == "old"


def test_the_new_name_wins_over_the_old(monkeypatch, no_warning):
    monkeypatch.setenv(OLD_KEY_NAME, "old")
    monkeypatch.setenv(KEY_NAME, "new")
    assert cdisc_api_key() == "new"


def test_a_given_key_wins_over_the_environment(monkeypatch, no_warning):
    monkeypatch.setenv(KEY_NAME, "new")
    assert cdisc_api_key("given") == "given"


def test_no_key(no_warning):
    assert cdisc_api_key() is None


def test_a_fetch_needs_a_key():
    require_api_key("key")
    with pytest.raises(CDISCLibraryError, match=KEY_NAME):
        require_api_key(None)


def test_one_key_serves_the_ct_bc_and_core_code(monkeypatch, tmp_path, no_warning):
    monkeypatch.setenv(KEY_NAME, "one-key")
    assert CtLibraryAPI([])._headers["api-key"] == "one-key"
    assert BcLibraryAPI(None)._headers["api-key"] == "one-key"
    with patch(
        "cdisc_rules_engine.services.cdisc_library_service.CDISCLibraryService"
    ) as service:
        service.return_value.get_all_ct_packages.return_value = [{"href": "ddfct-1"}]
        assert CoreCacheManager(str(tmp_path)).ct_packages() == ["ddfct-1"]
    assert service.call_args.args[0] == "one-key"
