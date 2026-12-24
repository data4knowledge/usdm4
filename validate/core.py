"""Validate a USDM4 JSON file using CDISC CORE rules and write results to YAML.

The YAML is the result's ``report()``, with the same layout as the one from
``d4k.py``. ``outcomes`` lists only the rules that found something.
"""

import argparse
import sys
from pathlib import Path

import yaml

from usdm4 import USDM4


def main():
    parser = argparse.ArgumentParser(
        description="Validate a USDM4 JSON file using CDISC CORE rules"
    )
    parser.add_argument("file", help="Path to USDM JSON file")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Output YAML file path (default: <input_stem>_core.yaml)",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        help="Cache directory for CDISC resources",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Show the CORE engine's own log and console output",
    )
    args = parser.parse_args()

    input_path = Path(args.file)
    if not input_path.exists():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    output_path = (
        Path(args.output)
        if args.output
        else input_path.with_name(f"{input_path.stem}_core.yaml")
    )

    usdm = USDM4(cache_dir=args.cache_dir)

    print(f"Validating {input_path} ...", file=sys.stderr)
    result = usdm.validate_core(
        str(input_path), cache_dir=args.cache_dir, verbose=args.verbose
    )

    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(result.report(), f, default_flow_style=False, sort_keys=False)

    print(f"Results written to {output_path}", file=sys.stderr)
    for message in result.load_errors:
        print(message, file=sys.stderr)
    if result.rules_executed == 0:
        print(
            f"NOT VALIDATED: no rules ran "
            f"({result.execution_error_count} execution errors)",
            file=sys.stderr,
        )
    elif result.is_valid:
        print(f"Validation PASSED, {result.finding_count} warning(s)", file=sys.stderr)
    else:
        print(
            f"Validation found {result.finding_count} issue(s) "
            f"across {len(result.findings)} rule(s)",
            file=sys.stderr,
        )
        if result.execution_error_count > 0:
            print(
                f"({result.execution_error_count} execution errors filtered)",
                file=sys.stderr,
            )
    sys.exit(0 if result.is_valid else 1)


if __name__ == "__main__":
    main()
