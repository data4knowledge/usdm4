from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation


class StudyArm(ApiBaseModelWithIdNameLabelAndDesc):
    type: Code
    dataOriginDescription: str
    dataOriginType: Code
    populationIds: list[str] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyArm"]
