from typing import Literal

from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc


class TransitionRule(ApiBaseModelWithIdNameLabelAndDesc):
    text: str
    instanceType: Literal["TransitionRule"]
