# MANUAL: do not regenerate
#
# The reference is either a fixed value, with no <usdm:ref> tag in it, or one
# well-formed tag and nothing else (CORE-000833).
from usdm4.rules.usdm_ref import is_mixed, malformed_references
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00137(RuleTemplate):
    """
    DDF00137: References must be a fixed value or a reference to items stored elsewhere in the data model which must be specified in the correct format.

    Applies to: ParameterMap
    Attributes: reference
    """

    def __init__(self):
        super().__init__(
            "DDF00137",
            RuleTemplate.ERROR,
            "References must be a fixed value or a reference to items stored elsewhere in the data model which must be specified in the correct format. They must start with '<usdm:ref', end with either '/>' or '></usdm:ref>', and must contain 'klass=\"klassName\"', 'id=\"idValue\"', and 'attribute=\"attributeName\"/>' in any order (where \"klassName\" and \"attributeName\" contain only letters in upper or lower case).",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("ParameterMap"):
            problems = [
                f"Malformed <usdm:ref>: {reason} — {tag[:80]}"
                for tag, reason in malformed_references(item.get("reference"))
            ]
            if not problems and is_mixed(item.get("reference")):
                problems = ["Reference holds other text beside the <usdm:ref> tag"]
            for problem in problems:
                self._add_failure(
                    problem, "ParameterMap", "reference", data.path_by_id(item["id"])
                )
        return self._result()
