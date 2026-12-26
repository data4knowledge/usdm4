from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation


class BiomedicalConceptSurrogate(ApiBaseModelWithIdNameLabelAndDesc):
    reference: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["BiomedicalConceptSurrogate"]
