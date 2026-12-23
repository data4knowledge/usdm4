# MANUAL: do not regenerate
#
# CORE does not report this: CORE-000836 looks for a parent named StudyDesign, a class v4
# does not write to a file. The rule text is followed.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00072(RuleTemplate):
    """
    DDF00072: A study cell must only reference an epoch that is defined within the same study design as the study cell.

    Applies to: StudyCell
    Attributes: epochId
    """

    def __init__(self):
        super().__init__(
            "DDF00072",
            RuleTemplate.ERROR,
            "A study cell must only reference an epoch that is defined within the same study design as the study cell.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "StudyCell",
            ["epochId"],
            ["StudyEpoch"],
        )
