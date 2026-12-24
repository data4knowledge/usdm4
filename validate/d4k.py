"""Validate a USDM4 JSON file using the d4k rule library and write results to YAML.

This is the sibling of ``core.py``. Where ``core.py`` runs the CDISC CORE
JSONata engine, this script runs the usdm4 Python rule library
(``USDM4.validate`` → ``RulesValidation4`` → ``RulesValidationEngine``) and
emits a YAML report whose shape is easy to diff against the CORE YAML via
``compare.py``.

Output shape::

    file: <path>
    engine: d4k
    is_valid: true|false
    rules_executed: <int>
    finding_count: <int>
    counts:
      success: <int>
      failure: <int>
      exception: <int>
      not_implemented: <int>
    outcomes:
      - rule_id: DDF00010
        status: Failure
        error_count: 3
        errors:
          - message: ...
            klass: TransitionRule
            attribute: name
            path: $.Study...
            level: Error
        exception: null
"""

import argparse
import sys
from pathlib import Path

import yaml

from usdm4 import USDM4
from usdm4.rules.results import RuleStatus


def main():
    parser = argparse.ArgumentParser(
        description="Validate a USDM4 JSON file using the d4k rule library"
    )
    parser.add_argument("file", help="Path to USDM JSON file")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Output YAML file path (default: <input_stem>_d4k.yaml)",
    )
    args = parser.parse_args()

    input_path = Path(args.file)
    if not input_path.exists():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    output_path = (
        Path(args.output)
        if args.output
        else input_path.with_name(f"{input_path.stem}_d4k.yaml")
    )

    usdm = USDM4()

    print(f"Validating {input_path} ...", file=sys.stderr)
    result = usdm.validate(str(input_path))

    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(result.report(), f, default_flow_style=False, sort_keys=False)

    print(f"Results written to {output_path}", file=sys.stderr)
    if result.count() == 0:
        print("NOT VALIDATED: no rules ran", file=sys.stderr)
    elif result.passed():
        print(f"Validation PASSED, {result.finding_count} warning(s)", file=sys.stderr)
    elif result.passed_or_not_implemented():
        not_impl = result.status_count(RuleStatus.NOT_IMPLEMENTED)
        print(
            f"Validation PASSED (all implemented rules). "
            f"{not_impl} rule(s) not implemented.",
            file=sys.stderr,
        )
    else:
        print(
            f"Validation FAILED: {result.finding_count} finding(s) across "
            f"{result.status_count(RuleStatus.FAILURE)} rule(s); "
            f"{result.status_count(RuleStatus.EXCEPTION)} rule exception(s).",
            file=sys.stderr,
        )

    sys.exit(0 if result.passed_or_not_implemented() else 1)


if __name__ == "__main__":
    main()
