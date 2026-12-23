from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00034(RuleTemplate):
    """
    DDF00034: If duration will vary (attribute durationWillVary is True) then a reason (attribute reasonDurationWillVary) must be given and vice versa.

    Applies to: Duration
    Attributes: durationWillVary, reasonDurationWillVary
    """

    def __init__(self):
        super().__init__(
            "DDF00034",
            RuleTemplate.ERROR,
            "If duration will vary (attribute durationWillVary is True) then a reason (attribute reasonDurationWillVary) must be given and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for duration in data.instances_by_klass("Duration"):
            varies = duration.get("durationWillVary")
            if varies is not bool(duration.get("reasonDurationWillVary")):
                self._add_failure(
                    f"durationWillVary is {varies}, which does not fit the reason given",
                    "Duration",
                    "durationWillVary, reasonDurationWillVary",
                    data.path_by_id(duration["id"]),
                )
        return self._result()
