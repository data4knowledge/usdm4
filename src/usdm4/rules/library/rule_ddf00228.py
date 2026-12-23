# MANUAL: do not regenerate
#
# C16084 is Observational and C129000 is Patient Registry.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00228(RuleTemplate):
    """
    DDF00228: An observational study (including patient registries) must be specified using the ObservationalStudyDesign class.

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: studyType
    """

    def __init__(self):
        super().__init__(
            "DDF00228",
            RuleTemplate.ERROR,
            "An observational study (including patient registries) must be specified using the ObservationalStudyDesign class.",
        )

    def validate(self, config: dict) -> bool:
        return self._design_klass_check(
            config, ["C16084", "C129000"], "ObservationalStudyDesign"
        )
