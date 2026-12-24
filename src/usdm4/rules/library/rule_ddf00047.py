# StudyCell.elementIds must resolve to StudyElement instances that live
# under the same StudyDesign as the StudyCell.
from usdm4.rules.rule_template import RuleTemplate


STUDY_DESIGN_KLASSES = [
    "StudyDesign",
    "InterventionalStudyDesign",
    "ObservationalStudyDesign",
]


class RuleDDF00047(RuleTemplate):
    """
    DDF00047: A study cell must only reference elements that are defined within the same study design as the study cell.

    Applies to: StudyCell
    Attributes: elementIds
    """

    def __init__(self):
        super().__init__(
            "DDF00047",
            RuleTemplate.ERROR,
            "A study cell must only reference elements that are defined within the same study design as the study cell.",
        )

    def validate(self, config: dict) -> bool:
        return self._not_in_other_scope_check(
            config, "StudyCell", ["elementIds"], STUDY_DESIGN_KLASSES
        )
