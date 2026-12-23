from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00222(RuleTemplate):
    """
    DDF00222: Within a study design, if more intent types are defined, they must be distinct.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: intentTypes
    """

    def __init__(self):
        super().__init__(
            "DDF00222",
            RuleTemplate.ERROR,
            "Within a study design, if more intent types are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        return self._distinct_codes_check(
            config, "InterventionalStudyDesign", "intentTypes", True
        )
