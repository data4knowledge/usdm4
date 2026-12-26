from typing import Literal

from .api_base_model import ApiBaseModelWithId
from .code import Code


class Address(ApiBaseModelWithId):
    text: str | None = None
    lines: list[str] = []
    city: str | None = None
    district: str | None = None
    state: str | None = None
    postalCode: str | None = None
    country: Code | None = None
    instanceType: Literal["Address"]

    def set_text(self) -> None:
        text = ""
        for line in self.lines:
            text = Address._concat(text, line)
        for attr in ["city", "district", "state", "postalCode"]:
            text = Address._concat(text, self.__getattribute__(attr))
        self.text = Address._concat(text, self.country.decode) if self.country else text

    @staticmethod
    def _concat(text, value):
        if text:
            return text + ", " + value if value else text
        else:
            return value if value else ""
