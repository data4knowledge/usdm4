from typing import Literal

from .administrable_product_property import AdministrableProductProperty
from .alias_code import AliasCode
from .api_base_model import ApiBaseModelWithIdNameLabelAndDesc
from .code import Code
from .comment_annotation import CommentAnnotation
from .identifier import AdministrableProductIdentifier
from .ingredient import Ingredient


class AdministrableProduct(ApiBaseModelWithIdNameLabelAndDesc):
    pharmacologicClass: Code | None = None
    administrableDoseForm: AliasCode
    productDesignation: Code
    sourcing: Code | None = None
    properties: list[AdministrableProductProperty] = []
    identifiers: list[AdministrableProductIdentifier] = []
    ingredients: list[Ingredient] = []
    notes: list[CommentAnnotation] = []
    instanceType: Literal["AdministrableProduct"]
