from typing import Literal

from .address import Address
from .api_base_model import ApiBaseModelWithIdNameAndLabel
from .code import Code
from .study_site import StudySite


class Organization(ApiBaseModelWithIdNameAndLabel):
    type: Code
    identifierScheme: str
    identifier: str
    legalAddress: Address | None = None
    managedSites: list[StudySite] = []
    instanceType: Literal["Organization"]
