from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation
from .procedure import Procedure


class Activity(ApiBaseModelWithIdNameLabelAndDesc):
    previousId: str | None = None
    nextId: str | None = None
    childIds: list[str] = []
    definedProcedures: list[Procedure] = []
    biomedicalConceptIds: list[str] = []
    bcCategoryIds: list[str] = []
    bcSurrogateIds: list[str] = []
    timelineId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Activity"]
