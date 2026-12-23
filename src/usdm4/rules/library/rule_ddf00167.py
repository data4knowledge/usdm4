# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00167(RuleTemplate):
    """
    DDF00167: A study definition document version must not be referenced more than once by the same study version.

    Applies to: StudyVersion
    Attributes: documentVersionIds
    """

    def __init__(self):
        super().__init__(
            "DDF00167",
            RuleTemplate.ERROR,
            "A study definition document version must not be referenced more than once by the same study version.",
        )

    def validate(self, config: dict) -> bool:
        return self._distinct_ids_check(config, "StudyVersion", "documentVersionIds")
