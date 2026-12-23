# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00156(RuleTemplate):
    """
    DDF00156: Within an encounter, if more environmental settings are defined, they must be distinct.

    Applies to: Encounter
    Attributes: environmentalSettings
    """

    def __init__(self):
        super().__init__(
            "DDF00156",
            RuleTemplate.ERROR,
            "Within an encounter, if more environmental settings are defined, they must be distinct.",
        )

    def validate(self, config: dict) -> bool:
        return self._distinct_codes_check(config, "Encounter", "environmentalSettings")
