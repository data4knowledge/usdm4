from typing import Literal

from .abbreviation import Abbreviation
from .administrable_product import AdministrableProduct
from .biomedical_concept import BiomedicalConcept
from .biomedical_concept_category import BiomedicalConceptCategory
from .biomedical_concept_surrogate import BiomedicalConceptSurrogate
from .code import Code
from .comment_annotation import CommentAnnotation
from .condition import Condition
from .eligibility_criterion import EligibilityCriterionItem
from .governance_date import GovernanceDate
from .identifier import ReferenceIdentifier, StudyIdentifier
from .medical_device import MedicalDevice
from .narrative_content import NarrativeContentItem
from .organization import Organization
from .product_organization_role import ProductOrganizationRole
from .study_amendment import StudyAmendment
from .study_design import (
    InterventionalStudyDesign,
    ObservationalStudyDesign,
)
from .study_intervention import StudyIntervention
from .study_role import StudyRole
from .study_title import StudyTitle
from .study_version_queries import StudyVersionQueries
from .syntax_template_dictionary import SyntaxTemplateDictionary


class StudyVersion(StudyVersionQueries):
    versionIdentifier: str
    rationale: str
    documentVersionIds: list[str] = []
    dateValues: list[GovernanceDate] = []
    amendments: list[StudyAmendment] = []
    businessTherapeuticAreas: list[Code] = []
    studyIdentifiers: list[StudyIdentifier]
    referenceIdentifiers: list[ReferenceIdentifier] = []
    studyDesigns: list[InterventionalStudyDesign | ObservationalStudyDesign] = []
    titles: list[StudyTitle]
    eligibilityCriterionItems: list[EligibilityCriterionItem] = []
    narrativeContentItems: list[NarrativeContentItem] = []
    abbreviations: list[Abbreviation] = []
    roles: list[StudyRole] = []
    organizations: list[Organization] = []
    studyInterventions: list[StudyIntervention] = []
    administrableProducts: list[AdministrableProduct] = []
    medicalDevices: list[MedicalDevice] = []
    productOrganizationRoles: list[ProductOrganizationRole] = []
    biomedicalConcepts: list[BiomedicalConcept] = []
    bcCategories: list[BiomedicalConceptCategory] = []
    bcSurrogates: list[BiomedicalConceptSurrogate] = []
    dictionaries: list[SyntaxTemplateDictionary] = []
    conditions: list[Condition] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyVersion"]
