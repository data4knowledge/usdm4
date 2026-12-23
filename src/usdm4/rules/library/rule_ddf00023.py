from usdm4.rules.rule_template import RuleTemplate


KLASSES = [
    "Activity",
    "EligibilityCriterion",
    "Encounter",
    "NarrativeContent",
    "StudyEpoch",
]
OPPOSITE = {"previousId": "nextId", "nextId": "previousId"}


class RuleDDF00023(RuleTemplate):
    """
    DDF00023: To ensure consistent ordering, when both previous and next attributes are available within an entity the previous id value must match the next id value of the referred instance.

    Applies to: Activity, EligibilityCriterion, Encounter, NarrativeContent, StudyEpoch
    Attributes: previousId, nextId
    """

    def __init__(self):
        super().__init__(
            "DDF00023",
            RuleTemplate.ERROR,
            "To ensure consistent ordering, when both previous and next attributes are available within an entity the previous id value must match the next id value of the referred instance.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for klass in KLASSES:
            for instance in data.instances_by_klass(klass):
                for attribute, opposite in OPPOSITE.items():
                    other = data.instance_by_id(instance.get(attribute))
                    if other and other.get(opposite) != instance["id"]:
                        self._add_failure(
                            f"{attribute} is {other['id']!r}, but the {opposite} of that instance is {other.get(opposite)!r}",
                            klass,
                            "previousId, nextId",
                            data.path_by_id(instance["id"]),
                        )
        return self._result()
