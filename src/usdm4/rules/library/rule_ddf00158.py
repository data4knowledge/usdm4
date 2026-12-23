# MANUAL: do not regenerate
from usdm4.rules.primitives import STUDY_DESIGN_KLASSES, children, ids_of
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00158(RuleTemplate):
    """
    DDF00158: Each defined eligibility criterion must be used by at least one study population or cohort within the same study design.

    Applies to: EligibilityCriterion (within each study design)
    Attributes: criterionIds
    """

    def __init__(self):
        super().__init__(
            "DDF00158",
            RuleTemplate.ERROR,
            "Each defined eligibility criterion must be used by at least one study population or cohort within the same study design.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for klass in STUDY_DESIGN_KLASSES:
            for design in data.instances_by_klass(klass):
                population = design.get("population") or {}
                used = {
                    criterion_id
                    for group in [population, *children(population, "cohorts")]
                    for criterion_id in ids_of(group, "criterionIds")
                }
                for criterion in children(design, "eligibilityCriteria"):
                    if criterion["id"] not in used:
                        self._add_failure(
                            "Eligibility criterion is not used by the study population or a cohort",
                            "EligibilityCriterion",
                            "id",
                            data.path_by_id(criterion["id"]),
                        )
        return self._result()
