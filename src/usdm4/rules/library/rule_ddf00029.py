# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00029(RuleTemplate):
    """
    DDF00029: An encounter must only reference encounters that are specified within the same study design.

    Applies to: Encounter
    Attributes: previousId, nextId
    """

    def __init__(self):
        super().__init__(
            "DDF00029",
            RuleTemplate.ERROR,
            "An encounter must only reference encounters that are specified within the same study design.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "Encounter",
            ["previousId", "nextId"],
            ["Encounter"],
        )
