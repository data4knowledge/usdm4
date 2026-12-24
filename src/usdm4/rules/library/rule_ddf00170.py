from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00170(RuleTemplate):
    """
    DDF00170: All abbreviations defined for a study version must be unique.

    Applies to: Abbreviation
    Attributes: abbreviatedText
    """

    def __init__(self):
        super().__init__(
            "DDF00170",
            RuleTemplate.ERROR,
            "All abbreviations defined for a study version must be unique.",
        )

    def validate(self, config: dict) -> bool:
        return self._unique_in_scope_check(
            config, "Abbreviation", ["abbreviatedText"], ["StudyVersion"]
        )
