from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00177(RuleTemplate):
    """
    DDF00177: If an administration's dose is specified then a corresponding route is expected and vice versa.

    Applies to: Administration
    Attributes: dose, route
    """

    def __init__(self):
        super().__init__(
            "DDF00177",
            RuleTemplate.WARNING,
            "If an administration's dose is specified then a corresponding route is expected and vice versa.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for item in data.instances_by_klass("Administration"):
            has_dose = bool(item.get("dose"))
            if has_dose != bool(item.get("route")):
                self._add_failure(
                    "dose is set but route is missing"
                    if has_dose
                    else "route is set but dose is missing",
                    "Administration",
                    "dose, route",
                    data.path_by_id(item["id"]),
                )
        return self._result()
