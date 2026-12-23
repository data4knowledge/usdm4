from collections import Counter

from usdm4.rules.primitives import children, code_of, is_global
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00094(RuleTemplate):
    """
    DDF00094: Within a study version, if a date of a specific type exists with a global geographic scope then no other dates are expected with the same type.

    Applies to: StudyVersion
    Attributes: dateValues
    """

    def __init__(self):
        super().__init__(
            "DDF00094",
            RuleTemplate.WARNING,
            "Within a study version, if a date of a specific type exists with a global geographic scope then no other dates are expected with the same type.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            dates = children(version, "dateValues")
            types = Counter(code_of(date.get("type")) for date in dates)
            for date in dates:
                scopes = children(date, "geographicScopes")
                if any(map(is_global, scopes)) and (
                    len(scopes) > 1 or types[code_of(date.get("type"))] > 1
                ):
                    self._add_failure(
                        "A date with a global scope must be the only date of its type and have no other scope",
                        "GovernanceDate",
                        "type, geographicScopes",
                        data.path_by_id(date["id"]),
                    )
        return self._result()
