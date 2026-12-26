from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithIdNameAndLabel
from .comment_annotation import CommentAnnotation
from .response_code import ResponseCode


class BiomedicalConceptProperty(ApiBaseModelWithIdNameAndLabel):
    isRequired: bool
    isEnabled: bool
    datatype: str
    responseCodes: list[ResponseCode] = []
    code: AliasCode
    notes: list[CommentAnnotation] = []
    instanceType: Literal["BiomedicalConceptProperty"]
