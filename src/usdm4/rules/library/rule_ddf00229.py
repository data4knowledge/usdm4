# The study phase carries the ICH M11 name of a phase in many protocols, such as
# "Phase 1" for the SDTM term "Phase I Trial". It is the same concept, so it is
# reported as a warning, not as an error.
from usdm4.assembler.m11_phase_aliases import M11_TRIAL_PHASE_PTS
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00229(RuleTemplate):
    """
    DDF00229: A study design's study phase must be specified according to the extensible Trial Phase Response (C66737) SDTM codelist (e.g. an entry with a code or decode used from the codelist should be consistent with the full entry in the codelist).

    Applies to: ObservationalStudyDesign, InterventionalStudyDesign
    Attributes: studyPhase
    """

    def __init__(self):
        super().__init__(
            "DDF00229",
            RuleTemplate.ERROR,
            "A study design's study phase must be specified according to the extensible Trial Phase Response (C66737) SDTM codelist (e.g. an entry with a code or decode used from the codelist should be consistent with the full entry in the codelist).",
        )

    def validate(self, config: dict) -> bool:
        self._ct_check(config, "InterventionalStudyDesign", "studyPhase")
        self._ct_check(config, "ObservationalStudyDesign", "studyPhase")
        return self._result()

    def _unknown_name_level(self, value: str, decode: str | None) -> int:
        is_m11_name = decode and decode == M11_TRIAL_PHASE_PTS.get(value)
        return self.WARNING if is_m11_name else self._level
