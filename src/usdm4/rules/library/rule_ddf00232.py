from usdm4.rules.primitives import code_of, study_designs
from usdm4.rules.rule_template import RuleTemplate

OBSERVATIONAL_TYPES = ["C16084", "C129000"]
NOT_APPLICABLE = "C48660"


class RuleDDF00232(RuleTemplate):
    """
    DDF00232: An observational study (including patient registries) is expected to have a study phase decode value of "NOT APPLICABLE".

    Applies to: Any study design with an observational study type
    Attributes: studyPhase
    """

    def __init__(self):
        super().__init__(
            "DDF00232",
            RuleTemplate.WARNING,
            'An observational study (including patient registries) is expected to have a study phase decode value of "NOT APPLICABLE".',
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            phase = code_of((design.get("studyPhase") or {}).get("standardCode"))
            if (
                code_of(design.get("studyType")) in OBSERVATIONAL_TYPES
                and phase
                and phase != NOT_APPLICABLE
            ):
                self._add_failure(
                    f"The study phase of an observational study is {phase}, not {NOT_APPLICABLE}",
                    design["instanceType"],
                    "studyPhase",
                    data.path_by_id(design["id"]),
                )
        return self._result()
