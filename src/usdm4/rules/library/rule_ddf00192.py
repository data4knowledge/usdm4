# For each double-blind StudyDesign (blindingSchema.standardCode.code
# == C15228), count applicable StudyRoles whose masking.isMasked is
# True. Applicable = appliesToIds contains either the StudyVersion id
# or the StudyDesign id. Fail the design (not the roles) when count < 2.
from usdm4.rules.primitives import blinding_code, children, masked_roles
from usdm4.rules.rule_template import RuleTemplate


DOUBLE_BLIND_CODE = "C15228"


class RuleDDF00192(RuleTemplate):
    """
    DDF00192: A masking is expected to be defined for at least two study roles in a study design with a double blind blinding schema.

    Applies to: StudyRole (but failure reported on the StudyDesign)
    Attributes: masking
    """

    def __init__(self):
        super().__init__(
            "DDF00192",
            RuleTemplate.WARNING,
            "A masking is expected to be defined for at least two study roles in a study design with a double blind blinding schema.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            for design in children(version, "studyDesigns"):
                masked_count = len(masked_roles(version, [design]))
                if blinding_code(design) == DOUBLE_BLIND_CODE and masked_count < 2:
                    self._add_failure(
                        f"Double-blind StudyDesign has {masked_count} masked applicable StudyRoles (expected at least 2)",
                        "StudyRole",
                        "masking",
                        data.path_by_id(design["id"]),
                    )
        return self._result()
