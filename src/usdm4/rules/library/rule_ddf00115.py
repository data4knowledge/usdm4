from usdm4.rules.primitives import children, code_of
from usdm4.rules.rule_template import RuleTemplate


def _is_official(title: dict) -> bool:
    kind = title.get("type") or {}
    return code_of(kind) == "C207616" or (
        (kind.get("decode") or "").lower() == "official study title"
    )


class RuleDDF00115(RuleTemplate):
    """
    DDF00115: Every study version must have a title of type "Official Study Title".

    Applies to: StudyVersion
    Attributes: titles
    """

    def __init__(self):
        super().__init__(
            "DDF00115",
            RuleTemplate.ERROR,
            'Every study version must have a title of type "Official Study Title".',
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            if not any(map(_is_official, children(version, "titles"))):
                self._add_failure(
                    "The study version has no official study title",
                    "StudyVersion",
                    "titles",
                    data.path_by_id(version["id"]),
                )
        return self._result()
