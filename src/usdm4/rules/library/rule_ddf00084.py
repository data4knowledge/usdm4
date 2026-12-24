# Cardinality rule: exactly one Primary Objective per StudyDesign. No CORE
# JSONata was provided (the rule isn't in the CORE JSON for v4) — rule text
# is unambiguous. "Primary Objective" is the objective-level code C85826
# ("Trial Primary Objective"), per the Objective Level Value Set (C188725)
# and rule_ddf00096 (which requires a primary endpoint's parent objective to
# be C85826). NOTE: C94496 is the primary *endpoint* code — using it here was
# a bug (it contradicted rule_ddf00096 and could never be satisfied).
from usdm4.rules.primitives import children, code_of, study_designs
from usdm4.rules.rule_template import RuleTemplate


PRIMARY_OBJECTIVE_CODE = "C85826"


class RuleDDF00084(RuleTemplate):
    """
    DDF00084: Within a study design there must be exactly one objective with level 'Primary Objective'.

    Applies to: Objective
    Attributes: level
    """

    def __init__(self):
        super().__init__(
            "DDF00084",
            RuleTemplate.ERROR,
            "Within a study design there must be exactly one objective with level 'Primary Objective'.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            count = sum(
                code_of(objective.get("level")) == PRIMARY_OBJECTIVE_CODE
                for objective in children(design, "objectives")
            )
            if count != 1:
                self._add_failure(
                    f"Expected exactly one Primary Objective in study design, found {count}",
                    design["instanceType"],
                    "objectives",
                    data.path_by_id(design["id"]),
                )
        return self._result()
