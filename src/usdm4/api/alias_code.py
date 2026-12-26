from typing import Literal

from .api_base_model import ApiBaseModelWithId
from .code import Code


class AliasCode(ApiBaseModelWithId):
    standardCode: Code
    standardCodeAliases: list[Code] = []
    instanceType: Literal["AliasCode"]
