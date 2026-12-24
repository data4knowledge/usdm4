# For each EligibilityCriterion: if its id is referenced by ANY
# StudyDesignPopulation.criterionIds AND ANY StudyCohort.criterionIds,
# that's a failure. The rule scope lists population/cohort classes but
# the failure is reported against the offending criterion.
from usdm4.rules.primitives import ids_of
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00250(RuleTemplate):
    """
    DDF00250: An eligibility criterion must be referenced by either a study design population or cohorts, not both.

    Applies to: EligibilityCriterion (referenced from StudyDesignPopulation, StudyCohort)
    Attributes: criterionIds
    """

    def __init__(self):
        super().__init__(
            "DDF00250",
            RuleTemplate.ERROR,
            "An eligibility criterion must be referenced by either a study design population or cohorts, not both.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        population_ids, cohort_ids = (
            {
                criterion_id
                for instance in data.instances_by_klass(klass)
                for criterion_id in ids_of(instance, "criterionIds")
            }
            for klass in ("StudyDesignPopulation", "StudyCohort")
        )
        dual_ids = population_ids & cohort_ids
        for criterion in data.instances_by_klass("EligibilityCriterion"):
            if criterion["id"] in dual_ids:
                self._add_failure(
                    "EligibilityCriterion is referenced by both a StudyDesignPopulation and a StudyCohort",
                    "EligibilityCriterion",
                    "criterionIds",
                    data.path_by_id(criterion["id"]),
                )
        return self._result()
