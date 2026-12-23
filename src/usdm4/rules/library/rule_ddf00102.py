# MANUAL: do not regenerate
#
# An id that is not in the file is reported too; CORE-000819 only reports an exit
# of another timeline.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00102(RuleTemplate):
    """
    DDF00102: A scheduled activity instance must only reference a timeline exit that is defined within the same schedule timeline as the scheduled activity instance.

    Applies to: ScheduledActivityInstance
    Attributes: timelineExitId
    """

    def __init__(self):
        super().__init__(
            "DDF00102",
            RuleTemplate.ERROR,
            "A scheduled activity instance must only reference a timeline exit that is defined within the same schedule timeline as the scheduled activity instance.",
        )

    def validate(self, config: dict) -> bool:
        return self._same_scope_check(
            config,
            "ScheduledActivityInstance",
            ["timelineExitId"],
            ["ScheduleTimelineExit"],
            ["ScheduleTimeline"],
        )
