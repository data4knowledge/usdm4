# MANUAL: do not regenerate
#
# Only section numbers that are displayed are compared, as in CORE-001041. The
# rule text does not mention that condition.
from usdm4.rules.primitives import children, duplicates_by
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00245(RuleTemplate):
    """
    DDF00245: Within a document version, the specified section numbers for narrative content must be unique.

    Applies to: NarrativeContent (within each StudyDefinitionDocumentVersion)
    Attributes: sectionNumber, displaySectionNumber
    """

    def __init__(self):
        super().__init__(
            "DDF00245",
            RuleTemplate.ERROR,
            "Within a document version, the specified section numbers for narrative content must be unique.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyDefinitionDocumentVersion"):
            for item in duplicates_by(
                [
                    entry
                    for entry in children(version, "contents")
                    if entry.get("displaySectionNumber") is True
                ],
                lambda entry: entry.get("sectionNumber"),
            ):
                self._add_failure(
                    f"Section number {item['sectionNumber']!r} is not unique within the document version",
                    "NarrativeContent",
                    "sectionNumber",
                    data.path_by_id(item["id"]),
                )
        return self._result()
