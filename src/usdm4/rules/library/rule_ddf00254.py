from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00254(RuleTemplate):
    """
    DDF00254: An activity must only reference child activities that are specified within the same study design.

    Applies to: Activity
    Attributes: children
    """

    def __init__(self):
        super().__init__(
            "DDF00254",
            RuleTemplate.ERROR,
            "An activity must only reference child activities that are specified within the same study design.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(config, "Activity", ["childIds"], ["Activity"])
