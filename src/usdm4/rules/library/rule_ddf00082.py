from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00082(RuleTemplate):
    """
    DDF00082: Data types of attributes (string, number, boolean) must conform with the USDM schema based on the API specification.

    Applies to: All
    Attributes: All
    """

    def __init__(self):
        super().__init__(
            "DDF00082",
            RuleTemplate.ERROR,
            "Data types of attributes (string, number, boolean) must conform with the USDM schema based on the API specification.",
        )

    def validate(self, config: dict) -> bool:
        return self._schema_check(config, {"type"})
