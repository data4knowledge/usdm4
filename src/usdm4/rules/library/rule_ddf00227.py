# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00227(RuleTemplate):
    """
    DDF00227: An interventional study must be specified using the InterventionalStudyDesign class.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: studyType
    """

    def __init__(self):
        super().__init__(
            "DDF00227",
            RuleTemplate.ERROR,
            "An interventional study must be specified using the InterventionalStudyDesign class.",
        )

    def validate(self, config: dict) -> bool:
        return self._design_klass_check(config, ["C98388"], "InterventionalStudyDesign")
