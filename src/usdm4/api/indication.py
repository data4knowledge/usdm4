from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation


class Indication(ApiBaseModelWithIdNameLabelAndDesc):
    codes: list[Code] = []
    isRareDisease: bool
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Indication"]
