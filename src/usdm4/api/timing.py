from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code


class Timing(ApiBaseModelWithIdNameLabelAndDesc):
    type: Code
    value: str
    valueLabel: str
    relativeToFrom: Code
    relativeFromScheduledInstanceId: str
    relativeToScheduledInstanceId: str | None = None
    windowLower: str | None = None
    windowUpper: str | None = None
    windowLabel: str | None = None
    instanceType: Literal["Timing"]
