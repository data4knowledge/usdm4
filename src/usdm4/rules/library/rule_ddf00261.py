from usdm4.rules.primitives import code_of
from usdm4.rules.rule_template import RuleTemplate

GLOBAL_CODE = "C68846"


class RuleDDF00261(RuleTemplate):
    """
    DDF00261: If a geographic scope type is global then no code is expected to specify the specific area within scope while if it is not global then a code is expected to specify the specific area within scope.

    Applies to: GeographicScope
    Attributes: code
    """

    def __init__(self):
        super().__init__(
            "DDF00261",
            RuleTemplate.WARNING,
            "If a geographic scope type is global then no code is expected to specify the specific area within scope while if it is not global then a code is expected to specify the specific area within scope.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("GeographicScope"):
            is_global = code_of(item.get("type")) == GLOBAL_CODE
            if is_global == bool(item.get("code")):
                self._add_failure(
                    "The type is Global but there is a code"
                    if is_global
                    else "The type is not Global but there is no code",
                    "GeographicScope",
                    "type, code",
                    data.path_by_id(item["id"]),
                )
        return self._result()
