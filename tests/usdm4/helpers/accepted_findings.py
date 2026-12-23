"""What d4k and CDISC CORE report on the assembled full study, and why each
finding is accepted. Anything else they report is a fault."""

from typing import NamedTuple


class Accepted(NamedTuple):
    """``d4k`` is None for a rule that d4k passes and CORE does not."""

    d4k: str | None
    core: str
    reason: str


FULL_STUDY = (
    Accepted(
        "DDF00035",
        "CORE-000427",
        "The control type C49648 and the intervention role C753 are both named "
        "'Placebo' in the ICH M11 terminology.",
    ),
    Accepted(
        "DDF00101",
        "CORE-001065",
        "It wants a procedure that refers to an intervention. The input has no "
        "code for a procedure, so none is built.",
    ),
    Accepted(
        None,
        "CORE-000961",
        "CORE wants every encounter of the design on the main timeline, and the "
        "sampling timeline has its own. d4k's DDF00087 compares only those on the "
        "main timeline (docs/cre_issues.md, Policy).",
    ),
)
