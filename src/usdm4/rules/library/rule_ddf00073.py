from collections import defaultdict

from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00073(RuleTemplate):
    """
    DDF00073: Only one version of any code system is expected to be used within a study version.

    Applies to: Code, anywhere in the file (as CORE does)
    Attributes: codeSystem, codeSystemVersion
    """

    def __init__(self):
        super().__init__(
            "DDF00073",
            RuleTemplate.WARNING,
            "Only one version of any code system is expected to be used within a study version.",
        )

    def validate(self, config: dict) -> bool:
        """One finding for each version of a code system that has several, on the
        first code with that version. A finding on every code would drown the rest."""
        data = config["data"]
        systems = defaultdict(lambda: defaultdict(list))
        for code in data.instances_by_klass("Code"):
            if code.get("codeSystem") and code.get("codeSystemVersion"):
                systems[code["codeSystem"]][code["codeSystemVersion"]].append(code)
        for system, versions in systems.items():
            if len(versions) == 1:
                continue
            for version, codes in versions.items():
                self._add_failure(
                    f"{len(codes)} codes use version {version!r} of {system!r}, others use {sorted(versions.keys() - {version})}",
                    "Code",
                    "codeSystem, codeSystemVersion",
                    data.path_by_id(codes[0]["id"]),
                )
        return self._result()
