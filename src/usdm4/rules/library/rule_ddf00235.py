from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00235(RuleTemplate):
    """
    DDF00235: A unit must not be specified for a planned completion number.

    Applies to: StudyDesignPopulation, StudyCohort
    Attributes: plannedCompletionNumber
    """

    def __init__(self):
        super().__init__(
            "DDF00235",
            RuleTemplate.ERROR,
            "A unit must not be specified for a planned completion number.",
        )

    def validate(self, config: dict) -> bool:
        return self._no_unit_check(
            config, "plannedCompletionNumber", "planned completion number"
        )
