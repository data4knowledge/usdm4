# Range.minValue and Range.maxValue are each an embedded Quantity
# { value, unit }. Per CORE:
#   $EqUnit = (minValue.unit.standardCode.code == maxValue.unit.standardCode.code)
#              OR (both units missing/null)
#   fail if $EqUnit AND (maxValue.value <= minValue.value)
# When units differ, the comparison is skipped — this rule doesn't
# handle unit conversion.
from usdm4.rules.primitives import code_of
from usdm4.rules.rule_template import RuleTemplate


def _unit_code(quantity: dict) -> str | None:
    """The code of the unit of a Quantity, or None when it has no unit."""
    return code_of((quantity.get("unit") or {}).get("standardCode"))


class RuleDDF00241(RuleTemplate):
    """
    DDF00241: If the unit is the same (or missing) for both the minimum and maximum value, then the minimum value must be less than the maximum value.

    Applies to: Range
    Attributes: minValue, maxValue
    """

    def __init__(self):
        super().__init__(
            "DDF00241",
            RuleTemplate.ERROR,
            "If the unit is the same (or missing) for both the minimum and maximum value, then the minimum value must be less than the maximum value.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("Range"):
            low, high = item["minValue"], item["maxValue"]
            if _unit_code(low) == _unit_code(high) and high["value"] <= low["value"]:
                self._add_failure(
                    f"Range.maxValue ({high['value']}) <= minValue ({low['value']}) with matching/absent units",
                    "Range",
                    "minValue, maxValue",
                    data.path_by_id(item["id"]),
                )
        return self._result()
