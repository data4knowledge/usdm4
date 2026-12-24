# Range case of Strength.numerator. When minValue / maxValue are present
# (each an embedded Quantity with its own `value`), each must carry a
# non-empty `unit`.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00239(RuleTemplate):
    """
    DDF00239: If a strength numerator range is specified, both the minValue and maxValue must have a unit.

    Applies to: Strength
    Attributes: numerator
    """

    def __init__(self):
        super().__init__(
            "DDF00239",
            RuleTemplate.ERROR,
            "If a strength numerator range is specified, both the minValue and maxValue must have a unit.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for strength in data.instances_by_klass("Strength"):
            numerator = strength.get("numerator") or {}
            for name in ("minValue", "maxValue"):
                quantity = numerator.get(name)  # None unless it is a Range
                if quantity and not quantity.get("unit"):
                    self._add_failure(
                        f"Strength.numerator.{name} has a value but no unit",
                        "Strength",
                        "numerator",
                        data.path_by_id(strength["id"]),
                    )
        return self._result()
