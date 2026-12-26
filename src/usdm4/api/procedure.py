from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation


class Procedure(ApiBaseModelWithIdNameLabelAndDesc):
    procedureType: str
    code: Code
    studyInterventionId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Procedure"]
