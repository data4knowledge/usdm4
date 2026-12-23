from usdm4.rules.rule_template import RuleTemplate


WINDOW = ["windowLabel", "windowLower", "windowUpper"]


class RuleDDF00006(RuleTemplate):
    """
    DDF00006: Timing windows must be fully defined, if one of the window attributes (i.e., window label, window lower, and window upper) is defined then all must be specified.

    Applies to: Timing
    Attributes: windowLabel, windowLower, windowUpper
    """

    def __init__(self):
        super().__init__(
            "DDF00006",
            RuleTemplate.ERROR,
            "Timing windows must be fully defined, if one of the window attributes (i.e., window label, window lower, and window upper) is defined then all must be specified.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for timing in data.instances_by_klass("Timing"):
            missing = [name for name in WINDOW if not timing.get(name)]
            if missing and len(missing) < len(WINDOW):
                self._add_failure(
                    f"The timing window is partly defined, {missing} missing",
                    "Timing",
                    ", ".join(WINDOW),
                    data.path_by_id(timing["id"]),
                )
        return self._result()
