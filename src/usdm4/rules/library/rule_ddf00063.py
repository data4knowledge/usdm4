# Per CORE conditions: for each AliasCode, if any alias in
# standardCodeAliases shares codeSystem + codeSystemVersion
# (case-insensitive) with the standardCode AND shares either code or
# decode (also case-insensitive), that's a failure.
from usdm4.rules.primitives import children
from usdm4.rules.rule_template import RuleTemplate


def _lower_case(code: dict) -> dict:
    """The attributes of a Code that identify it, in lower case."""
    names = ("codeSystem", "codeSystemVersion", "code", "decode")
    return {name: (code.get(name) or "").lower() for name in names}


def _same_code(first: dict, second: dict) -> bool:
    """True when the two are in the same version of the same code system and have
    the same code or the same decode."""
    return all(
        first[name] == second[name] for name in ("codeSystem", "codeSystemVersion")
    ) and any(
        first[name] and first[name] == second[name] for name in ("code", "decode")
    )


class RuleDDF00063(RuleTemplate):
    """
    DDF00063: A standard code alias is not expected to be equal to the standard code (e.g. no equal code or decode for the same coding system version is expected).

    Applies to: AliasCode
    Attributes: standardCodeAliases
    """

    def __init__(self):
        super().__init__(
            "DDF00063",
            RuleTemplate.WARNING,
            "A standard code alias is not expected to be equal to the standard code (e.g. no equal code or decode for the same coding system version is expected).",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for alias_code in data.instances_by_klass("AliasCode"):
            standard = _lower_case(alias_code["standardCode"])
            if any(
                _same_code(standard, _lower_case(alias))
                for alias in children(alias_code, "standardCodeAliases")
            ):
                self._add_failure(
                    "AliasCode has a standardCodeAlias equal to the standardCode (same code or decode within the same coding system/version)",
                    "AliasCode",
                    "standardCodeAliases",
                    data.path_by_id(alias_code["id"]),
                )
        return self._result()
