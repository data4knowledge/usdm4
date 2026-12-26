from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation


class BiomedicalConceptCategory(ApiBaseModelWithIdNameLabelAndDesc):
    childIds: list[str] = []
    memberIds: list[str] = []
    code: AliasCode | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["BiomedicalConceptCategory"]
