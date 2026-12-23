from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors
from usdm4.api.extension import BaseCode
from usdm4.builder.builder import Builder


class BaseAssembler:
    MODULE = "usdm4.assembler.base_assembler.BaseAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        self._errors = errors
        self._builder = builder

    def execute(self, data: dict) -> None:
        pass

    @contextmanager
    def _catch(self, what: str, method: str) -> Iterator[None]:
        """Log an exception raised inside, and carry on after it.

        Used in two places only: round one item of a list, so that an item
        that fails is left out and the rest are still built, and round an
        assembler's whole run, so that the other assemblers still run.
        ``Builder.create`` never needs it: it logs its own failures and
        returns ``None``, which the caller checks for.

        Args:
            what: What is being built, for the message ("arm 'Active'").
            method: The calling method, for the location.
        """
        try:
            yield
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of {what}",
                e,
                KlassMethodLocation(self.MODULE, method),
            )

    @staticmethod
    def _created(items: Iterable[Any]) -> list[Any]:
        """The objects that were built, without the ``None`` that the builder
        returns for one that failed."""
        return [item for item in items if item is not None]

    def _label_to_name(self, text: str) -> str:
        return text.upper().replace(" ", "-")

    @staticmethod
    def _base_code(code) -> BaseCode:
        """valueCode is a BaseCode, not the API Code class (as for SIT_EXT_URL)."""
        return BaseCode(
            **code.model_dump(
                include={
                    "id",
                    "code",
                    "codeSystem",
                    "codeSystemVersion",
                    "decode",
                    "instanceType",
                }
            )
        )
