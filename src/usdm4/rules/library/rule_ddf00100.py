# MANUAL: do not regenerate
from usdm4.rules.primitives import children, code_of, duplicate_values
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00100(RuleTemplate):
    """
    DDF00100: Within a study version, there must be no more than one title of each type.

    Applies to: StudyVersion
    Attributes: titles
    """

    def __init__(self):
        super().__init__(
            "DDF00100",
            RuleTemplate.ERROR,
            "Within a study version, there must be no more than one title of each type.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            types = [
                code_of(title.get("type")) for title in children(version, "titles")
            ]
            for repeated in duplicate_values(filter(None, types)):
                self._add_failure(
                    f"More than one title of type {repeated!r}",
                    "StudyVersion",
                    "titles",
                    data.path_by_id(version["id"]),
                )
        return self._result()
