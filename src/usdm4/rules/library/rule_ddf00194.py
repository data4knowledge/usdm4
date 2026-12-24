# The V4 version of the "at least one attribute specified for an Address"
# rule. DDF00045 is its V3 twin, which does not apply to V4. The previous
# implementation iterated `LegalAddress` — a class that doesn't exist in the V4 API model (the
# only address class is `Address`) — so the loop never ran and CORE's
# legitimate finding ("All attributes of the address are blank") slipped
# past d4k.
#
# Per usdm4.api.address.Address the carried data attributes are:
#   text, lines, city, district, state, postalCode, country
from usdm4.rules.primitives import is_specified
from usdm4.rules.rule_template import RuleTemplate


ADDRESS_ATTRS = [
    "text",
    "lines",
    "city",
    "district",
    "state",
    "postalCode",
    "country",
]


class RuleDDF00194(RuleTemplate):
    """
    DDF00194: At least one attribute must be specified for an address.

    Applies to: Address
    Attributes: All
    """

    def __init__(self):
        super().__init__(
            "DDF00194",
            RuleTemplate.ERROR,
            "At least one attribute must be specified for an address.",
        )

    def validate(self, config: dict) -> bool:
        data = config["data"]
        for address in data.instances_by_klass("Address"):
            if not any(is_specified(address.get(attr)) for attr in ADDRESS_ATTRS):
                self._add_failure(
                    "All address attributes are blank; at least one of "
                    + ", ".join(ADDRESS_ATTRS)
                    + " must be specified",
                    "Address",
                    ", ".join(ADDRESS_ATTRS),
                    data.path_by_id(address["id"]),
                )
        return self._result()
