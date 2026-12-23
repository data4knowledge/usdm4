# MANUAL: do not regenerate
#
# The content is in a document and the items are in a study version. As in
# CORE-000944, an item of any version of the study is accepted.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00168(RuleTemplate):
    """
    DDF00168: A piece of narrative content must only reference narrative content items that have been defined within the study version as the narrative content.

    Applies to: NarrativeContent
    Attributes: contentItemId
    """

    def __init__(self):
        super().__init__(
            "DDF00168",
            RuleTemplate.ERROR,
            "A piece of narrative content must only reference narrative content items that have been defined within the study version as the narrative content.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "NarrativeContent",
            ["contentItemId"],
            ["NarrativeContentItem"],
            ["Study"],
        )
