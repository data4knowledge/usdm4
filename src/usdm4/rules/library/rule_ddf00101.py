# MANUAL: do not regenerate
#
# CORE-001065: a procedure counts only when its intervention is defined in the
# study version and referenced by the study design the procedure is in.
from usdm4.rules.primitives import children, code_of, ids_of
from usdm4.rules.rule_template import RuleTemplate


INTERVENTIONAL_CODE = "C98388"


class RuleDDF00101(RuleTemplate):
    """
    DDF00101: Within a study design, if study type is Interventional then at least one intervention is expected to be referenced from a procedure.

    Applies to: Procedure (within a study design of type Interventional)
    Attributes: studyInterventionId
    """

    def __init__(self):
        super().__init__(
            "DDF00101",
            RuleTemplate.WARNING,
            "Within a study design, if study type is Interventional then at least one intervention is expected to be referenced from a procedure.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            defined = {item["id"] for item in children(version, "studyInterventions")}
            for design in children(version, "studyDesigns"):
                if code_of(design.get("studyType")) != INTERVENTIONAL_CODE:
                    continue
                expected = defined.intersection(ids_of(design, "studyInterventionIds"))
                if not any(
                    procedure.get("studyInterventionId") in expected
                    for activity in children(design, "activities")
                    for procedure in children(activity, "definedProcedures")
                ):
                    self._add_failure(
                        "No procedure references an intervention of this study design",
                        "Procedure",
                        "studyInterventionId",
                        data.path_by_id(design["id"]),
                    )
        return self._result()
