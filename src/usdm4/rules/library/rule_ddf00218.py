# MANUAL: do not regenerate
from usdm4.rules.primitives import STUDY_DESIGN_KLASSES
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00218(RuleTemplate):
    """
    DDF00218: A study design's characteristics must be specified according to the extensible study design characteristics (C207416) DDF codelist (e.g. an entry with a code or decode used from the codelist should be consistent with the full entry in the codelist).

    Applies to: InterventionalStudyDesign, ObservationalStudyDesign
    Attributes: characteristics
    """

    def __init__(self):
        super().__init__(
            "DDF00218",
            RuleTemplate.ERROR,
            "A study design's characteristics must be specified according to the extensible study design characteristics (C207416) DDF codelist (e.g. an entry with a code or decode used from the codelist should be consistent with the full entry in the codelist).",
        )

    def validate(self, config: dict) -> bool:
        for klass in STUDY_DESIGN_KLASSES:
            self._ct_check(config, klass, "characteristics")
        return self._result()
