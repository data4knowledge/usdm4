from typing import Literal

from .administration import Administration
from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation
from .quantity_range import Quantity


class StudyIntervention(ApiBaseModelWithIdNameLabelAndDesc):
    role: Code
    type: Code
    minimumResponseDuration: Quantity | None = None
    codes: list[Code] = []
    administrations: list[Administration] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyIntervention"]
