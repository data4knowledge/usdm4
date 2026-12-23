# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00204(RuleTemplate):
    """
    DDF00204: Narrative content must only reference narrative content that is specified within the same study definition document version.

    Applies to: NarrativeContent
    Attributes: previousId, nextId, childIds
    """

    def __init__(self):
        super().__init__(
            "DDF00204",
            RuleTemplate.ERROR,
            "Narrative content must only reference narrative content that is specified within the same study definition document version.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "NarrativeContent",
            ["previousId", "nextId", "childIds"],
            ["NarrativeContent"],
            ["StudyDefinitionDocumentVersion"],
        )
