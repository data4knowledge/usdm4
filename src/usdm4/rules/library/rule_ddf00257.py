# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00257(RuleTemplate):
    """
    DDF00257: A study design must not be characterized as both "Single Country" and "Multiple Countries".

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: characteristics
    """

    def __init__(self):
        super().__init__(
            "DDF00257",
            RuleTemplate.ERROR,
            'A study design must not be characterized as both "Single Country" and "Multiple Countries".',
        )

    def validate(self, config: dict) -> bool:
        return self._exclusive_characteristics_check(config, "C217006", "C217007")
