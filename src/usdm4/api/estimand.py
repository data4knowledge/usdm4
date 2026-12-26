from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation
from .intercurrent_event import IntercurrentEvent


class Estimand(ApiBaseModelWithIdNameLabelAndDesc):
    populationSummary: str
    analysisPopulationId: str
    interventionIds: list[str]
    variableOfInterestId: str
    intercurrentEvents: list[IntercurrentEvent]
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Estimand"]
