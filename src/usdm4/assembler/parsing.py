"""Reads the dates, durations and booleans that the input gives as text."""

import datetime

from dateutil import parser
from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors

MODULE = "usdm4.assembler.parsing"

ZERO_DURATION = "PT0M"

# The ISO 8601 form of each unit, by the ways the input writes it.
DURATION_UNITS = [
    (["Y", "YRS", "YR", "YEARS", "YEAR"], "P{}Y"),
    (["MTHS", "MTH", "MONTHS", "MONTH"], "P{}M"),
    (["W", "WKS", "WK", "WEEKS", "WEEK"], "P{}W"),
    (["D", "DYS", "DY", "DAYS", "DAY"], "P{}D"),
    (["H", "HRS", "HR", "HOURS", "HOUR"], "PT{}H"),
    (["M", "MINS", "MIN", "MINUTES", "MINUTE"], "PT{}M"),
    (["S", "SECS", "SEC", "SECONDS", "SECOND"], "PT{}S"),
]

# What the date parser fills in for a part the text does not give. They differ in
# year, month and day, so a date that needs one differs between the two.
_DATE_DEFAULTS = (datetime.datetime(2000, 1, 1), datetime.datetime(2001, 2, 2))

TRUE_TEXTS = ("true", "1", "yes", "y")


def to_date(text: str | None, errors: Errors) -> datetime.datetime | None:
    """The date in the text; None, with a warning, when it holds none. "March
    2024" is not a date: no part of one is made up."""
    input_text = text.strip() if text else ""
    if not input_text:
        return None
    location = KlassMethodLocation(MODULE, "to_date")
    preview = input_text[:80] + ("…" if len(input_text) > 80 else "")
    try:
        date, other = (parser.parse(input_text, default=d) for d in _DATE_DEFAULTS)
        if date == other:
            return date
        errors.warning(
            f"'{preview}' is not a full date; treating as absent.",
            location,
        )
    except (ValueError, TypeError, OverflowError):
        # A normal case: a protocol often has other text here, such as "Not
        # applicable" or "TBD".
        errors.warning(
            f"No date detected for '{preview}'; treating as absent.", location
        )
    except Exception as e:
        errors.exception(f"Unexpected error decoding date text '{text}'", e, location)
    return None


def iso8601_duration(value: int | float, unit: str | None, errors: Errors) -> str:
    """The value and unit as an ISO 8601 duration; zero, with a warning, when
    the unit is not known."""
    if value == 0:
        return ZERO_DURATION
    unit_text = (unit or "").strip().upper()
    for units, form in DURATION_UNITS:
        if unit_text in units:
            return form.format(value)
    errors.warning(
        f"Failed to encode ISO8601 duration of '{value}, {unit}'",
        KlassMethodLocation(MODULE, "iso8601_duration"),
    )
    return ZERO_DURATION


def to_boolean(text: str | None) -> bool:
    """True for a yes; False for anything else."""
    return bool(text) and text.lower() in TRUE_TEXTS
