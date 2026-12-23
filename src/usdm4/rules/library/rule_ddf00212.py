from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00212(RuleTemplate):
    """
    DDF00212: If 'appliesTo' is specified for a product organization role, then the product organization role must only apply to medical devices or administrable products.

    Applies to: ProductOrganizationRole
    Attributes: appliesToIds
    """

    def __init__(self):
        super().__init__(
            "DDF00212",
            RuleTemplate.ERROR,
            "If 'appliesTo' is specified for a product organization role, then the product organization role must only apply to medical devices or administrable products.",
        )

    def validate(self, config: dict) -> bool:
        return self._target_klass_check(
            config,
            "ProductOrganizationRole",
            "appliesToIds",
            ["AdministrableProduct", "MedicalDevice"],
        )
