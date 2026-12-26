from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation
from .duration import Duration
from .quantity_range import Quantity


class Administration(ApiBaseModelWithIdNameLabelAndDesc):
    duration: Duration
    dose: Quantity | None = None
    route: AliasCode | None = None
    frequency: AliasCode | None = None
    administrableProductId: str | None = None
    medicalDeviceId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Administration"]
