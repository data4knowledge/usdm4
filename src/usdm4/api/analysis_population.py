from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation


class AnalysisPopulation(ApiBaseModelWithIdNameLabelAndDesc):
    text: str
    subsetOfIds: list[str] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["AnalysisPopulation"]
