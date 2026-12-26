from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithId
from .code import Code


class GeographicScope(ApiBaseModelWithId):
    type: Code
    code: AliasCode | None = None
    instanceType: Literal["GeographicScope"]
