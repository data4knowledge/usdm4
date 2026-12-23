"""Force-refresh the CDISC BC (Biomedical Concept) library cache.

Loads the two CT caches first (BC depends on CT), then fetches the BCs from the
CDISC Library API and replaces the on-disk BC cache. Use this when the CDISC
publishes a new BC package and you want the local cache to pick it up. If any
request fails, the cache is left as it was and the script says what failed.

Requires a CDISC Library API key in CDISC_LIBRARY_API_KEY. The script reads
`.development_env` from the current working directory; run from the repo root:

    python tools/bc_cache.py
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

from usdm4.bc.cdisc.library import Library as BcLibrary
from usdm4.ct.cdisc.library import Library as CtLibrary

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "usdm4"


def main() -> int:
    load_dotenv(".development_env")
    try:
        ct = CtLibrary(str(PACKAGE))
        ct.load()
        BcLibrary(str(PACKAGE), ct).refresh()
    except Exception as e:
        print(f"\nBC cache not refreshed, it is as it was: {e}", file=sys.stderr)
        return 1
    print("\nBC cache refreshed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
