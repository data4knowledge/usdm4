# Note: rule text says "same timeline", not same study design. Timing
# lives under ScheduleTimeline.timings; the referenced SAI lives
# under ScheduleTimeline.instances. Both must share the same
# ScheduleTimeline ancestor.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00046(RuleTemplate):
    """
    DDF00046: A timing must only be specified as being relative to/from a scheduled activity/decision instance that is defined within the same timeline as the timing.

    Applies to: Timing
    Attributes: relativeFromScheduledInstanceId, relativeToScheduledInstanceId
    """

    def __init__(self):
        super().__init__(
            "DDF00046",
            RuleTemplate.ERROR,
            "A timing must only be specified as being relative to/from a scheduled activity/decision instance that is defined within the same timeline as the timing.",
        )

    def validate(self, config: dict) -> bool:
        return self._not_in_other_scope_check(
            config,
            "Timing",
            ["relativeFromScheduledInstanceId", "relativeToScheduledInstanceId"],
            ["ScheduleTimeline"],
        )
