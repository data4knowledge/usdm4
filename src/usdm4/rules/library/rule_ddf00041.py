# Cardinality rule: within each StudyDesign, at least one Endpoint across
# all objectives must have level.code = C94496 (Primary Endpoint — same
# C-code family used by rule_ddf00084 for Primary Objective, and matching
# CORE-001036's JSONata `$count(objectives.endpoints[level.code="C94496"])`).
# Previous implementation only checked that every Endpoint had *some* level
# set, not that any were Primary.
from usdm4.rules.primitives import children, code_of, study_designs
from usdm4.rules.rule_template import RuleTemplate


PRIMARY_ENDPOINT_CODE = "C94496"


class RuleDDF00041(RuleTemplate):
    """
    DDF00041: Within a study design, there must be at least one endpoint with level primary.

    Applies to: Endpoint
    Attributes: level
    """

    def __init__(self):
        super().__init__(
            "DDF00041",
            RuleTemplate.ERROR,
            "Within a study design, there must be at least one endpoint with level primary.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            levels = [
                code_of(endpoint.get("level"))
                for objective in children(design, "objectives")
                for endpoint in children(objective, "endpoints")
            ]
            if PRIMARY_ENDPOINT_CODE not in levels:
                self._add_failure(
                    "Expected at least one Primary Endpoint in study design, found 0",
                    design["instanceType"],
                    "objectives.endpoints.level",
                    data.path_by_id(design["id"]),
                )
        return self._result()
