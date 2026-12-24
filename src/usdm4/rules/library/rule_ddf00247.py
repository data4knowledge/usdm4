# Syntax template text across six classes must be valid USDM-XHTML.
# Delegates to the shared `xhtml_validation` module that wraps lxml +
# the bundled XML Schema (see rule_ddf00187.py for the same rationale).
from usdm4.rules.rule_template import RuleTemplate


SCOPE_CLASSES = [
    "EligibilityCriterionItem",
    "Characteristic",
    "Condition",
    "Objective",
    "Endpoint",
    "IntercurrentEvent",
]


class RuleDDF00247(RuleTemplate):
    """
    DDF00247: Syntax template text is expected to be HTML formatted.

    Applies to: EligibilityCriterionItem, Characteristic, Condition, Objective, Endpoint, IntercurrentEvent
    Attributes: text
    """

    def __init__(self):
        super().__init__(
            "DDF00247",
            RuleTemplate.WARNING,
            "Syntax template text is expected to be HTML formatted.",
        )

    def validate(self, config: dict) -> bool:
        return self._xhtml_check(config, SCOPE_CLASSES)
