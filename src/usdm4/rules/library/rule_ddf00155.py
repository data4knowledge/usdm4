from usdm4.ct.cdisc.releases import CDISC
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00155(RuleTemplate):
    """
    DDF00155: For CDISC codelist references (where the code system is 'http://www.cdisc.org'), the code system version must be a valid CDISC terminology release date in ISO 8601 date format.

    Applies to: Code
    Attributes: codeSystemVersion
    """

    def __init__(self):
        super().__init__(
            "DDF00155",
            RuleTemplate.ERROR,
            "For CDISC codelist references (where the code system is 'http://www.cdisc.org'), the code system version must be a valid CDISC terminology release date in ISO 8601 date format.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        releases = config["ct"].release_dates()
        for code in data.instances_by_klass("Code"):
            version = code.get("codeSystemVersion")
            if code.get("codeSystem") == CDISC and version not in releases:
                self._add_failure(
                    f"{version!r} is not the date of a CDISC terminology release",
                    "Code",
                    "codeSystemVersion",
                    data.path_by_id(code["id"]),
                )
        return self._result()
