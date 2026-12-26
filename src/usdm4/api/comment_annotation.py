from typing import Literal

from .api_base_model import ApiBaseModelWithId
from .code import Code


class CommentAnnotation(ApiBaseModelWithId):
    text: str
    codes: list[Code] = []
    instanceType: Literal["CommentAnnotation"]
