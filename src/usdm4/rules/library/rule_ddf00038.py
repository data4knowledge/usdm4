# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00038(RuleTemplate):
    """
    DDF00038: A scheduled decision instance must refer to a default condition.

    Applies to: ScheduledDecisionInstance
    Attributes: defaultConditionId
    """

    def __init__(self):
        super().__init__(
            "DDF00038",
            RuleTemplate.ERROR,
            "A scheduled decision instance must refer to a default condition.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("ScheduledDecisionInstance"):
            if not item.get("defaultConditionId"):
                self._add_failure(
                    "No default condition is specified",
                    "ScheduledDecisionInstance",
                    "defaultConditionId",
                    data.path_by_id(item["id"]),
                )
        return self._result()
