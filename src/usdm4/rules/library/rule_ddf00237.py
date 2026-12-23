from usdm4.rules.rule_template import RuleTemplate


AGE_UNIT = "C66781"
KLASSES = ["StudyDesignPopulation", "StudyCohort"]


def _quantities(age: dict) -> list[dict]:
    """The quantities of a planned age, which is a Quantity or a Range."""
    ends = [age.get("minValue"), age.get("maxValue")]
    return [quantity for quantity in [age, *ends] if isinstance(quantity, dict)]


class RuleDDF00237(RuleTemplate):
    """
    DDF00237: The unit of a planned age is expected to be specified using terms from the Age Unit (C66781) SDTM codelist.

    Applies to: StudyDesignPopulation, StudyCohort
    Attributes: plannedAge (nested unit)
    """

    def __init__(self):
        super().__init__(
            "DDF00237",
            RuleTemplate.ERROR,
            "The unit of a planned age is expected to be specified using terms from the Age Unit (C66781) SDTM codelist.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        age_units = config["ct"].required_codelist(AGE_UNIT)
        for klass in KLASSES:
            for instance in data.instances_by_klass(klass):
                for quantity in _quantities(instance.get("plannedAge") or {}):
                    self._codes_check(
                        config, instance, "plannedAge", quantity.get("unit"), age_units
                    )
        return self._result()
