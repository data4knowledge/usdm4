"""tools/ct_cache.py and tools/bc_cache.py: a refresh replaces the cache only
when everything was received (GitHub 120). Run on a copy of the cache folders in
a temporary place, with the CDISC Library answered here."""

from unittest.mock import patch

import pytest
import requests
import yaml

from tools import bc_cache, ct_cache
from usdm4.bc.cdisc.library import Library as BcLibrary
from usdm4.ct.cdisc.library import Library as CtLibrary
from usdm4.utility.cdisc_library import KEY_NAME, OLD_KEY_NAME, CDISCLibraryError

CT_FILE = "ct/cdisc/library_cache/library_cache_usdm.yaml"
ALL_CT_FILE = "ct/cdisc/library_cache/library_cache_all.yaml"
BC_FILE = "bc/cdisc/library_cache/library_cache.yaml"

CT = "https://api.library.cdisc.org/api"
CT_PACKAGES = f"{CT}/mdr/ct/packages"
CT_CODE_LISTS = f"{CT_PACKAGES}/sdtmct-2026-03-27/codelists"
CT_CODE_LIST = f"{CT_CODE_LISTS}/C1"
NOT_USDM_CODE_LIST = f"{CT_CODE_LISTS}/C9"

BC = "https://api.library.cdisc.org/api/cosmos/v2"
HEIGHT = f"{BC}/sdtm/HEIGHT"
GENERIC_HEIGHT = f"{BC}/generic/HEIGHT"
SEX = f"{BC}/generic/SEX"
SDTM_PACKAGE = f"{BC}/sdtm/package"


def code_list(term: str, concept_id: str = "C1") -> dict:
    return {
        "conceptId": concept_id,
        "source": {"effective_date": "2025-01-01", "package": "sdtmct"},
        "terms": [{"conceptId": "T1", "submissionValue": term, "preferredTerm": term}],
    }


def generic(name: str) -> dict:
    return {
        "conceptId": "C2",
        "shortName": name,
        "_links": {"self": {"href": f"/generic/{name.upper()}"}},
    }


ANSWERS = {
    CT_PACKAGES: {
        "_links": {
            "packages": [
                {
                    "href": "/mdr/ct/packages/sdtmct-2026-03-27",
                    "title": "SDTM CT Effective 2026-03-27",
                }
            ]
        }
    },
    CT_CODE_LISTS: {
        "_links": {"codelists": [{"href": CT_CODE_LIST}, {"href": NOT_USDM_CODE_LIST}]}
    },
    CT_CODE_LIST: code_list("NEW"),
    NOT_USDM_CODE_LIST: code_list("NEW", "C9"),
    f"{BC}/mdr/bc/packages": {"_links": {"packages": [{"href": "/generic/package"}]}},
    f"{BC}/mdr/specializations/sdtm/packages": {
        "_links": {"packages": [{"href": "/sdtm/package"}]}
    },
    f"{BC}/generic/package": {
        "_links": {"biomedicalConcepts": [{"title": "Sex", "href": "/generic/SEX"}]}
    },
    SDTM_PACKAGE: {
        "_links": {
            "datasetSpecializations": [{"title": "Height", "href": "/sdtm/HEIGHT"}]
        }
    },
    HEIGHT: {
        "shortName": "Height",
        "variables": [
            {
                "name": "VSPOS",
                "role": "Qualifier",
                "dataElementConceptId": "C3",
                "codelist": {"conceptId": "C9"},
                "assignedTerm": {"conceptId": "T1", "value": "OLD"},
            }
        ],
        "_links": {
            "self": {"href": "/sdtm/HEIGHT"},
            "parentBiomedicalConcept": {"href": "/generic/HEIGHT"},
        },
    },
    GENERIC_HEIGHT: generic("Height"),
    SEX: generic("Sex"),
}


class FakeLibrary:
    """Answers ``requests.get`` from ``ANSWERS``; the urls in ``failing`` give a 500."""

    def __init__(self):
        self.answers = yaml.safe_load(yaml.safe_dump(ANSWERS))
        self.failing = set()
        self.keys = set()

    def get(self, url, headers):
        self.keys.add(headers["api-key"])
        response = requests.Response()
        response.url = url
        response.status_code = 500 if url in self.failing else 200
        response.json = lambda: self.answers[url]
        return response


@pytest.fixture
def library(monkeypatch, tmp_path):
    """The tools pointed at a small package folder that holds an old cache."""
    files = {
        "ct/cdisc/config/ct_config.yaml": {
            "packages": ["sdtmct"],
            "code_lists": ["C1"],
            "klass_attribute_mapping": {},
            "former_terms": {},
        },
        CT_FILE: {"C1": code_list("OLD")},
        ALL_CT_FILE: {"C1": code_list("OLD"), "C9": code_list("OLD", "C9")},
        BC_FILE: {"OLD": {"synonyms": []}},
    }
    for name, data in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ct_cache, "PACKAGE", tmp_path)
    monkeypatch.setattr(bc_cache, "PACKAGE", tmp_path)
    monkeypatch.setenv(KEY_NAME, "the-key")
    monkeypatch.delenv(OLD_KEY_NAME, raising=False)
    answering = FakeLibrary()
    with patch("requests.get", answering.get):
        yield answering


def read(path):
    return yaml.safe_load(path.read_text())


@pytest.mark.parametrize(
    "file, code_lists", [(CT_FILE, ["C1"]), (ALL_CT_FILE, ["C1", "C9"])]
)
def test_ct_refresh_replaces_both_caches(library, tmp_path, file, code_lists):
    assert ct_cache.main() == 0
    cache = read(tmp_path / file)
    assert sorted(cache) == code_lists
    assert cache["C1"]["terms"][0]["preferredTerm"] == "NEW"
    assert cache["C1"]["source"]["effective_date"] == "2026-03-27"
    assert library.keys == {"the-key"}


def test_bc_refresh_replaces_the_cache(library, tmp_path):
    assert bc_cache.main() == 0
    cache = read(tmp_path / BC_FILE)
    assert sorted(cache) == ["HEIGHT", "SEX"]
    position = cache["HEIGHT"]["properties"][0]["responseCodes"]
    assert [r["code"]["code"] for r in position] == ["T1"]
    assert library.keys == {"the-key"}


def test_code_list_in_two_packages_comes_from_the_later_release(library, tmp_path):
    """protocolct is read after sdtmct and is not published as often."""
    config = tmp_path / "ct/cdisc/config/ct_config.yaml"
    config.write_text(config.read_text().replace("- sdtmct", "- sdtmct\n- protocolct"))
    older = f"{CT_PACKAGES}/protocolct-2025-09-26"
    library.answers[CT_PACKAGES]["_links"]["packages"].append(
        {"href": older, "title": "Protocol CT Effective 2025-09-26"}
    )
    library.answers[f"{older}/codelists"] = {"_links": {"codelists": [{"href": "C1"}]}}
    library.answers[f"{older}/codelists/C1"] = code_list("OLDER")
    assert ct_cache.main() == 0
    code_list_1 = read(tmp_path / ALL_CT_FILE)["C1"]
    assert code_list_1["terms"][0]["preferredTerm"] == "NEW"
    assert code_list_1["source"]["package"] == "sdtmct"


def assert_unchanged(tool, file, tmp_path, capsys, reason):
    folder = (tmp_path / file).parent
    names = sorted(p.name for p in folder.iterdir())
    before = (tmp_path / file).read_bytes()
    assert tool.main() == 1
    assert (tmp_path / file).read_bytes() == before
    assert sorted(p.name for p in folder.iterdir()) == names
    error = capsys.readouterr().err
    assert "not refreshed" in error
    assert reason in error


@pytest.mark.parametrize(
    "url, reason",
    [
        (CT_PACKAGES, "package list was not received, HTTP status 500"),
        (CT_CODE_LIST, "code list C1 was not received"),
    ],
)
@pytest.mark.parametrize("file", [CT_FILE, ALL_CT_FILE])
def test_ct_refresh_that_fails_leaves_the_cache(
    library, tmp_path, capsys, file, url, reason
):
    library.failing.add(url)
    assert_unchanged(ct_cache, file, tmp_path, capsys, reason)


@pytest.mark.parametrize(
    "url, reason",
    [
        (CT_CODE_LISTS, "package sdtmct was not received"),
        (NOT_USDM_CODE_LIST, "code list C9 was not received"),
    ],
)
def test_ct_caches_are_refreshed_separately(library, tmp_path, capsys, url, reason):
    """What only the cache of all code lists needs does not hold up the other."""
    library.failing.add(url)
    assert_unchanged(ct_cache, ALL_CT_FILE, tmp_path, capsys, reason)
    assert read(tmp_path / CT_FILE)["C1"]["terms"][0]["preferredTerm"] == "NEW"


@pytest.mark.parametrize(
    "url",
    [f"{BC}/mdr/bc/packages", SDTM_PACKAGE, HEIGHT, GENERIC_HEIGHT, SEX],
)
def test_bc_refresh_that_fails_leaves_the_cache(library, tmp_path, capsys, url):
    """One failed request is enough: the others were logged and passed over
    before, so a part of the BCs was saved as all of them."""
    library.failing.add(url)
    assert_unchanged(bc_cache, BC_FILE, tmp_path, capsys, url)


@pytest.mark.parametrize("url", [f"{BC}/mdr/bc/packages", SDTM_PACKAGE])
def test_bc_answer_without_its_links_leaves_the_cache(library, tmp_path, capsys, url):
    library.answers[url] = {"_links": {}}
    assert_unchanged(bc_cache, BC_FILE, tmp_path, capsys, url)


def test_bc_refresh_can_be_tried_again(library, tmp_path):
    ct = CtLibrary(str(tmp_path))
    ct.load()
    bc = BcLibrary(str(tmp_path), ct)
    library.failing.add(HEIGHT)
    with pytest.raises(CDISCLibraryError):
        bc.refresh()
    library.failing.clear()
    bc.refresh()
    assert sorted(read(tmp_path / BC_FILE)) == ["HEIGHT", "SEX"]


def test_bc_refresh_that_receives_nothing_leaves_the_cache(library, tmp_path, capsys):
    for name in ("/mdr/bc/packages", "/mdr/specializations/sdtm/packages"):
        library.answers[f"{BC}{name}"] = {"_links": {"packages": []}}
    assert_unchanged(bc_cache, BC_FILE, tmp_path, capsys, "no BCs were received")


@pytest.mark.parametrize("tool, file", [(ct_cache, CT_FILE), (bc_cache, BC_FILE)])
def test_refresh_without_a_key_leaves_the_cache(
    library, monkeypatch, tmp_path, capsys, tool, file
):
    monkeypatch.delenv(KEY_NAME)
    assert_unchanged(tool, file, tmp_path, capsys, KEY_NAME)
    assert library.keys == set()
