# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00059(RuleTemplate):
    """
    DDF00059: Within a study intervention, if more intervention codes are defined, they must be distinct.

    Applies to: StudyIntervention
    Attributes: codes
    """

    def __init__(self):
        super().__init__(
            "DDF00059",
            RuleTemplate.ERROR,
            "Within a study intervention, if more intervention codes are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        return self._distinct_codes_check(config, "StudyIntervention", "codes")
