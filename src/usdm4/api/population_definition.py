from typing import Annotated, Literal

from annotated_types import Len

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .characteristic import Characteristic
from .code import Code
from .comment_annotation import CommentAnnotation
from .quantity_range import Quantity, Range


class PopulationDefinition(ApiBaseModelWithIdNameLabelAndDesc):
    includesHealthySubjects: bool
    plannedEnrollmentNumber: Quantity | Range | None = None
    plannedCompletionNumber: Quantity | Range | None = None
    plannedSex: Annotated[list[Code], Len(min_length=0, max_length=2)] = []
    criterionIds: list[str] = []
    plannedAge: Range | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["PopulationDefinition"]


class StudyCohort(PopulationDefinition):
    characteristics: list[Characteristic] = []
    indicationIds: list[str] = []
    instanceType: Literal["StudyCohort"]


class StudyDesignPopulation(PopulationDefinition):
    cohorts: list[StudyCohort] = []
    instanceType: Literal["StudyDesignPopulation"]
