from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00165(RuleTemplate):
    """
    DDF00165: If a section title is to be displayed then a title must be specified and vice versa.

    Applies to: NarrativeContent
    Attributes: sectionTitle, displaySectionTitle
    """

    def __init__(self):
        super().__init__(
            "DDF00165",
            RuleTemplate.ERROR,
            "If a section title is to be displayed then a title must be specified and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        return self._section_display_check(
            config, "displaySectionTitle", "sectionTitle"
        )
