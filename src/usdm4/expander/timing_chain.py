"""The time of a scheduled instance, read from its chain of timings."""

from simple_error_log import Errors
from simple_error_log.error_location import KlassMethodLocation

from usdm4.api.schedule_timeline import ScheduleTimeline
from usdm4.api.timing import Timing

from .tick import Tick

MODULE = "usdm4.expander.timing_chain"
BEFORE = "C201357"
FIXED_REFERENCE = "C201358"


def time_from_anchor(
    timeline: ScheduleTimeline, instance_id: str, errors: Errors | None = None
) -> tuple[int, str] | None:
    """(time from the anchor, anchor id) of an instance; None when its timings
    do not lead to an anchor. A duration that cannot be read counts as zero.
    ``errors`` is told of either; leave it out when another call reports."""
    tick = 0
    current = instance_id
    seen = set()
    while current not in seen:
        seen.add(current)
        timing = timeline.find_timing_from(current)
        if timing is None:
            break
        if timing.type.code == FIXED_REFERENCE:
            # An anchor may state a time of its own, which is only its own.
            own = _ticks(timing, errors) if current == instance_id else 0
            return tick + own, current
        value = _ticks(timing, errors)
        tick += -value if timing.type.code == BEFORE else value
        current = timing.relativeToScheduledInstanceId
    if errors is not None:
        errors.warning(
            f"The timings of instance '{instance_id}' do not lead to an anchor, "
            f"it takes the time of the instance before it",
            KlassMethodLocation(MODULE, "time_from_anchor"),
        )
    return None


def _ticks(timing: Timing, errors: Errors | None) -> int:
    try:
        return Tick(duration=timing.value).tick
    except Exception as e:  # noqa: BLE001 - Tick raises a bare Exception
        if errors is not None:
            errors.error(
                f"Failed to decode duration '{timing.value}', {e}",
                KlassMethodLocation(MODULE, "_ticks"),
            )
        return 0
