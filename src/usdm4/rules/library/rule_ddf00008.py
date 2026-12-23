from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00008(RuleTemplate):
    """
    DDF00008: A scheduled activity instance must refer to either a default condition or a timeline exit, but not both.

    Applies to: ScheduledActivityInstance
    Attributes: timelineExit, defaultCondition
    """

    def __init__(self):
        super().__init__(
            "DDF00008",
            RuleTemplate.ERROR,
            "A scheduled activity instance must refer to either a default condition or a timeline exit, but not both.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for instance in data.instances_by_klass("ScheduledActivityInstance"):
            condition = bool(instance.get("defaultConditionId"))
            timeline_exit = bool(instance.get("timelineExitId"))
            if condition == timeline_exit:
                self._add_failure(
                    f"{'Both' if condition else 'Neither'} of the default condition and the timeline exit are specified, exactly one is needed",
                    "ScheduledActivityInstance",
                    "defaultConditionId, timelineExitId",
                    data.path_by_id(instance["id"]),
                )
        return self._result()
