from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00234(RuleTemplate):
    """
    DDF00234: A unit must not be specified for a planned enrollment number.

    Applies to: StudyDesignPopulation, StudyCohort
    Attributes: plannedEnrollmentNumber
    """

    def __init__(self):
        super().__init__(
            "DDF00234",
            RuleTemplate.ERROR,
            "A unit must not be specified for a planned enrollment number.",
        )

    def validate(self, config: dict) -> bool:
        return self._no_unit_check(
            config, "plannedEnrollmentNumber", "planned enrollment number"
        )
