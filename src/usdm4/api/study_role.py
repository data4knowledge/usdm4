from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .assigned_person import AssignedPerson
from .code import Code
from .comment_annotation import CommentAnnotation
from .masking import Masking


class StudyRole(ApiBaseModelWithIdNameLabelAndDesc):
    code: Code
    appliesToIds: list[str] = []  # Going to allow for an empty list but really a role
    # should be attached to a Study Version or Design
    assignedPersons: list[AssignedPerson] = []
    organizationIds: list[str] = []
    masking: Masking | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyRole"]
