# MANUAL: do not regenerate
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00240(RuleTemplate):
    """
    DDF00240: A procedure must only reference a study intervention that is referenced by the same study design as the activity within which the procedure is defined.

    Applies to: Procedure
    Attributes: studyInterventionId
    """

    def __init__(self):
        super().__init__(
            "DDF00240",
            RuleTemplate.ERROR,
            "A procedure must only reference a study intervention that is referenced by the same study design as the activity within which the procedure is defined.",
        )

    def validate(self, config: dict) -> bool:
        return self._design_intervention_check(
            config, "Procedure", "studyInterventionId"
        )
