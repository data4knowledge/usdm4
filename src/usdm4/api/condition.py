from typing import Literal

from .syntax_template import SyntaxTemplate


class Condition(SyntaxTemplate):
    contextIds: list[str] = []
    appliesToIds: list[str] = []
    instanceType: Literal["Condition"]
