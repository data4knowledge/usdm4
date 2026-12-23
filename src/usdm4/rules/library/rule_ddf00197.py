# MANUAL: do not regenerate
from usdm4.rules.primitives import STUDY_DESIGN_KLASSES
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00197(RuleTemplate):
    """
    DDF00197: A study definition document version must not be referenced more than once by the same study design.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: documentVersionIds
    """

    def __init__(self):
        super().__init__(
            "DDF00197",
            RuleTemplate.WARNING,
            "A study definition document version must not be referenced more than once by the same study design.",
        )

    def validate(self, config: dict) -> bool:
        for klass in STUDY_DESIGN_KLASSES:
            self._distinct_ids_check(config, klass, "documentVersionIds")
        return self._result()
