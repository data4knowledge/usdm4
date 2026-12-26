from typing import Any

from pydantic import BaseModel, ConfigDict


class InputModel(BaseModel):
    """Base of every assembler input block.

    A field the schema does not know is refused, never dropped: a misspelt or
    out-of-date field would otherwise lose its data without a word.
    """

    model_config = ConfigDict(strict=False, extra="forbid")


def as_list(value: Any) -> Any:
    """For a field that takes one value or a list: always a list, empty for
    ``None``."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
