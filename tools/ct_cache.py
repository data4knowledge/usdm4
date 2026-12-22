"""Force-refresh the CDISC CT (Controlled Terminology) library cache.

Fetches the CT from the CDISC Library API and then replaces the on-disk CT
cache. Use this when the CDISC publishes a new CT package and you want the
local cache to pick it up. If any of the CT is not received, the cache is left
as it was and the script says what failed.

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
    try:
        Library(str(PACKAGE)).refresh()
    except Exception as e:
        print(f"\nCT cache not refreshed, it is as it was: {e}", file=sys.stderr)
        return 1
    print("\nCT cache refreshed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
