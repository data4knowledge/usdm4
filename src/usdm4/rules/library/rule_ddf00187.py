# NarrativeContentItem.text must be valid USDM-XHTML. Previous
# implementation used `xml.etree.ElementTree` which only checks
# well-formedness; CORE-001069 additionally validates against the
# USDM-XHTML 1.0 XML Schema, catching structural violations like
# `<p>` as a direct child of `<ul>`. The shared `xhtml_validation`
# module uses lxml + the bundled schema to match CORE's semantics.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00187(RuleTemplate):
    """
    DDF00187: Narrative content item text is expected to be HTML formatted.

    Applies to: NarrativeContentItem
    Attributes: text
    """

    def __init__(self):
        super().__init__(
            "DDF00187",
            RuleTemplate.WARNING,
            "Narrative content item text is expected to be HTML formatted.",
        )

    def validate(self, config: dict) -> bool:
        return self._xhtml_check(config, ["NarrativeContentItem"])
