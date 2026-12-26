from typing import Literal

from .api_base_model import ApiBaseModelWithId, ApiBaseModelWithIdNameLabelAndDesc


class ParameterMap(ApiBaseModelWithId):
    tag: str
    reference: str
    instanceType: Literal["ParameterMap"]


class SyntaxTemplateDictionary(ApiBaseModelWithIdNameLabelAndDesc):
    parameterMaps: list[ParameterMap] = []  # Allow for empty list, not in API
    instanceType: Literal["SyntaxTemplateDictionary"]
