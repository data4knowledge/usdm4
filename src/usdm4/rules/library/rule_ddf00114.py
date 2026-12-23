from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00114(RuleTemplate):
    """
    DDF00114: If specified, the context of a condition must point to a valid instance in the activity or scheduled activity instance class.

    Applies to: Condition
    Attributes: contextIds
    """

    def __init__(self):
        super().__init__(
            "DDF00114",
            RuleTemplate.ERROR,
            "If specified, the context of a condition must point to a valid instance in the activity or scheduled activity instance class.",
        )

    def validate(self, config: dict) -> bool:
        return self._target_klass_check(
            config,
            "Condition",
            "contextIds",
            ["Activity", "ScheduledActivityInstance"],
        )
