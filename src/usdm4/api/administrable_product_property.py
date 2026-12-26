from typing import Literal

from .api_base_model import ApiBaseModelWithIdAndName
from .code import Code
from .quantity_range import Quantity


class AdministrableProductProperty(ApiBaseModelWithIdAndName):
    text: str
    type: Code
    quantity: Quantity | None = None
    instanceType: Literal["AdministrableProductProperty"]
