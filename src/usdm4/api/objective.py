from typing import Literal

from .code import Code
from .endpoint import Endpoint
from .syntax_template import SyntaxTemplate


class Objective(SyntaxTemplate):
    level: Code
    endpoints: list[Endpoint] = []
    instanceType: Literal["Objective"]
