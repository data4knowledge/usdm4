from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .geographic_scope import GeographicScope
from .quantity_range import Quantity


class SubjectEnrollment(ApiBaseModelWithIdNameLabelAndDesc):
    quantity: Quantity
    forGeographicScope: GeographicScope | None = None
    forStudyCohortId: str | None = None
    forStudySiteId: str | None = None
    instanceType: Literal["SubjectEnrollment"]
