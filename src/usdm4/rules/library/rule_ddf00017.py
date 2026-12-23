from usdm4.ct.cdisc.releases import CDISC
from usdm4.rules.rule_template import RuleTemplate


def _is_percent(unit: dict) -> bool:
    code = unit.get("standardCode") or {}
    return (code.get("codeSystem"), code.get("code"), code.get("decode")) == (
        CDISC,
        "C25613",
        "%",
    )


class RuleDDF00017(RuleTemplate):
    """
    DDF00017: Within subject enrollment, the quantity must be a number or a percentage (i.e. the unit must be empty or %).

    Applies to: SubjectEnrollment
    Attributes: quantity
    """

    def __init__(self):
        super().__init__(
            "DDF00017",
            RuleTemplate.ERROR,
            "Within subject enrollment, the quantity must be a number or a percentage (i.e. the unit must be empty or %).",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for enrollment in data.instances_by_klass("SubjectEnrollment"):
            unit = (enrollment.get("quantity") or {}).get("unit")
            if unit and not _is_percent(unit):
                self._add_failure(
                    "The unit of the enrolled quantity is neither empty nor %",
                    "SubjectEnrollment",
                    "quantity",
                    data.path_by_id(enrollment["id"]),
                )
        return self._result()
