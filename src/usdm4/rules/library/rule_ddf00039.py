from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00039(RuleTemplate):
    """
    DDF00039: If the duration will vary, a quantity is not expected for the duration and vice versa.

    Applies to: Duration
    Attributes: quantity
    """

    def __init__(self):
        super().__init__(
            "DDF00039",
            RuleTemplate.WARNING,
            "If the duration will vary, a quantity is not expected for the duration and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("Duration"):
            will_vary = item.get("durationWillVary") is True
            has_quantity = bool(item.get("quantity"))
            if will_vary == has_quantity:
                self._add_failure(
                    "The duration will vary but a quantity is given"
                    if will_vary
                    else "The duration will not vary but no quantity is given",
                    "Duration",
                    "durationWillVary, quantity",
                    data.path_by_id(item["id"]),
                )
        return self._result()
