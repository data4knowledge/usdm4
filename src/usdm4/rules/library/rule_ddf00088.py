# The epochs in the order of their nextId chain, against the order in which the
# main timeline meets them.
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00088(RuleTemplate):
    """
    DDF00088: Epoch ordering using previous and next attributes is expected to be consistent with the order of corresponding scheduled activity instances according to their specified default conditions.

    Applies to: StudyEpoch
    Attributes: previousId, nextId
    """

    def __init__(self):
        super().__init__(
            "DDF00088",
            RuleTemplate.WARNING,
            "Epoch ordering using previous and next attributes is expected to be consistent with the order of corresponding scheduled activity instances according to their specified default conditions.",
        )

    def validate(self, config: dict) -> bool:
        return self._timeline_order_check(config, "epochs", "StudyEpoch", "epochId")
