# For each StudyVersion, find StudyDesigns with open-label blinding
# schema (AliasCode.standardCode.code == C49659). For each such
# StudyDesign, walk the StudyVersion's roles; any role whose
# appliesToIds includes the SV id OR the StudyDesign id AND that has
# masking.isMasked == True is a failure.
from usdm4.rules.primitives import blinding_code, children, masked_roles
from usdm4.rules.rule_template import RuleTemplate


OPEN_LABEL_CODE = "C49659"


class RuleDDF00191(RuleTemplate):
    """
    DDF00191: A masking is not expected to be defined for any study role in a study design with an open label blinding schema.

    Applies to: StudyRole
    Attributes: masking
    """

    def __init__(self):
        super().__init__(
            "DDF00191",
            RuleTemplate.WARNING,
            "A masking is not expected to be defined for any study role in a study design with an open label blinding schema.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            open_label = [
                design
                for design in children(version, "studyDesigns")
                if blinding_code(design) == OPEN_LABEL_CODE
            ]
            for role in masked_roles(version, open_label) if open_label else []:
                self._add_failure(
                    "StudyRole has masking but applies to an open-label StudyDesign",
                    "StudyRole",
                    "masking",
                    data.path_by_id(role["id"]),
                )
        return self._result()
