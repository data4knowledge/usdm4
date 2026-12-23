import json
import os


class Library:
    """The ISO 639-1 languages: two-letter code and English name, from
    https://github.com/datasets/language-codes (``language-codes.csv``).

    A language may have several names, separated by "; " as ISO gives them
    ("Spanish; Castilian"). Any one of them finds it.
    """

    BASE_PATH = "ct/iso/iso639"

    def __init__(self, root_path: str):
        self.system = "ISO 639-1"
        self.version = "2007"
        self.filepath = os.path.join(root_path, self.BASE_PATH, "iso639.json")
        self._by_code: dict[str, tuple[str, str]] = {}
        self._by_name: dict[str, tuple[str, str]] = {}

    def load(self) -> None:
        with open(self.filepath, encoding="utf-8") as f:
            for item in json.load(f):
                entry = (item["code"], item["name"])
                self._by_code[item["code"]] = entry
                for name in [item["name"], *item["name"].split("; ")]:
                    self._by_name[name.upper()] = entry

    def code(self, decode: str) -> tuple[str | None, str | None]:
        """The code and name of a language, given one of its names."""
        return self._by_name.get(decode.strip().upper(), (None, None))

    def decode(self, code: str) -> tuple[str | None, str | None]:
        """The code and name of a language, given its code."""
        return self._by_code.get(code.strip().lower(), (None, None))

    def code_or_decode(self, text: str) -> tuple[str | None, str | None]:
        code, name = self.decode(text)
        return (code, name) if code else self.code(text)
