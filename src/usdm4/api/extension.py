import json
from typing import Literal, Union

from pydantic import BaseModel, Field

from .serialize import serialize_as_json


class Extension(BaseModel):
    id: str = Field(min_length=1)
    url: str

    def to_json(self):
        return json.dumps(self, default=serialize_as_json)


class BaseDataType(BaseModel):
    id: str = Field(min_length=1)

    def to_json(self):
        return json.dumps(self, default=serialize_as_json)


class BaseCode(BaseDataType):
    code: str
    codeSystem: str
    codeSystemVersion: str
    decode: str
    instanceType: Literal["Code"]
    extensionAttributes: list["ExtensionAttribute"] = []


class BaseAliasCode(BaseDataType):
    standardCode: BaseCode
    standardCodeAliases: list[BaseCode] = []
    instanceType: Literal["AliasCode"]
    extensionAttributes: list["ExtensionAttribute"] = []


class BaseQuantity(BaseDataType):
    value: float
    unit: BaseAliasCode | None = None
    instanceType: Literal["Quantity"]
    extensionAttributes: list["ExtensionAttribute"] = []


class BaseRange(BaseDataType):
    minValue: BaseQuantity
    maxValue: BaseQuantity
    isApproximate: bool
    instanceType: Literal["Range"]
    extensionAttributes: list["ExtensionAttribute"] = []


class ExtensionAttribute(Extension):
    # values or extension attributes, never both.
    valueString: str | None = None
    valueBoolean: bool | None = None
    valueInteger: int | None = None
    valueId: str | None = None
    valueQuantity: BaseQuantity | None = None
    valueRange: BaseRange | None = None
    valueCode: BaseCode | None = None
    valueAliasCode: BaseAliasCode | None = None
    valueExtensionClass: Union["ExtensionClass", None] = None
    extensionAttributes: list["ExtensionAttribute"] = []
    instanceType: Literal["ExtensionAttribute"]


class ExtensionClass(Extension):
    extensionAttributes: list["ExtensionAttribute"] = []
    instanceType: Literal["ExtensionClass"]
