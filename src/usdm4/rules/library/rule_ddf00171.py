# MANUAL: do not regenerate
#
# Compared without regard to case, as in CORE-001067.
from usdm4.rules.primitives import children, duplicates_by
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00171(RuleTemplate):
    """
    DDF00171: The expanded text for all abbreviations defined for a study version are expected to be unique.

    Applies to: Abbreviation
    Attributes: expandedText
    """

    def __init__(self):
        super().__init__(
            "DDF00171",
            RuleTemplate.WARNING,
            "The expanded text for all abbreviations defined for a study version are expected to be unique.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            for item in duplicates_by(
                children(version, "abbreviations"),
                lambda abbreviation: (abbreviation.get("expandedText") or "").lower(),
            ):
                self._add_failure(
                    f"Expanded text {item['expandedText']!r} is used more than once",
                    "Abbreviation",
                    "expandedText",
                    data.path_by_id(item["id"]),
                )
        return self._result()
