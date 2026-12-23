from usdm4.rules.primitives import children, study_designs
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00243(RuleTemplate):
    """
    DDF00243: Each StudyArm is expected to have one StudyCell for each StudyEpoch.

    Applies to: StudyArm
    Attributes: id
    """

    def __init__(self):
        super().__init__(
            "DDF00243",
            RuleTemplate.WARNING,
            "Each StudyArm is expected to have one StudyCell for each StudyEpoch.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for design in study_designs(data):
            cells = {
                (cell.get("armId"), cell.get("epochId"))
                for cell in children(design, "studyCells")
            }
            for arm in children(design, "arms"):
                missing = [
                    epoch["id"]
                    for epoch in children(design, "epochs")
                    if (arm["id"], epoch["id"]) not in cells
                ]
                if missing:
                    self._add_failure(
                        f"The arm has no study cell for {missing}",
                        "StudyArm",
                        "id",
                        data.path_by_id(arm["id"]),
                    )
        return self._result()
