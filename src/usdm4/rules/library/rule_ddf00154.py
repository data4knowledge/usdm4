# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00154(RuleTemplate):
    """
    DDF00154: A study design must not be characterized as both "Single-Centre" and "Multicentre".

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: characteristics
    """

    def __init__(self):
        super().__init__(
            "DDF00154",
            RuleTemplate.ERROR,
            'A study design must not be characterized as both "Single-Centre" and "Multicentre".',
        )

    def validate(self, config: dict) -> bool:
        return self._exclusive_characteristics_check(config, "C217004", "C217005")
