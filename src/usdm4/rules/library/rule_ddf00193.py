# For each StudyDesign whose blindingSchema is neither Open Label
# (C49659) nor Double Blind (C15228), at least one applicable
# StudyRole (i.e. a role with the SV id or the SD id in its
# appliesToIds) must have masking.isMasked == True.
# DDF00191 and DDF00192 cover the open-label and double-blind cases.
from usdm4.rules.primitives import blinding_code, children, masked_roles
from usdm4.rules.rule_template import RuleTemplate


OPEN_LABEL_CODE = "C49659"
DOUBLE_BLIND_CODE = "C15228"


class RuleDDF00193(RuleTemplate):
    """
    DDF00193: A masking is expected to be defined for at least one study role in a study design with a blinding schema that is not open label or double blind.

    Applies to: StudyRole (scoped to StudyDesigns with non-open-label / non-double-blind blinding)
    Attributes: masking
    """

    def __init__(self):
        super().__init__(
            "DDF00193",
            RuleTemplate.WARNING,
            "A masking is expected to be defined for at least one study role in a study design with a blinding schema that is not open label or double blind.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            for design in children(version, "studyDesigns"):
                code = blinding_code(design)
                if code in (None, OPEN_LABEL_CODE, DOUBLE_BLIND_CODE):
                    continue
                if not masked_roles(version, [design]):
                    self._add_failure(
                        f"StudyDesign with blinding schema {code} has no applicable StudyRole with masking",
                        "StudyRole",
                        "masking",
                        data.path_by_id(design["id"]),
                    )
        return self._result()
