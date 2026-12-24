from typing import Literal

from usdm4.ct import codes

from .api_base_model import ApiBaseModelWithId
from .code import Code


class StudyTitle(ApiBaseModelWithId):
    text: str
    type: Code
    instanceType: Literal["StudyTitle"]

    def is_official(self) -> bool:
        return self.type.code == codes.TITLE["official"]

    def is_acronym(self) -> bool:
        return self.type.code == codes.TITLE["acronym"]

    def is_short(self) -> bool:
        return self.type.code == codes.TITLE["brief"]
