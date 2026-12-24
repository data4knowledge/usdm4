from typing import List, Literal
from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from datetime import date

from usdm4.ct import codes

from .code import Code
from .geographic_scope import GeographicScope


class GovernanceDate(ApiBaseModelWithIdNameLabelAndDesc):
    type: Code
    dateValue: date
    geographicScopes: List[GeographicScope]
    instanceType: Literal["GovernanceDate"]


class HasApprovalDate:
    """The approval date of a model that has ``dateValues``."""

    def approval_date(self) -> GovernanceDate | None:
        return next(
            (x for x in self.dateValues if x.type.code == codes.APPROVAL_DATE), None
        )

    def approval_date_value(self) -> date | None:
        approval = self.approval_date()
        return approval.dateValue if approval else None

    def approval_date_text(self) -> str | None:
        approval = self.approval_date()
        return approval.dateValue.strftime("%Y-%m-%d") if approval else None
