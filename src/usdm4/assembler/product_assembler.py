from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.quantity_assembler import QuantityAssembler
from usdm4.builder.builder import Builder
from usdm4.api.administrable_product import AdministrableProduct
from usdm4.api.alias_code import AliasCode
from usdm4.api.code import Code
from usdm4.api.ingredient import Ingredient
from usdm4.api.medical_device import MedicalDevice
from usdm4.api.quantity_range import Quantity
from usdm4.api.strength import Strength
from usdm4.api.substance import Substance
from usdm4.ct.edqm import library as edqm_dose_forms


class ProductAssembler(BaseAssembler):
    """
    Assembler responsible for the administrable products, with their
    ingredients, substances and strengths, and the medical devices.
    """

    MODULE = "usdm4.assembler.product_assembler.ProductAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self._quantities = QuantityAssembler(builder, errors)

    def execute(
        self, products: list[dict], devices: list[dict]
    ) -> tuple[dict[str, AdministrableProduct], dict[str, MedicalDevice]]:
        """The products and the devices, each by the name the input gives it.

        Products are built first, because a device may embed one.
        """
        products_by_name = self._build_products(products)
        return products_by_name, self._build_devices(devices, products_by_name)

    def _build_products(self, items: list[dict]) -> dict[str, AdministrableProduct]:
        """Build one ``AdministrableProduct`` per input item; return
        ``{name: obj}``.

        ``administrableDoseForm`` and ``productDesignation`` are required
        on the API model; unresolvable or empty input degrades to warned
        defaults (Unknown dose form; IMP designation — the sensible
        assumption for a protocol's study interventions). Sourcing has no
        default (GitHub 96).
        """
        result: dict[str, AdministrableProduct] = {}
        for item in items:
            try:
                params = {
                    "ingredients": self._build_ingredients(item),
                    "name": self._label_to_name(item["name"]),
                    "label": item.get("label") or item["name"],
                    "description": item.get("description") or "",
                    "administrableDoseForm": self._dose_form(
                        item.get("dose_form", ""), item["name"]
                    ),
                    "productDesignation": self._product_designation(
                        item.get("product_designation", ""), item["name"]
                    ),
                    "sourcing": self._encoder.sourcing(item.get("sourcing", "")),
                }
                obj = self._builder.create(AdministrableProduct, params)
                if obj is not None:
                    result[item["name"]] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of product '{item.get('name', '?')}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_products"),
                )
        return result

    def _build_devices(
        self,
        items: list[dict],
        products_by_name: dict[str, AdministrableProduct],
    ) -> dict[str, MedicalDevice]:
        """Build one ``MedicalDevice`` per input item; return ``{name: obj}``.

        ``embedded_product`` names a product and sets ``embeddedProductId``
        (a drug/device combination product). A name that does not resolve is
        warned and the device built without it.
        """
        result: dict[str, MedicalDevice] = {}
        for item in items:
            try:
                params = {
                    "name": self._label_to_name(item["name"]),
                    "label": item.get("label") or item["name"],
                    "description": item.get("description") or "",
                    "embeddedProductId": self._embedded_product_id(
                        item, products_by_name
                    ),
                    "sourcing": self._encoder.sourcing(item.get("sourcing", "")),
                }
                obj = self._builder.create(MedicalDevice, params)
                if obj is not None:
                    result[item["name"]] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of device '{item.get('name', '?')}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_devices"),
                )
        return result

    def _embedded_product_id(
        self, item: dict, products_by_name: dict[str, AdministrableProduct]
    ) -> str | None:
        name = (item.get("embedded_product") or "").strip()
        if not name:
            return None
        product = products_by_name.get(name)
        if product is None:
            self._errors.warning(
                f"Device '{item['name']}' embeds undeclared product "
                f"'{name}'; skipping reference.",
                KlassMethodLocation(self.MODULE, "_embedded_product_id"),
            )
            return None
        return product.id

    def _build_ingredients(self, item: dict) -> list[Ingredient]:
        """One Active-Ingredient ``Ingredient`` per input substance."""
        result: list[Ingredient] = []
        for substance_item in item.get("substances", []):
            try:
                ingredient = self._build_ingredient(substance_item, item["name"])
                if ingredient is not None:
                    result.append(ingredient)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of ingredient "
                    f"'{substance_item.get('name', '?')}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_ingredients"),
                )
        return result

    def _build_ingredient(self, item: dict, product_name: str) -> Ingredient | None:
        name = self._substance_name(item, product_name)
        strength = self._build_strength(item, name)
        substance = self._builder.create(
            Substance,
            {
                "name": name,
                "label": item.get("label") or item["name"],
                "description": item.get("description") or "",
                "strengths": [strength] if strength is not None else [],
            },
        )
        if substance is None:
            return None
        # C82533 is not in the bundled CDISC CT subset, so the role is
        # emitted as an NCI Thesaurus code directly.
        role = self._builder.other_code(
            "C82533", "http://ncithesaurus.nci.nih.gov", "", "Active Ingredient"
        )
        return self._builder.create(Ingredient, {"role": role, "substance": substance})

    def _substance_name(self, item: dict, product_name: str) -> str:
        """The substance's name, with the product's in front when an earlier
        product holds the same substance (a 10 mg and a 20 mg tablet), because
        names are unique per class (GitHub 124)."""
        name = self._label_to_name(item["name"])
        if self._builder.cross_reference.get_by_name(Substance, name) is None:
            return name
        return f"{self._label_to_name(product_name)}-{name}"

    def _build_strength(self, item: dict, substance_name: str) -> Strength | None:
        """Parse a substance's ``strength`` text into a ``Strength``.
        Unparseable input is dropped with a warning."""
        text = item.get("strength")
        if not text:
            return None
        numerator, denominator = self._strength_quantities(text)
        if numerator is None:
            self._errors.warning(
                f"Could not parse strength '{text}' for substance "
                f"'{item['name']}'; dropping.",
                KlassMethodLocation(self.MODULE, "_build_strength"),
            )
            return None
        return self._builder.create(
            Strength,
            {
                "name": f"STR-{substance_name}",
                "label": text,
                "description": "",
                "numerator": numerator,
                "denominator": denominator,
            },
        )

    def _strength_quantities(
        self, text: str
    ) -> tuple[Quantity | None, Quantity | None]:
        """The numerator and denominator of a strength: "10 mg" (numerator
        only), "50 mg/5 mL" (both) and "50 mg/mL" (unit-only denominator →
        value 1).

        The order matters: the text is read whole first, so that a composite
        unit like "2.5 mg/kg" stays a numerator-only strength. When either
        side does not parse there is no strength: "50 mg/zorb" is not 50 mg.
        """
        numerator = self._quantities.quantity(text, "strength")
        if numerator is not None or "/" not in text:
            return numerator, None
        left, right = text.split("/", 1)
        numerator = self._quantities.quantity(left, "strength")
        denominator = self._quantities.quantity(
            right, "strength"
        ) or self._quantities.unit(right)
        return (numerator, denominator) if denominator else (None, None)

    def _dose_form(self, text: str, product_name: str) -> AliasCode | None:
        """Dose form label → AliasCode (codelist C66726) with warned default.

        M11 allows "IDMP (ISO 11239) or CDISC SDTM Terminology" (GitHub 104).
        A CDISC term is coded as it is; an EDQM (ISO 11239) term keeps the
        EDQM term as an alias code.
        """
        code = self._cdisc_dose_form(text)
        alias = None
        if code is None:
            code, alias = self._edqm_dose_form(text, product_name)
        if code is None:
            self._errors.warning(
                f"Dose form '{text}' for product '{product_name}' not "
                f"decoded; defaulting to 'Unknown'.",
                KlassMethodLocation(self.MODULE, "_dose_form"),
            )
            code = self._unknown_dose_form()
        alias_code = self._builder.alias_code(code)
        if alias is not None and alias_code is not None:
            alias_code.standardCodeAliases.append(alias)
        return alias_code

    def _cdisc_dose_form(self, text: str) -> Code | None:
        """The C66726 term, also given without its suffix: "Lyophilized
        Powder" (GitHub 96)."""
        if not text:
            return None
        return self._builder.klass_and_attribute_value(
            AdministrableProduct, "administrableDoseForm", text
        ) or self._encoder.ct_term("C66726", text, "Dosage Form")

    def _edqm_dose_form(
        self, text: str, product_name: str
    ) -> tuple[Code | None, Code | None]:
        """The C66726 term of the same NCIt concept as an EDQM term, or
        Unknown with a warning when C66726 has none, and the EDQM term. None
        and None when the text is not an EDQM term."""
        edqm = edqm_dose_forms.dose_form(text)
        if edqm is None:
            return None, None
        alias = self._builder.other_code(
            edqm["code"],
            edqm_dose_forms.code_system(),
            edqm_dose_forms.version(),
            edqm["term"],
        )
        code = self._encoder.ct_term("C66726", edqm["ncit"])
        if code is None:
            self._errors.warning(
                f"Dose form '{text}' for product '{product_name}' is EDQM "
                f"{edqm['code']} (NCIt {edqm['ncit']}), which has no C66726 "
                f"term; coded 'Unknown' with the EDQM term as an alias.",
                KlassMethodLocation(self.MODULE, "_edqm_dose_form"),
            )
            code = self._unknown_dose_form()
        return code, alias

    def _unknown_dose_form(self) -> Code | None:
        return self._builder.cdisc_code("C17998", "Unknown")

    def _product_designation(self, text: str, product_name: str) -> Code | None:
        """Product designation label → Code with warned IMP default."""
        code = None
        if text:
            code = self._builder.klass_and_attribute_value(
                AdministrableProduct, "productDesignation", text
            )
        if code is None:
            self._errors.warning(
                f"Product designation '{text}' for product '{product_name}' "
                f"not decoded; defaulting to 'IMP'.",
                KlassMethodLocation(self.MODULE, "_product_designation"),
            )
            code = self._builder.cdisc_code(
                "C202579", "Investigational Medicinal Product"
            )
        return code
