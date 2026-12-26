from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .quantity_range import Quantity, Range


class Strength(ApiBaseModelWithIdNameLabelAndDesc):
    numerator: Quantity | Range
    denominator: Quantity | None = None
    instanceType: Literal["Strength"]
