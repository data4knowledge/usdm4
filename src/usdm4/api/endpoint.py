from typing import Literal

from .code import Code
from .syntax_template import SyntaxTemplate


class Endpoint(SyntaxTemplate):
    purpose: str
    level: Code
    instanceType: Literal["Endpoint"]
