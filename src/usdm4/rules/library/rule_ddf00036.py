# MANUAL: do not regenerate
#
# Both the timing type and "Start to Start" are matched on the CDISC code, not on
# a decode string, which follows the preferred term (see usdm4.rules.timing).
from usdm4.rules.primitives import code_of
from usdm4.rules.rule_template import RuleTemplate
from usdm4.rules.timing import is_fixed_reference


START_TO_START_CODE = "C201355"


class RuleDDF00036(RuleTemplate):
    """
    DDF00036: If timing type is "Fixed Reference" then the corresponding attribute relativeToFrom must be filled with "Start to Start".

    Applies to: Timing
    Attributes: relativeToFrom
    """

    def __init__(self):
        super().__init__(
            "DDF00036",
            RuleTemplate.ERROR,
            'If timing type is "Fixed Reference" then the corresponding attribute relativeToFrom must be filled with "Start to Start".',
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("Timing"):
            if (
                is_fixed_reference(item)
                and code_of(item.get("relativeToFrom")) != START_TO_START_CODE
            ):
                self._add_failure(
                    "Invalid relativeToFrom",
                    "Timing",
                    "relativeToFrom",
                    data.path_by_id(item["id"]),
                )
        return self._result()
