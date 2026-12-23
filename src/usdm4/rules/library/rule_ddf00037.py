# MANUAL: do not regenerate
from usdm4.rules.primitives import children
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00037(RuleTemplate):
    """
    DDF00037: At least one scheduled activity instance within a timeline must point to a timeline exit.

    Applies to: ScheduleTimeline
    Attributes: timelineExitId
    """

    def __init__(self):
        super().__init__(
            "DDF00037",
            RuleTemplate.ERROR,
            "At least one scheduled activity instance within a timeline must point to a timeline exit.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for timeline in data.instances_by_klass("ScheduleTimeline"):
            if not any(
                instance.get("timelineExitId")
                for instance in children(timeline, "instances")
            ):
                self._add_failure(
                    "No scheduled activity instance in this timeline points to a timeline exit",
                    "ScheduleTimeline",
                    "timelineExitId",
                    data.path_by_id(timeline["id"]),
                )
        return self._result()
