from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc


class BiospecimenRetention(ApiBaseModelWithIdNameLabelAndDesc):
    isRetained: bool
    includesDNA: bool | None = None
    instanceType: Literal["BiospecimenRetention"]
