# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00244(RuleTemplate):
    """
    DDF00244: Referenced items in the narrative content item texts must be available elsewhere in the data model.

    Applies to: NarrativeContentItem
    Attributes: text
    """

    def __init__(self):
        super().__init__(
            "DDF00244",
            RuleTemplate.ERROR,
            "Referenced items in the narrative content item texts must be available elsewhere in the data model.",
        )

    def validate(self, config: dict) -> bool:
        return self._reference_target_check(config, "NarrativeContentItem", "text")
