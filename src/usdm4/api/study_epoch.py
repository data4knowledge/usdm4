from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation


class StudyEpoch(ApiBaseModelWithIdNameLabelAndDesc):
    type: Code
    previousId: str | None = None
    nextId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyEpoch"]
