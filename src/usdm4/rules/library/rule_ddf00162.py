# MANUAL: do not regenerate
from usdm4.rules.usdm_ref import malformed_references
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00162(RuleTemplate):
    """
    DDF00162: When included in text, references to items stored elsewhere in the data model must be specified in the correct format.

    Applies to: NarrativeContentItem
    Attributes: text
    """

    def __init__(self):
        super().__init__(
            "DDF00162",
            RuleTemplate.ERROR,
            "When included in text, references to items stored elsewhere in the data model must be specified in the correct format. They must start with '<usdm:ref', end with either '/>' or '></usdm:ref>', and must contain 'klass=\"KlassName\"',  'id=\"idValue\"', and 'attribute=\"attributeName\"/>' in any order (where \"KlassName\" and \"attributeName\" contain only letters in upper or lower case).",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("NarrativeContentItem"):
            for tag, reason in malformed_references(item.get("text")):
                self._add_failure(
                    f"Malformed <usdm:ref>: {reason} — {tag[:80]}",
                    "NarrativeContentItem",
                    "text",
                    data.path_by_id(item["id"]),
                )
        return self._result()
