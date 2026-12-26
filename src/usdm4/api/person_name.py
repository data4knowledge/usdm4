from typing import Literal

from .api_base_model import ApiBaseModelWithId


class PersonName(ApiBaseModelWithId):
    text: str | None = None
    familyName: str | None = None
    givenNames: list[str] = []
    prefixes: list[str] = []
    suffixes: list[str] = []
    instanceType: Literal["PersonName"]
