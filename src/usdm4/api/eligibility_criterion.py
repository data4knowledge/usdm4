from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation
from .syntax_template import SyntaxTemplate


class EligibilityCriterion(ApiBaseModelWithIdNameLabelAndDesc):
    category: Code
    identifier: str
    criterionItemId: str
    nextId: str | None = None
    previousId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["EligibilityCriterion"]


class EligibilityCriterionItem(SyntaxTemplate):
    instanceType: Literal["EligibilityCriterionItem"]
