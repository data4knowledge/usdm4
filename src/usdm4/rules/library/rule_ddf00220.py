from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00220(RuleTemplate):
    """
    DDF00220: Within a study design, if more sub types are defined, they must be distinct.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: subTypes
    """

    def __init__(self):
        super().__init__(
            "DDF00220",
            RuleTemplate.ERROR,
            "Within a study design, if more sub types are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        self._distinct_codes_check(
            config, "InterventionalStudyDesign", "subTypes", True
        )
        self._distinct_codes_check(config, "ObservationalStudyDesign", "subTypes", True)
        return self._result()
