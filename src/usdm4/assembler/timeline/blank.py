"""A blank main timeline, for a study whose schedule of activities is not
known (GitHub 126).

USDM holds the planned duration of trial participation (M11 1.1.2) on the main
timeline. A source that states the duration and gives no schedule, an M11 FHIR
message for one, needs a timeline to hold it."""

from collections.abc import Callable

from usdm4.api.extension import ExtensionAttribute
from usdm4.api.extensions_d4k import BTL_EXT_URL
from usdm4.api.schedule_timeline import ScheduleTimeline
from usdm4.api.schedule_timeline_exit import ScheduleTimelineExit
from usdm4.api.scheduled_instance import ScheduledActivityInstance
from usdm4.api.study_epoch import StudyEpoch
from usdm4.api.timing import Timing
from usdm4.assembler.timeline.plan import FIXED
from usdm4.builder.builder import Builder

SYNTHESISED = (
    "synthesised: no schedule of activities supplied; holds the planned "
    "duration of trial participation"
)


def blank_main_timeline(
    builder: Builder,
    epochs: list[StudyEpoch],
    unique_name: Callable[[type, str], str],
) -> ScheduleTimeline | None:
    """The least the USDM rules allow: one instance with no activity, in the
    first epoch, as the entry (required) and the way out (DDF00037, DDF00108),
    and the timing that anchors it (DDF00009). None when a part of it is not
    built. ``BTL_EXT_URL`` marks it. ``unique_name``: a name no other object of
    the class has; a master protocol can have one of these for each design."""
    extension = builder.create(
        ExtensionAttribute, {"url": BTL_EXT_URL, "valueString": SYNTHESISED}
    )
    exit = builder.create(ScheduleTimelineExit, {})
    if extension is None or exit is None:
        return None
    instance = builder.create(
        ScheduledActivityInstance,
        {
            "name": unique_name(ScheduledActivityInstance, "BLANK-TIMELINE-ENTRY"),
            "description": "Entry to the blank timeline; not a visit",
            "label": "",
            "timelineExitId": exit.id,
            "epochId": epochs[0].id if epochs else None,
            "activityIds": [],
        },
    )
    if instance is None:
        return None
    timing = builder.create(
        Timing,
        {
            "name": unique_name(Timing, "BLANK-TIMELINE-ANCHOR"),
            "description": None,
            "label": "",
            "type": builder.klass_and_attribute_value(Timing, "type", FIXED),
            "value": "P0D",
            "valueLabel": "",
            "relativeToFrom": builder.klass_and_attribute_value(
                Timing, "relativeToFrom", "start to start"
            ),
            "windowLabel": None,
            "windowLower": "",
            "windowUpper": "",
            "relativeFromScheduledInstanceId": instance.id,
            "relativeToScheduledInstanceId": instance.id,
        },
    )
    if timing is None:
        return None
    return builder.create(
        ScheduleTimeline,
        {
            "mainTimeline": True,
            "name": unique_name(ScheduleTimeline, "TIMELINE-1"),
            "description": "Blank main timeline: the schedule of activities is "
            "not known",
            "label": "Main timeline",
            "entryCondition": "Subject identified",
            "entryId": instance.id,
            "exits": [exit],
            "instances": [instance],
            "timings": [timing],
            "extensionAttributes": [extension],
        },
    )
