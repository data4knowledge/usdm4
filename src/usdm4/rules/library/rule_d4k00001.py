from usdm4.__info__ import __model_version__ as model_version
from usdm4.rules.rule_template import RuleTemplate


class RuleD4K00001(RuleTemplate):
    """
    D4K00001: The version in the wrapper should be set to 4.0.0

    A d4k rule, CDISC has none for this.

    Applies to: Wrapper
    Attributes: usdmVersion
    """

    def __init__(self):
        super().__init__(
            "D4K00001",
            RuleTemplate.ERROR,
            "The version in the wrapper should be set to 4.0.0",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        wrappers = data.instances_by_klass("Wrapper")
        if [wrapper.get("usdmVersion") for wrapper in wrappers] != [model_version]:
            self._add_failure(
                f"Invalid version detected, not set to {model_version}",
                "Wrapper",
                "usdmVersion",
                data.path_by_id("$root"),
            )
        return self._result()
