from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation
from .transition_rule import TransitionRule


class StudyElement(ApiBaseModelWithIdNameLabelAndDesc):
    transitionStartRule: TransitionRule | None = None
    transitionEndRule: TransitionRule | None = None
    studyInterventionIds: list[str] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyElement"]
