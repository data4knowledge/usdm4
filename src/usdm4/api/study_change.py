from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .document_content_reference import DocumentContentReference


class StudyChange(ApiBaseModelWithIdNameLabelAndDesc):
    summary: str
    rationale: str
    changedSections: list[DocumentContentReference]
    instanceType: Literal["StudyChange"]
