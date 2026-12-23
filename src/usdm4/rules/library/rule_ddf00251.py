# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00251(RuleTemplate):
    """
    DDF00251: A study cohort must only reference indications that are  defined within the same study design.

    Applies to: StudyCohort
    Attributes: indicationIds
    """

    def __init__(self):
        super().__init__(
            "DDF00251",
            RuleTemplate.ERROR,
            "A study cohort must only reference indications that are  defined within the same study design.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "StudyCohort",
            ["indicationIds"],
            ["Indication"],
        )
