import re
from typing import ClassVar

from simple_error_log.error_location import KlassMethodLocation

from usdm4.api.duration import Duration
from usdm4.api.quantity_range import Quantity
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.schema.study_design_schema import AdministrationDurationInput


class QuantityAssembler(BaseAssembler):
    """
    Assembler responsible for reading value and unit text ("10 mg", "6 weeks")
    into Quantity and Duration objects.
    """

    MODULE = "usdm4.assembler.quantity_assembler.QuantityAssembler"

    # Value + unit, e.g. "10 mg", "1mg", "2.5 mg/kg", "1 min", "5 %".
    QUANTITY_RE = re.compile(
        r"^\s*(\d+(?:\.\d+)?)\s*([A-Za-z%\u00b5\u03bc][A-Za-z0-9/%\u00b5\u03bc]*)\s*$"
    )

    # The text of a duration that the input does not state.
    NOT_STATED = "Not stated"

    # Spellings the CT unit lookup does not know; normalised before lookup.
    UNIT_ALIASES: ClassVar[dict] = {"mcg": "ug", "\u00b5g": "ug", "\u03bcg": "ug"}

    def quantity(
        self, text: str | None, label: str, warn_no_match: bool = False
    ) -> Quantity | None:
        """The ``Quantity`` for value+unit text, or None when it is not one.

        The unit resolves via CDISC CT, trying the raw form, a known alias
        (mcg/µg → ug), then the singular ("weeks" → "week"). A unit that does
        not resolve is warned.

        Args:
            text: The text to read.
            label: What the text is ("dose"), for the warnings.
            warn_no_match: Whether text that is not value+unit is warned too.
                Leave it off where free text is expected.
        """
        if not text:
            return None
        location = KlassMethodLocation(self.MODULE, "quantity")
        match = self.QUANTITY_RE.match(text)
        if not match:
            if warn_no_match:
                self._errors.warning(
                    f"Could not parse {label} '{text}' as value+unit; "
                    "keeping raw text.",
                    location,
                )
            return None
        value, unit_text = float(match.group(1)), match.group(2)
        lookup = self.UNIT_ALIASES.get(unit_text.lower(), unit_text)
        unit_code = self._builder.cdisc_unit_code(lookup)
        if unit_code is None and lookup.lower().endswith("s"):
            unit_code = self._builder.cdisc_unit_code(lookup[:-1])
        if unit_code is None:
            self._errors.warning(
                f"{label.capitalize()} unit '{unit_text}' not recognised; "
                "keeping raw text.",
                location,
            )
            return None
        return self._builder.create(
            Quantity,
            {"value": value, "unit": self._builder.alias_code(unit_code)},
        )

    def unit(self, text: str) -> Quantity | None:
        """One of a unit given with no value ("mL" in "50 mg/mL"), or None
        when the unit does not resolve."""
        unit_code = self._builder.cdisc_unit_code(text.strip())
        if unit_code is None:
            return None
        return self._builder.create(
            Quantity, {"value": 1.0, "unit": self._builder.alias_code(unit_code)}
        )

    def duration(
        self, duration: AdministrationDurationInput | None, of: str
    ) -> Duration | None:
        """The ``Duration`` for the input.

        ``quantity`` is parsed as a value+unit string; when it does not parse
        ("until progression") the raw string is kept on ``Duration.text``
        alongside any description rather than being dropped. A duration needs
        a text or a quantity (DDF00033), so one with neither says that it is
        not stated, and is warned.

        Args:
            duration: The input, or None when there is none.
            of: What the duration is of, for the warning.
        """
        duration = duration or AdministrationDurationInput()
        text = duration.description.strip() or None
        raw = (duration.quantity or "").strip()
        quantity = self.quantity(raw, "duration")
        if raw and quantity is None:
            text = f"{text} ({raw})" if text else raw
        if not text and quantity is None:
            text = self.NOT_STATED
            self._errors.warning(
                f"No duration stated for {of}; recorded as '{text}'",
                KlassMethodLocation(self.MODULE, "duration"),
            )
        return self._builder.create(
            Duration,
            {
                "text": text,
                "quantity": quantity,
                "durationWillVary": duration.will_vary,
                "reasonDurationWillVary": duration.will_vary_reason or None,
            },
        )
