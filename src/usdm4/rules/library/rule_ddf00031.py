# MANUAL: do not regenerate
#
# Timing type is matched on the CDISC code via
# usdm4.rules.timing.is_fixed_reference, not on a decode string. The
# generated body compared `type["decode"] == "Fixed Reference"`, which never
# matches real data: C201358's preferredTerm is "Fixed Reference Timing Type"
# and the builder writes `decode` from the preferred term.
#
# Effect of the defect: the guard used `!=`, so it was always true and the
# rule ran on the anchor timings it was written to skip, reporting a false
# positive for every Fixed Reference timing.
from usdm4.rules.rule_template import RuleTemplate
from usdm4.rules.timing import is_fixed_reference


ENDS = ("relativeFromScheduledInstanceId", "relativeToScheduledInstanceId")


class RuleDDF00031(RuleTemplate):
    """
    DDF00031: If timing type is not "Fixed Reference" then it must point to two scheduled instances (e.g. the relativeFromScheduledInstance and relativeToScheduledInstance attributes must not be missing and must not be equal to each other).

    Applies to: Timing
    Attributes: relativeFromScheduledInstanceId, relativeToScheduledInstanceId
    """

    def __init__(self):
        super().__init__(
            "DDF00031",
            RuleTemplate.ERROR,
            'If timing type is not "Fixed Reference" then it must point to two scheduled instances (e.g. the relativeFromScheduledInstance and relativeToScheduledInstance attributes must not be missing and must not be equal to each other).',
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("Timing"):
            if is_fixed_reference(item):
                continue
            ends = {name: item.get(name) for name in ENDS}
            missing = [name for name, instance_id in ends.items() if not instance_id]
            if missing:
                problem = f"Missing {' and '.join(missing)}"
            elif len(set(ends.values())) == 1:
                problem = f"{' and '.join(ENDS)} are equal"
            else:
                continue
            self._add_failure(
                problem, "Timing", ", ".join(ENDS), data.path_by_id(item["id"])
            )
        return self._result()
