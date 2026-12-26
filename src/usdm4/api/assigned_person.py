from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .extension import ExtensionAttribute
from .extensions_d4k import APCD_EXT_URL
from .person_name import PersonName


class AssignedPerson(ApiBaseModelWithIdNameLabelAndDesc):
    personName: PersonName
    jobTitle: str
    organizationId: str | None = None
    instanceType: Literal["AssignedPerson"]

    def contact_details(self) -> str | None:
        ext: ExtensionAttribute = self.get_extension(APCD_EXT_URL)
        return ext.valueString if ext else None
