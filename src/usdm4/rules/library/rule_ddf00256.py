# Per-amendment check: for each StudyAmendment, no secondaryReasons entry
# may share its Code.code with the primaryReason's Code.code. The rule's
# scope class is StudyAmendmentReason but the comparison needs the
# containing StudyAmendment — we iterate amendments and report against
# the offending secondary reason.
from usdm4.rules.primitives import children, code_of
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00256(RuleTemplate):
    """
    DDF00256: The same reason is not expected to be given as a primary and secondary reason.

    Applies to: StudyAmendmentReason
    Attributes: code
    """

    def __init__(self):
        super().__init__(
            "DDF00256",
            RuleTemplate.WARNING,
            "The same reason is not expected to be given as a primary and secondary reason.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for amendment in data.instances_by_klass("StudyAmendment"):
            primary = amendment.get("primaryReason") or {}
            primary_code = code_of(primary.get("code"))
            for secondary in children(amendment, "secondaryReasons"):
                if primary_code and code_of(secondary.get("code")) == primary_code:
                    self._add_failure(
                        "StudyAmendmentReason given as a secondary reason has the same code as the primary reason",
                        "StudyAmendmentReason",
                        "code",
                        data.path_by_id(secondary["id"]),
                    )
        return self._result()
