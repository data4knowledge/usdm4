from usdm4.rules.primitives import children, is_global
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00151(RuleTemplate):
    """
    DDF00151: If geographic scope type is global then there must be only one geographic scope specified.

    Applies to: GovernanceDate
    Attributes: geographicScopes
    """

    def __init__(self):
        super().__init__(
            "DDF00151",
            RuleTemplate.ERROR,
            "If geographic scope type is global then there must be only one geographic scope specified.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for date in data.instances_by_klass("GovernanceDate"):
            scopes = children(date, "geographicScopes")
            if len(scopes) > 1 and any(map(is_global, scopes)):
                self._add_failure(
                    f"A global geographic scope is one of {len(scopes)} scopes, it must be the only one",
                    "GovernanceDate",
                    "geographicScopes",
                    data.path_by_id(date["id"]),
                )
        return self._result()
