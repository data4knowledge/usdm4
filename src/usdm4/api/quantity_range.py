from typing import Literal

from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithId


class QuantityRange(ApiBaseModelWithId):
    pass


class Quantity(QuantityRange):
    value: float
    unit: AliasCode | None = None
    instanceType: Literal["Quantity"]


class Range(QuantityRange):
    minValue: Quantity
    maxValue: Quantity
    isApproximate: bool
    instanceType: Literal["Range"]
