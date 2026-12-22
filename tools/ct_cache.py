"""Force-refresh the CDISC CT (Controlled Terminology) library caches.

Fetches the CT from the CDISC Library API and then replaces the two on-disk CT
caches: the code lists USDM uses (`library_cache_usdm.yaml`) and every code list
in the packages (`library_cache_all.yaml`). Use this when the CDISC publishes a
new CT package and you want the local caches to pick it up. If any of the CT for
a cache is not received, that cache is left as it was and the script says what
failed.

Requires a CDISC Library API key in CDISC_LIBRARY_API_KEY. The script reads
`.development_env` from the current working directory; run from the repo root:

    python tools/ct_cache.py
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

from usdm4.ct.cdisc.library import Library

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "usdm4"


def main() -> int:
    load_dotenv(".development_env")
    status = 0
    for type in [Library.USDM, Library.ALL]:
        try:
            Library(str(PACKAGE), type).refresh()
            print(f"\nCT cache '{type}' refreshed")
        except Exception as e:
            print(
                f"\nCT cache '{type}' not refreshed, it is as it was: {e}",
                file=sys.stderr,
            )
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
