from typing import Literal, Union

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .strength import Strength


class Substance(ApiBaseModelWithIdNameLabelAndDesc):
    codes: list[Code] = []
    strengths: list[Strength] = []  # Not in API
    referenceSubstance: Union["Substance", None] = None
    instanceType: Literal["Substance"]
