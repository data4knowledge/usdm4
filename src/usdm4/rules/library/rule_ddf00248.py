# Uniqueness within scope: an EligibilityCriterionItem (referenced by
# EligibilityCriterion.criterionItemId) must not be used more than once
# within the same study design. CORE JSONata groups by
# (studyDesign.id, criterionItemId).
from usdm4.rules.primitives import children, study_designs
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00248(RuleTemplate):
    """
    DDF00248: An eligibility criterion item must not be used more than once within a study design.

    Applies to: EligibilityCriterion
    Attributes: criterionItem
    """

    def __init__(self):
        super().__init__(
            "DDF00248",
            RuleTemplate.ERROR,
            "An eligibility criterion item must not be used more than once within a study design.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            seen: set = set()
            for criterion in children(design, "eligibilityCriteria"):
                item_id = criterion.get("criterionItemId")
                if item_id and item_id in seen:
                    self._add_failure(
                        f"EligibilityCriterionItem {item_id!r} is referenced by more than one EligibilityCriterion in this study design",
                        "EligibilityCriterion",
                        "criterionItemId",
                        data.path_by_id(criterion["id"]),
                    )
                seen.add(item_id)
        return self._result()
