from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation
from .identifier import MedicalDeviceIdentifier


class MedicalDevice(ApiBaseModelWithIdNameLabelAndDesc):
    hardwareVersion: str | None = None
    softwareVersion: str | None = None
    embeddedProductId: str | None = None
    sourcing: Code | None = None
    identifiers: list[MedicalDeviceIdentifier] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["MedicalDevice"]
