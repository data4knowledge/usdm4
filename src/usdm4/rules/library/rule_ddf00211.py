# MANUAL: do not regenerate
#
# At least one of the ids must be a device or product. One that is not is left to
# DDF00212.
from usdm4.rules.primitives import ids_of
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00211(RuleTemplate):
    """
    DDF00211: A product organization role is expected to apply to at least one medical device or administrable product.

    Applies to: ProductOrganizationRole
    Attributes: appliesToIds
    """

    def __init__(self):
        super().__init__(
            "DDF00211",
            RuleTemplate.WARNING,
            "A product organization role is expected to apply to at least one medical device or administrable product.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        applicable = {
            item["id"]
            for klass in ("AdministrableProduct", "MedicalDevice")
            for item in data.instances_by_klass(klass)
        }
        for item in data.instances_by_klass("ProductOrganizationRole"):
            if applicable.isdisjoint(ids_of(item, "appliesToIds")):
                self._add_failure(
                    "Role applies to no medical device or administrable product",
                    "ProductOrganizationRole",
                    "appliesToIds",
                    data.path_by_id(item["id"]),
                )
        return self._result()
