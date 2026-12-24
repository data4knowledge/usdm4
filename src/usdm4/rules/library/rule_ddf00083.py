# Global id uniqueness within the file, as CORE-001015, which groups every
# instance by its id. A null id is left to the schema rules.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00083(RuleTemplate):
    """
    DDF00083: Within a study version, all id values must be unique.

    Applies to: All
    Attributes: id
    """

    def __init__(self):
        super().__init__(
            "DDF00083",
            RuleTemplate.ERROR,
            "Within a study version, all id values must be unique.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for instance in data.all_instances():
            count = len(data.instances_by_id(instance["id"]))
            if instance["id"] and count > 1:
                self._add_failure(
                    f"id {instance['id']!r} is not unique ({count} occurrences)",
                    instance["instanceType"],
                    "id",
                    data.path_of(instance),
                )
        return self._result()
