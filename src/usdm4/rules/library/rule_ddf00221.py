from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00221(RuleTemplate):
    """
    DDF00221: Within a study design, if more therapeutic areas are defined, they must be distinct.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: therapeuticAreas
    """

    def __init__(self):
        super().__init__(
            "DDF00221",
            RuleTemplate.ERROR,
            "Within a study design, if more therapeutic areas are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        self._distinct_codes_check(
            config, "InterventionalStudyDesign", "therapeuticAreas"
        )
        self._distinct_codes_check(
            config, "ObservationalStudyDesign", "therapeuticAreas"
        )
        return self._result()
