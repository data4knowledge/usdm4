# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00252(RuleTemplate):
    """
    DDF00252: A study element must only reference study interventions that are referenced by the same study design as the study element.

    Applies to: StudyElement
    Attributes: studyInterventionIds
    """

    def __init__(self):
        super().__init__(
            "DDF00252",
            RuleTemplate.ERROR,
            "A study element must only reference study interventions that are referenced by the same study design as the study element.",
        )

    def validate(self, config: dict) -> bool:
        return self._design_intervention_check(
            config, "StudyElement", "studyInterventionIds"
        )
