from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code


class ProductOrganizationRole(ApiBaseModelWithIdNameLabelAndDesc):
    code: Code
    appliesToIds: list[str] = []
    organizationId: str
    instanceType: Literal["ProductOrganizationRole"]
