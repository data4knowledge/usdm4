from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00164(RuleTemplate):
    """
    DDF00164: If a section number is to be displayed then a number must be specified and vice versa.

    Applies to: NarrativeContent
    Attributes: sectionNumber, displaySectionNumber
    """

    def __init__(self):
        super().__init__(
            "DDF00164",
            RuleTemplate.ERROR,
            "If a section number is to be displayed then a number must be specified and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        return self._section_display_check(
            config, "displaySectionNumber", "sectionNumber"
        )
