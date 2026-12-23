from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00219(RuleTemplate):
    """
    DDF00219: Within a study design, if more characteristics are defined, they must be distinct.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: characteristics
    """

    def __init__(self):
        super().__init__(
            "DDF00219",
            RuleTemplate.ERROR,
            "Within a study design, if more characteristics are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        self._distinct_codes_check(
            config, "InterventionalStudyDesign", "characteristics", True
        )
        self._distinct_codes_check(
            config, "ObservationalStudyDesign", "characteristics", True
        )
        return self._result()
