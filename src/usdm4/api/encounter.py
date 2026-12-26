from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation
from .transition_rule import TransitionRule


class Encounter(ApiBaseModelWithIdNameLabelAndDesc):
    type: Code
    previousId: str | None = None
    nextId: str | None = None
    scheduledAtId: str | None = None
    environmentalSettings: list[Code] = []
    contactModes: list[Code] = []
    transitionStartRule: TransitionRule | None = None
    transitionEndRule: TransitionRule | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["Encounter"]
