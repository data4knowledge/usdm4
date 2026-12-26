from typing import Literal

from .api_base_model import ApiBaseModelWithId


class ScheduleTimelineExit(ApiBaseModelWithId):
    instanceType: Literal["ScheduleTimelineExit"]
