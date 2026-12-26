from typing import Literal

from .api_base_model import ApiBaseModelWithId, ApiBaseModelWithIdNameLabelAndDesc


class ConditionAssignment(ApiBaseModelWithId):
    condition: str
    conditionTargetId: str
    instanceType: Literal["ConditionAssignment"]


class ScheduledInstance(ApiBaseModelWithIdNameLabelAndDesc):
    defaultConditionId: str | None = None
    epochId: str | None = None
    instanceType: Literal["ScheduledInstance"]


class ScheduledActivityInstance(ScheduledInstance):
    timelineId: str | None = None
    timelineExitId: str | None = None
    activityIds: list[str] = []
    encounterId: str | None = None
    instanceType: Literal["ScheduledActivityInstance"]


class ScheduledDecisionInstance(ScheduledInstance):
    conditionAssignments: list[
        ConditionAssignment
    ]  # = []  # Allow for empty list, not in API
    instanceType: Literal["ScheduledDecisionInstance"]
