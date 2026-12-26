from typing import Literal

from usdm4.ct import codes

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .comment_annotation import CommentAnnotation
from .extension import ExtensionAttribute
from .extensions_d4k import SI_EXT_URL
from .geographic_scope import GeographicScope
from .governance_date import GovernanceDate
from .study_amendment_impact import StudyAmendmentImpact
from .study_amendment_reason import StudyAmendmentReason
from .study_change import StudyChange
from .subject_enrollment import SubjectEnrollment


class StudyAmendment(ApiBaseModelWithIdNameLabelAndDesc):
    number: str
    summary: str
    primaryReason: StudyAmendmentReason
    secondaryReasons: list[StudyAmendmentReason] = []
    changes: list[StudyChange] = []  # Not in API
    impacts: list[StudyAmendmentImpact] = []
    geographicScopes: list[GeographicScope]
    enrollments: list[SubjectEnrollment] = []
    dateValues: list[GovernanceDate] = []
    previousId: str | None = None
    notes: list[CommentAnnotation] = []
    instanceType: Literal["StudyAmendment"]

    def site_identifier_scopes(self) -> list[str]:
        ext: ExtensionAttribute = self.get_extension(SI_EXT_URL)
        return [x.valueString for x in ext.extensionAttributes] if ext else []

    def site_identifier_scopes_as_text(self) -> str:
        return (",").join(self.site_identifier_scopes())

    def primary_reason_as_text(self) -> str:
        return self.primaryReason.reason_as_text()

    def primary_other_reason_as_text(self) -> str:
        return self.primaryReason.other_reason_as_text()

    def secondary_reason_as_text(self) -> str:
        return (
            self.secondaryReasons[0].reason_as_text()
            if len(self.secondaryReasons) > 0
            else ""
        )

    def secondary_other_reason_as_text(self) -> str:
        return (
            self.secondaryReasons[0].other_reason_as_text()
            if len(self.secondaryReasons) > 0
            else ""
        )

    def secondary_reasons_as_text(self) -> list[str]:
        return [reason.reason_as_text() for reason in self.secondaryReasons]

    def secondary_other_reasons_as_text(self) -> list[str]:
        return [reason.other_reason_as_text() for reason in self.secondaryReasons]

    def is_global(self) -> bool:
        for scope in self.geographicScopes:
            if scope.type.code == codes.GLOBAL:
                return True
        return False
