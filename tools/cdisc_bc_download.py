"""Download raw CDISC Library Biomedical Concept JSON for named BCs.

For each BC short name (an SDTM dataset specialization id, e.g. SYSBP) the
script saves, pretty printed:

- packages_generic.json, packages_sdtm.json: the two package lists
- sdtm_<NAME>_<pkgdate>.json: the SDTM dataset specialization
- generic_<NAME>_<pkgdate>.json: the generic BC it names in
  _links.parentBiomedicalConcept

CDISC packages are deltas: an item sits only in the packages where it was
added or changed, so the newest package usually does not hold it. "Latest" is
the unversioned item endpoint (its _links.parentPackage gives the date);
"oldest" is the first package, oldest first, that lists it. --all-packages
fetches the item from every package that lists it.

Requires a CDISC Library API key in CDISC_LIBRARY_API_KEY, set in the
environment or in `.development_env`. Run from the repo root:

    python tools/cdisc_bc_download.py [NAME ...] [--out DIR] [--all-packages]
"""

import argparse
import json
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

from usdm4.utility.cdisc_library import KEY_NAME, cdisc_api_key

API_ROOT = "https://api.library.cdisc.org/api/cosmos/v2"
GENERIC_PACKAGES = "/mdr/bc/packages"
SDTM_PACKAGES = "/mdr/specializations/sdtm/packages"
SDTM_LATEST = "/mdr/specializations/sdtm/datasetspecializations"


class Downloader:
    def __init__(self, api_key: str, out_dir: Path):
        self._session = requests.Session()
        self._session.headers.update({"api-key": api_key, "Accept": "application/json"})
        self._out = out_dir
        self._out.mkdir(parents=True, exist_ok=True)
        self._listings = {}

    def get(self, path: str) -> dict:
        url = path if path.startswith("http") else f"{API_ROOT}{path}"
        response = self._session.get(url, timeout=60)
        response.raise_for_status()
        return response.json()

    def save(self, name: str, data: dict) -> Path:
        path = self._out / name
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return path

    @staticmethod
    def package_date(data: dict) -> str:
        href = data.get("_links", {}).get("parentPackage", {}).get("href", "")
        parts = href.strip("/").split("/")
        return parts[-2] if len(parts) >= 2 else "unknown"

    @staticmethod
    def package_dates(packages: dict) -> list[str]:
        links = packages.get("_links", {}).get("packages", [])
        return sorted(link["href"].strip("/").split("/")[-2] for link in links)

    def listing(self, base: str, date: str, kind: str) -> list[dict]:
        key = (base, date)
        if key not in self._listings:
            data = self.get(f"{base}/{date}/{kind}")
            links = data.get("_links", {}).get(
                "datasetSpecializations"
                if kind == "datasetspecializations"
                else "biomedicalConcepts",
                [],
            )
            if isinstance(links, dict):
                links = [
                    x
                    for v in links.values()
                    for x in (v if isinstance(v, list) else [v])
                ]
            self._listings[key] = links
        return self._listings[key]

    def find_sdtm(self, date: str, name: str) -> str | None:
        for link in self.listing(SDTM_PACKAGES, date, "datasetspecializations"):
            if link["href"].rstrip("/").split("/")[-1] == name:
                return link["href"]
        for link in self.listing(SDTM_PACKAGES, date, "datasetspecializations"):
            if link.get("title", "").upper() == name.upper():
                return link["href"]
        return None

    def save_item(self, name: str, href: str) -> None:
        sdtm = self.get(href)
        date = self.package_date(sdtm)
        path = self.save(f"sdtm_{name}_{date}.json", sdtm)
        print(
            f"  {path.name}: {sdtm.get('shortName')}, {len(sdtm.get('variables', []))} variables"
        )
        parent = sdtm.get("_links", {}).get("parentBiomedicalConcept")
        if not parent:
            print("  no parentBiomedicalConcept link")
            return
        generic = self.get(parent["href"])
        gdate = self.package_date(generic)
        gpath = self.save(f"generic_{name}_{gdate}.json", generic)
        print(
            f"  {gpath.name}: {generic.get('conceptId')} {generic.get('shortName')}, "
            f"{len(generic.get('dataElementConcepts', []))} data element concepts "
            f"(linked from sdtm {date})"
        )

    def save_oldest_generic(
        self, name: str, concept_id: str, generic_dates: list[str]
    ) -> None:
        for date in generic_dates:
            for link in self.listing(GENERIC_PACKAGES, date, "biomedicalconcepts"):
                if link["href"].rstrip("/").split("/")[-1] == concept_id:
                    generic = self.get(link["href"])
                    path = self.save(f"generic_{name}_{date}.json", generic)
                    print(
                        f"  {path.name}: oldest generic BC package holding {concept_id}, "
                        f"{len(generic.get('dataElementConcepts', []))} data element concepts"
                    )
                    return
        print(f"  {concept_id} not found in any generic BC package")

    def run(self, names: list[str], all_packages: bool) -> None:
        generic_pkgs = self.get(GENERIC_PACKAGES)
        sdtm_pkgs = self.get(SDTM_PACKAGES)
        self.save("packages_generic.json", generic_pkgs)
        self.save("packages_sdtm.json", sdtm_pkgs)
        generic_dates = self.package_dates(generic_pkgs)
        sdtm_dates = self.package_dates(sdtm_pkgs)
        print(
            f"generic BC packages: {len(generic_dates)}, {generic_dates[0]} .. {generic_dates[-1]}"
        )
        print(
            f"SDTM specialization packages: {len(sdtm_dates)}, {sdtm_dates[0]} .. {sdtm_dates[-1]}"
        )

        for name in names:
            print(f"{name}:")
            try:
                latest = self.get(f"{SDTM_LATEST}/{name}")
            except requests.HTTPError as e:
                print(f"  not found ({e})")
                continue
            hrefs = []
            for date in sdtm_dates:
                href = self.find_sdtm(date, name)
                if href:
                    hrefs.append(href)
                    if not all_packages:
                        break
            if not all_packages:
                latest_date = self.package_date(latest)
                hrefs.append(
                    f"{SDTM_PACKAGES}/{latest_date}/datasetspecializations/{name}"
                )
            for href in dict.fromkeys(hrefs):
                self.save_item(name, href)
            concept = (
                latest.get("_links", {})
                .get("parentBiomedicalConcept", {})
                .get("href", "")
            )
            if concept:
                self.save_oldest_generic(
                    name, concept.rstrip("/").split("/")[-1], generic_dates
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="Download raw CDISC Library BC JSON.")
    parser.add_argument(
        "names",
        nargs="*",
        default=["SYSBP", "DIABP"],
        help="BC short names (SDTM dataset specialization ids)",
    )
    parser.add_argument("--out", default="./cdisc_bc_json", help="output directory")
    parser.add_argument(
        "--all-packages",
        action="store_true",
        help="fetch the item from every package that lists it",
    )
    args = parser.parse_args()

    load_dotenv(".development_env")
    api_key = cdisc_api_key()
    if not api_key:
        print(f"error: {KEY_NAME} is not set", file=sys.stderr)
        return 1
    Downloader(api_key, Path(args.out).expanduser()).run(args.names, args.all_packages)
    return 0


if __name__ == "__main__":
    sys.exit(main())
