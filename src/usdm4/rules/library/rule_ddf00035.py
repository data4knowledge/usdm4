from collections import defaultdict

from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00035(RuleTemplate):
    """
    DDF00035: Within a code system and corresponding version, a one-to-one relationship between code and decode is expected.

    Applies to: Code
    Attributes: code, decode
    """

    def __init__(self):
        super().__init__(
            "DDF00035",
            RuleTemplate.WARNING,
            "Within a code system and corresponding version, a one-to-one relationship between code and decode is expected.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        codes = data.instances_by_klass("Code")
        decodes_of_code = defaultdict(set)
        codes_of_decode = defaultdict(set)
        for code in codes:
            system = (code.get("codeSystem"), code.get("codeSystemVersion"))
            decodes_of_code[system, code.get("code")].add(code.get("decode"))
            codes_of_decode[system, code.get("decode")].add(code.get("code"))
        for code in codes:
            system = (code.get("codeSystem"), code.get("codeSystemVersion"))
            decodes = decodes_of_code[system, code.get("code")]
            values = codes_of_decode[system, code.get("decode")]
            if len(decodes) > 1 or len(values) > 1:
                self._add_failure(
                    f"Code {code.get('code')!r} and decode {code.get('decode')!r} are not one-to-one within {system[0]} version {system[1]}",
                    "Code",
                    "code, decode",
                    data.path_by_id(code["id"]),
                )
        return self._result()
