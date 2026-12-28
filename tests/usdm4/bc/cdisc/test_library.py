"""Tests for the BC (Biomedical Concepts) Library loader.

Covers:
- load() cache-miss path → _get_bcs() → cache.save()
- catalogue()
- _get_bcs
- the index: which concept a name or synonym finds, on the packaged cache
"""

from unittest.mock import MagicMock, patch

import pytest

from tests.usdm4.helpers.files import PACKAGE_ROOT
from usdm4.bc.cdisc.library import Library


def _bc(label: str, *synonyms: str) -> dict:
    return {
        "code": {"standardCode": {"decode": label}},
        "synonyms": list(synonyms),
        "label": label,
    }


def _sample_bcs():
    return {
        "HEIGHT": _bc("Height", "Height", "HT"),
        "WEIGHT": _bc("Weight", "Weight", "WT"),
    }


@pytest.fixture(scope="module")
def library():
    library = Library(PACKAGE_ROOT, ct_library=MagicMock())
    library.load()
    return library


@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_ct_library_instance_is_kept(mock_cache_cls, mock_api_cls, tmp_path):
    ct_library = MagicMock()
    lib = Library(str(tmp_path), ct_library=ct_library)
    assert lib._ct_library is ct_library
    mock_api_cls.assert_called_once_with(ct_library)


@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_load_cache_hit_reads_from_cache(mock_cache_cls, mock_api_cls, tmp_path):
    mock_cache = MagicMock()
    mock_cache.exists.return_value = True
    mock_cache.read.return_value = _sample_bcs()
    mock_cache_cls.return_value = mock_cache

    lib = Library(str(tmp_path), ct_library=MagicMock())
    lib.load()

    mock_cache.read.assert_called_once()
    mock_cache.save.assert_not_called()
    assert "HEIGHT" in lib._bcs


@patch("usdm4.bc.cdisc.library.CtLibrary")
@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_load_cache_miss_fetches_from_api_and_saves(
    mock_cache_cls, mock_api_cls, mock_ct_cls, tmp_path
):
    """No cache file: the BCs are downloaded and saved."""
    mock_cache = MagicMock()
    mock_cache.exists.return_value = False
    mock_cache_cls.return_value = mock_cache

    mock_api = MagicMock()
    mock_api.refresh.return_value = _sample_bcs()
    mock_api_cls.return_value = mock_api

    lib = Library(str(tmp_path), ct_library=MagicMock())
    lib.load()

    mock_ct_cls.assert_called_once_with(str(tmp_path), mock_ct_cls.ALL)
    mock_ct_cls.return_value.load.assert_called_once_with()
    mock_api.refresh.assert_called_once_with(mock_ct_cls.return_value)
    mock_cache.save.assert_called_once_with(_sample_bcs())
    assert lib._bcs == _sample_bcs()


@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_exists_uses_bc_index_case_insensitively(
    mock_cache_cls, mock_api_cls, tmp_path
):
    mock_cache = MagicMock()
    mock_cache.exists.return_value = True
    mock_cache.read.return_value = _sample_bcs()
    mock_cache_cls.return_value = mock_cache

    lib = Library(str(tmp_path), ct_library=MagicMock())
    lib.load()

    assert lib.exists("HEIGHT") is True
    assert lib.exists("Height") is True
    assert lib.exists("ht") is True
    assert lib.exists("unknown") is False


@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_catalogue_returns_top_level_keys(mock_cache_cls, mock_api_cls, tmp_path):
    """Covers Library.catalogue."""
    mock_cache = MagicMock()
    mock_cache.exists.return_value = True
    mock_cache.read.return_value = _sample_bcs()
    mock_cache_cls.return_value = mock_cache

    lib = Library(str(tmp_path), ct_library=MagicMock())
    lib.load()

    assert sorted(lib.catalogue()) == ["HEIGHT", "WEIGHT"]


@patch("usdm4.bc.cdisc.library.LibraryAPI")
@patch("usdm4.bc.cdisc.library.LibraryCache")
def test_usdm_returns_bc_dict_for_known_and_none_for_unknown(
    mock_cache_cls, mock_api_cls, tmp_path
):
    mock_cache = MagicMock()
    mock_cache.exists.return_value = True
    mock_cache.read.return_value = _sample_bcs()
    mock_cache_cls.return_value = mock_cache

    lib = Library(str(tmp_path), ct_library=MagicMock())
    lib.load()

    assert lib.usdm("Height") == _sample_bcs()["HEIGHT"]
    assert lib.usdm("Unknown") is None


@pytest.mark.parametrize(
    "name",
    [
        "Adverse Event",
        "Clinical Event",
        "Concomitant Medication",
        "Medical History",
        "Procedure",
    ],
)
def test_a_shared_synonym_finds_the_general_concept(library, name):
    assert library.usdm(name)["name"] == f"{name} Free Text Format"


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Solicited Adverse Event", "Adverse Event Prespecified"),
        ("Systolic Blood Pressure", "Systolic Blood Pressure"),
        ("Heart Rate", "Heart Rate"),
    ],
)
def test_a_live_concept_is_found(library, name, expected):
    assert library.usdm(name)["name"] == expected


def test_a_retired_concept_with_no_live_match_is_still_found(library):
    bc = library.usdm("Lost To Follow Up")
    assert bc["code"]["standardCode"]["decode"] == "Lost To Follow-Up [RETIRED]"
