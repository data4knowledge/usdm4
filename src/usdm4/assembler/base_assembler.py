from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors

from usdm4.api.extension import BaseCode
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.governance_date import GovernanceDate
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.parsing import to_date
from usdm4.builder.builder import Builder
from usdm4.ct import codes


class BaseAssembler:
    MODULE = "usdm4.assembler.base_assembler.BaseAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        self._errors = errors
        self._builder = builder
        self._encoder = Encoder(builder, errors)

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

    def _unique_name(self, klass: type, name: str) -> str:
        """The name, with a number when an object of the class has it already:
        names are unique per class (DDF00010), and the builder refuses a
        second. For a name that nothing in the input refers to."""
        unique = name
        number = 1
        while self._builder.cross_reference.get_by_name(klass, unique) is not None:
            number += 1
            unique = f"{name}-{number}"
        return unique

    def _name_and_label(self, label: str, default: str) -> dict[str, str | None]:
        """The ``name`` and ``label`` of an object that is named from its
        label. A name is required, so with no label it is ``default``, which
        is warned."""
        if label.strip():
            return {"name": self._label_to_name(label), "label": label}
        self._errors.warning(
            f"No label stated; the name '{default}' is used",
            KlassMethodLocation(self.MODULE, "_name_and_label"),
        )
        return {"name": default, "label": None}

    def _global_scope(self) -> GeographicScope | None:
        return self._builder.create(
            GeographicScope, {"type": self._builder.cdisc_code(codes.GLOBAL)}
        )

    def _approval_date(self, name: str, text: str) -> GovernanceDate | None:
        """An approval date of global scope, or None when the text is not a
        full date, which is warned unless the text is empty."""
        date = to_date(text, self._errors)
        if date is None:
            return None
        type_code = self._builder.cdisc_code(codes.APPROVAL_DATE)
        scope = self._global_scope()
        return self._builder.create(
            GovernanceDate,
            {
                "name": name,
                "type": type_code,
                "dateValue": date,
                "geographicScopes": self._created([scope]),
            },
        )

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
