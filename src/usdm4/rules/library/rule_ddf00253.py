# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00253(RuleTemplate):
    """
    DDF00253: A reference substance must not have a reference substance.

    Applies to: Substance
    Attributes: referenceSubstance
    """

    def __init__(self):
        super().__init__(
            "DDF00253",
            RuleTemplate.ERROR,
            "A reference substance must not have a reference substance.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for substance in data.instances_by_klass("Substance"):
            reference = substance.get("referenceSubstance")
            if reference and reference.get("referenceSubstance"):
                self._add_failure(
                    "Reference substance itself has a reference substance",
                    "Substance",
                    "referenceSubstance",
                    data.path_by_id(reference["id"]),
                )
        return self._result()
