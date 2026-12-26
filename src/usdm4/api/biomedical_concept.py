from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithIdNameAndLabel
from .biomedical_concept_property import BiomedicalConceptProperty
from .comment_annotation import CommentAnnotation


class BiomedicalConcept(ApiBaseModelWithIdNameAndLabel):
    synonyms: list[str] = []
    reference: str
    properties: list[BiomedicalConceptProperty] = []
    code: AliasCode
    notes: list[CommentAnnotation] = []
    instanceType: Literal["BiomedicalConcept"]
