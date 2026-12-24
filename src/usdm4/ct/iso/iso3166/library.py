import json
import os

from usdm4.ct.iso.iso3166.common_names import common_name_code, name_key


class Library:
    BASE_PATH = "ct/iso/iso3166"

    def __init__(self, root_path: str):
        self.system = "ISO 3166 1 alpha3"
        # ISO 3166 has no code for a region: the file gives each country the
        # UN M49 codes of its region and sub-regions (GitHub 125)
        self.region_system = "UN M49"
        self.version = "2020-08"
        self.filepath = os.path.join(root_path, self.BASE_PATH, "iso3166.json")
        self.db = None

    def load(self) -> None:
        with open(self.filepath, encoding="utf-8") as f:
            self.db = json.load(f)

    def code_or_decode(self, text: str) -> tuple[str | None, str | None]:
        text = text.strip()
        code, name = self._get_decode(text)
        if not code:
            code, name = self._get_code(text)
        return code, name

    def code(self, decode: str) -> tuple[str | None, str | None]:
        """The code and ISO name of a country, given that name or one in
        everyday use ("United States")."""
        return self._get_code(decode)

    def decode(self, code: str) -> tuple[str | None, str | None]:
        return self._get_decode(code)

    def region_code(self, text: str) -> tuple[str | None, str | None]:
        """The UN M49 code and name of a region, given its name or its code."""
        return self._get_region(text)

    def _get_decode(self, code: str) -> tuple[str | None, str | None]:
        field = "alpha-2" if len(code) == 2 else "alpha-3"
        entry = next((item for item in self.db if item[field] == code), None)
        return (None, None) if entry is None else (entry["alpha-3"], entry["name"])

    def _get_code(self, decode: str) -> tuple[str | None, str | None]:
        key, code = name_key(decode), common_name_code(decode)
        entry = next(
            (
                item
                for item in self.db
                if item["alpha-3"] == code or name_key(item["name"]) == key
            ),
            None,
        )
        return (None, None) if entry is None else (entry["alpha-3"], entry["name"])

    def _get_region(self, text: str) -> tuple[str | None, str | None]:
        value = text.upper()
        for scope in ["region", "sub-region", "intermediate-region"]:
            entry = next(
                (
                    item
                    for item in self.db
                    if value in (item[scope].upper(), item[f"{scope}-code"])
                ),
                None,
            )
            if entry:
                return entry[f"{scope}-code"], entry[scope]
        return None, None
