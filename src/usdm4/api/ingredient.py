from typing import Literal

from .api_base_model import ApiBaseModelWithId
from .code import Code
from .substance import Substance


class Ingredient(ApiBaseModelWithId):
    role: Code
    substance: Substance
    instanceType: Literal["Ingredient"]
