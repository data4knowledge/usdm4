# MANUAL: do not regenerate
#
# An anchor is a ScheduledActivityInstance of the timeline that a Fixed Reference
# timing of the same timeline is relative *from* (CORE-000868). DDF00011 requires
# that id; DDF00007 allows the relative-to id to be left out.
from usdm4.rules.primitives import children
from usdm4.rules.rule_template import RuleTemplate
from usdm4.rules.timing import is_fixed_reference


class RuleDDF00009(RuleTemplate):
    """
    DDF00009: Each schedule timeline must contain at least one anchor (fixed time) - i.e., at least one scheduled activity instance that is referenced by a Fixed Reference timing.

    Applies to: Timing
    Attributes: type
    """

    def __init__(self):
        super().__init__(
            "DDF00009",
            RuleTemplate.ERROR,
            "Each schedule timeline must contain at least one anchor (fixed time) - i.e., at least one scheduled activity instance that is referenced by a Fixed Reference timing.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for timeline in data.instances_by_klass("ScheduleTimeline"):
            activity_ids = {
                instance["id"]
                for instance in children(timeline, "instances")
                if instance["instanceType"] == "ScheduledActivityInstance"
            }
            anchor_ids = {
                timing.get("relativeFromScheduledInstanceId")
                for timing in children(timeline, "timings")
                if is_fixed_reference(timing)
            }
            if activity_ids.isdisjoint(anchor_ids):
                self._add_failure(
                    "ScheduleTimeline has no anchor — no scheduled activity instance "
                    "in it is referenced by a Fixed Reference timing",
                    "ScheduleTimeline",
                    "timings.type, instances",
                    data.path_by_id(timeline["id"]),
                )
        return self._result()
