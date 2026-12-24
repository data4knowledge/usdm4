# For each StudyVersion: an AdministrableProduct is "only embedded" if
# it is referenced as `embeddedProductId` by at least one MedicalDevice
# AND is NOT referenced as `administrableProductId` by any
# Administration. "Only embedded" APs must have `sourcing` empty/absent.
from usdm4.rules.primitives import children, is_specified
from usdm4.rules.rule_template import RuleTemplate


class RuleDDF00206(RuleTemplate):
    """
    DDF00206: Sourcing must not be defined for an administrable product which is only referenced as an embedded product for a medical device.

    Applies to: AdministrableProduct
    Attributes: sourcing
    """

    def __init__(self):
        super().__init__(
            "DDF00206",
            RuleTemplate.ERROR,
            "Sourcing must not be defined for an administrable product which is only referenced as an embedded product for a medical device.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for version in data.instances_by_klass("StudyVersion"):
            embedded_ids = {
                device.get("embeddedProductId")
                for device in children(version, "medicalDevices")
            }
            administered_ids = {
                administration.get("administrableProductId")
                for intervention in children(version, "studyInterventions")
                for administration in children(intervention, "administrations")
            }
            only_embedded_ids = embedded_ids - administered_ids
            for product in children(version, "administrableProducts"):
                if product["id"] in only_embedded_ids and is_specified(
                    product.get("sourcing")
                ):
                    self._add_failure(
                        "AdministrableProduct is only referenced as an embedded product but has sourcing defined",
                        "AdministrableProduct",
                        "sourcing",
                        data.path_by_id(product["id"]),
                    )
        return self._result()
