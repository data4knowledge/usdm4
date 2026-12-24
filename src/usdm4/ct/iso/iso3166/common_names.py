"""Everyday country names that differ from the name ISO 3166 gives."""

import unicodedata

# The names in everyday use, by alpha-3 code. "Korea" and "Congo" alone are not
# here: each may be either of two countries, and ISO names one of them "Congo".
_COMMON_NAMES = {
    "ARE": ["UAE"],
    "BOL": ["Bolivia"],
    "BRN": ["Brunei"],
    "CHN": ["People's Republic of China"],
    "CIV": ["Ivory Coast"],
    "COD": ["Democratic Republic of the Congo", "DR Congo", "DRC"],
    "COG": ["Republic of the Congo"],
    "CPV": ["Cape Verde"],
    "CZE": ["Czech Republic"],
    "FLK": ["Falkland Islands"],
    "FSM": ["Micronesia"],
    "GBR": [
        "United Kingdom",
        "UK",
        "Great Britain",
        "England",
        "Northern Ireland",
        "Scotland",
        "Wales",
    ],
    "IRN": ["Iran"],
    "KOR": ["South Korea", "Republic of Korea"],
    "LAO": ["Laos"],
    "MAC": ["Macau"],
    "MDA": ["Moldova", "Republic of Moldova"],
    "MKD": ["Macedonia"],
    "MMR": ["Burma"],
    "PRK": ["North Korea", "Democratic People's Republic of Korea"],
    "PSE": ["Palestine"],
    "RUS": ["Russia"],
    "SWZ": ["Swaziland"],
    "SYR": ["Syria"],
    "TLS": ["East Timor"],
    "TUR": ["Türkiye"],
    "TWN": ["Taiwan"],
    "TZA": ["Tanzania"],
    "USA": ["United States", "USA", "US"],
    "VAT": ["Vatican City"],
    "VEN": ["Venezuela"],
    "VGB": ["British Virgin Islands"],
    "VIR": ["United States Virgin Islands", "US Virgin Islands"],
    "VNM": ["Vietnam"],
}


def name_key(name: str) -> str:
    """The name without the differences that do not matter: case, accents,
    full stops, the kind of apostrophe and a leading "The"."""
    text = unicodedata.normalize("NFKD", name.replace("’", "'"))
    text = "".join(c for c in text if c != "." and not unicodedata.combining(c))
    return " ".join(text.upper().split()).removeprefix("THE ")


_CODE_BY_KEY = {
    name_key(name): code for code, names in _COMMON_NAMES.items() for name in names
}


def common_name_code(name: str) -> str | None:
    """The alpha-3 code of an everyday name, None when it is not one."""
    return _CODE_BY_KEY.get(name_key(name))
