from usdm4.rules.primitives import code_of
from usdm4.rules.rule_template import RuleTemplate

OTHER_CODE = "C17649"


class RuleDDF00020(RuleTemplate):
    """
    DDF00020: If the reason for a study amendment is 'Other' then this must be specified (attribute reasonOther must be completed), and vice versa.

    Applies to: StudyAmendmentReason
    Attributes: code, otherReason
    """

    def __init__(self):
        super().__init__(
            "DDF00020",
            RuleTemplate.ERROR,
            "If the reason for a study amendment is 'Other' then this must be specified (attribute reasonOther must be completed), and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("StudyAmendmentReason"):
            is_other = code_of(item.get("code")) == OTHER_CODE
            if is_other != bool(item.get("otherReason")):
                self._add_failure(
                    "The code is 'Other' but otherReason is missing"
                    if is_other
                    else "otherReason is set but the code is not 'Other'",
                    "StudyAmendmentReason",
                    "code, otherReason",
                    data.path_by_id(item["id"]),
                )
        return self._result()
