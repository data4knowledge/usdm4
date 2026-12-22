"""What the CT, BC and CORE code share about using the CDISC Library."""

import os
import warnings

KEY_NAME = "CDISC_LIBRARY_API_KEY"
OLD_KEY_NAME = "CDISC_API_KEY"


class CDISCLibraryError(Exception):
    """Data asked of the CDISC Library was not received, or not all of it."""


def cdisc_api_key(api_key: str | None = None) -> str | None:
    """The CDISC Library API key: the one given, else ``CDISC_LIBRARY_API_KEY``
    from the environment, else the old name ``CDISC_API_KEY`` with a warning."""
    if api_key:
        return api_key
    if key := os.environ.get(KEY_NAME):
        return key
    if key := os.environ.get(OLD_KEY_NAME):
        warnings.warn(
            f"{OLD_KEY_NAME} is the old name of the CDISC Library API key. "
            f"Set {KEY_NAME} instead.",
            FutureWarning,
            stacklevel=2,
        )
        return key
    return None


def require_api_key(api_key: str | None) -> None:
    """Stops a fetch that has no key before it makes a request."""
    if not api_key:
        raise CDISCLibraryError(f"no CDISC Library API key, set {KEY_NAME}")
