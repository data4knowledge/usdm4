# MANUAL: do not regenerate
#
# Two dates clash when they have the same type and share a geographic scope: the
# same scope type and, for a country or region, the same code.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00181(RuleTemplate):
    """
    DDF00181: Date values associated to a study protocol document version must be unique regarding the combination of type and geographic scopes of the date.

    Applies to: StudyDefinitionDocumentVersion
    Attributes: dateValues
    """

    def __init__(self):
        super().__init__(
            "DDF00181",
            RuleTemplate.ERROR,
            "Date values associated to a study protocol document version must be unique regarding the combination of type and geographic scopes of the date.",
        )

    def validate(self, config: dict) -> bool:
        return self._distinct_dates_check(config, "StudyDefinitionDocumentVersion")
