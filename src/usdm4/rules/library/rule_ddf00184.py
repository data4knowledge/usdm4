# MANUAL: do not regenerate
#
# The reference substance is held inside the substance, so the pair is read from the
# ingredient down. A data store lookup by id returns only one of two instances
# with the same id. There is no CORE rule.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00184(RuleTemplate):
    """
    DDF00184: A substance must not references itself as a reference substance.

    Applies to: Substance
    Attributes: referenceSubstance
    """

    def __init__(self):
        super().__init__(
            "DDF00184",
            RuleTemplate.ERROR,
            "A substance must not references itself as a reference substance.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for ingredient in data.instances_by_klass("Ingredient"):
            substance = ingredient.get("substance") or {}
            while reference := substance.get("referenceSubstance"):
                if reference["id"] == substance["id"]:
                    self._add_failure(
                        "Substance refers to itself as its reference substance",
                        "Substance",
                        "referenceSubstance",
                        data.path_by_id(substance["id"]),
                    )
                substance = reference
        return self._result()
