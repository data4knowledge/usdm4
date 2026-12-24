# Id values must not contain spaces. Applies to every instance.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00260(RuleTemplate):
    """
    DDF00260: Id values are expected not to have spaces in their string values.

    Applies to: All
    Attributes: id
    """

    def __init__(self):
        super().__init__(
            "DDF00260",
            RuleTemplate.WARNING,
            "Id values are expected not to have spaces in their string values.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.all_instances():
            if " " in (item["id"] or ""):
                self._add_failure(
                    f"id value {item['id']!r} contains a space",
                    item["instanceType"],
                    "id",
                    data.path_of(item),
                )
        return self._result()
