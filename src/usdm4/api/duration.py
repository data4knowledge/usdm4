from typing import Literal

from .api_base_model import ApiBaseModelWithId
from .quantity_range import Quantity, Range


class Duration(ApiBaseModelWithId):
    text: str | None = None
    quantity: Quantity | Range | None = None
    durationWillVary: bool
    reasonDurationWillVary: str | None = None
    instanceType: Literal["Duration"]
