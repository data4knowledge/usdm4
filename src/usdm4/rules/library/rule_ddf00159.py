# An EligibilityCriterion must not be referenced by both a study design
# population AND any cohort of the same study design population. CORE JSONata:
#   $s.eligibilityCriteria[id in $s.population.criterionIds and
#                          id in $s.population.cohorts.criterionIds]
from usdm4.rules.primitives import children, ids_of, study_designs
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00159(RuleTemplate):
    """
    DDF00159: An eligibility criterion must not be referenced by both a study design population and any of the cohorts of the same study design population.

    Applies to: ObservationalStudyDesign
    Attributes: criteria
    """

    def __init__(self):
        super().__init__(
            "DDF00159",
            RuleTemplate.ERROR,
            "An eligibility criterion must not be referenced by both a study design population and any of the cohorts of the same study design population.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            population = design.get("population") or {}
            cohort_ids = {
                criterion_id
                for cohort in children(population, "cohorts")
                for criterion_id in ids_of(cohort, "criterionIds")
            }
            both = cohort_ids.intersection(ids_of(population, "criterionIds"))
            for criterion in children(design, "eligibilityCriteria"):
                if criterion["id"] in both:
                    self._add_failure(
                        "EligibilityCriterion is referenced by both the study design population and a cohort",
                        "EligibilityCriterion",
                        "id",
                        data.path_by_id(criterion["id"]),
                    )
        return self._result()
