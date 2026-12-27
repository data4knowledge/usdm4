from simple_error_log.error_location import KlassMethodLocation
from simple_error_log.errors import Errors

from usdm4.api.administrable_product import AdministrableProduct
from usdm4.api.alias_code import AliasCode
from usdm4.api.code import Code
from usdm4.api.extension import ExtensionAttribute
from usdm4.api.extensions_d4k import DFP_EXT_URL
from usdm4.api.ingredient import Ingredient
from usdm4.api.medical_device import MedicalDevice
from usdm4.api.quantity_range import Quantity
from usdm4.api.strength import Strength
from usdm4.api.substance import Substance
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.quantity_assembler import QuantityAssembler
from usdm4.assembler.schema.study_design_schema import (
    DeviceInput,
    ProductInput,
    SubstanceInput,
)
from usdm4.builder.builder import Builder
from usdm4.ct import codes
from usdm4.ct.edqm import library as edqm_dose_forms


class ProductAssembler(BaseAssembler):
    """
    Assembler responsible for the administrable products, with their
    ingredients, substances and strengths, and the medical devices.
    """

    MODULE = "usdm4.assembler.product_assembler.ProductAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        super().__init__(builder, errors)
        self._quantities = QuantityAssembler(builder, errors)

    def execute(
        self, products: list[ProductInput], devices: list[DeviceInput]
    ) -> tuple[dict[str, AdministrableProduct], dict[str, MedicalDevice]]:
        """The products and the devices, each by the name the input gives it.

        Products are built first, because a device may embed one.
        """
        products_by_name = self._build_products(products)
        return products_by_name, self._build_devices(devices, products_by_name)

    def _build_products(
        self, items: list[ProductInput]
    ) -> dict[str, AdministrableProduct]:
        """Build one ``AdministrableProduct`` per input item; return
        ``{name: obj}``.

        ``administrableDoseForm`` and ``productDesignation`` are required
        on the API model; unresolvable or empty input degrades to warned
        defaults (Unknown dose form, marked with ``DFP_EXT_URL``; IMP
        designation — the sensible assumption for a protocol's study
        interventions). Sourcing has no
        default (GitHub 96). Nor has the label: it is the product's
        proprietary name (M11 C71898), so a product without one has no label
        (GitHub 126).
        """
        result: dict[str, AdministrableProduct] = {}
        for item in items:
            with self._catch(f"product '{item.name}'", "_build_products"):
                ingredients = self._build_ingredients(item)
                dose_form, defaulted = self._dose_form(item.dose_form, item.name)
                params = {
                    "extensionAttributes": defaulted,
                    "ingredients": ingredients,
                    "name": self._label_to_name(item.name),
                    "label": item.label or None,
                    "description": item.description,
                    "administrableDoseForm": dose_form,
                    "productDesignation": self._product_designation(
                        item.product_designation, item.name
                    ),
                    "sourcing": self._encoder.sourcing(item.sourcing),
                }
                obj = self._builder.create(AdministrableProduct, params)
                if obj is not None:
                    result[item.name] = obj
        return result

    def _build_devices(
        self,
        items: list[DeviceInput],
        products_by_name: dict[str, AdministrableProduct],
    ) -> dict[str, MedicalDevice]:
        """Build one ``MedicalDevice`` per input item; return ``{name: obj}``.

        ``embedded_product`` names a product and sets ``embeddedProductId``
        (a drug/device combination product). A product that was not
        built is warned and the device built without it.
        """
        result: dict[str, MedicalDevice] = {}
        for item in items:
            with self._catch(f"device '{item.name}'", "_build_devices"):
                params = {
                    "name": self._label_to_name(item.name),
                    "label": item.label or item.name,
                    "description": item.description,
                    "embeddedProductId": self._embedded_product_id(
                        item, products_by_name
                    ),
                    "sourcing": self._encoder.sourcing(item.sourcing),
                }
                obj = self._builder.create(MedicalDevice, params)
                if obj is not None:
                    result[item.name] = obj
        return result

    def _embedded_product_id(
        self, item: DeviceInput, products_by_name: dict[str, AdministrableProduct]
    ) -> str | None:
        if not item.embedded_product:
            return None
        product = products_by_name.get(item.embedded_product)
        if product is None:
            self._errors.warning(
                f"Device '{item.name}' embeds product "
                f"'{item.embedded_product}', which was not built; skipping reference.",
                KlassMethodLocation(self.MODULE, "_embedded_product_id"),
            )
            return None
        return product.id

    def _build_ingredients(self, product: ProductInput) -> list[Ingredient]:
        """One Active-Ingredient ``Ingredient`` per input substance."""
        result: list[Ingredient] = []
        for substance in product.substances:
            with self._catch(f"ingredient '{substance.name}'", "_build_ingredients"):
                ingredient = self._build_ingredient(substance, product.name)
                if ingredient is not None:
                    result.append(ingredient)
        return result

    def _build_ingredient(
        self, item: SubstanceInput, product_name: str
    ) -> Ingredient | None:
        name = self._substance_name(item, product_name)
        substance = self._builder.create(
            Substance,
            {
                "name": name,
                "label": item.label or item.name,
                "description": item.description,
                "strengths": self._build_strengths(item, name),
            },
        )
        if substance is None:
            return None
        role = self._builder.ncit_code(*codes.ACTIVE_INGREDIENT)
        return self._builder.create(Ingredient, {"role": role, "substance": substance})

    def _substance_name(self, item: SubstanceInput, product_name: str) -> str:
        """The substance's name, with the product's in front when an earlier
        product holds the same substance (a 10 mg and a 20 mg tablet), because
        names are unique per class (GitHub 124)."""
        name = self._label_to_name(item.name)
        if self._builder.cross_reference.get_by_name(Substance, name) is None:
            return name
        return self._unique_name(
            Substance, f"{self._label_to_name(product_name)}-{name}"
        )

    def _build_strengths(
        self, item: SubstanceInput, substance_name: str
    ) -> list[Strength]:
        """One ``Strength`` per strength stated, repeats left out. The name of
        every one after the first also holds its text."""
        result: list[Strength] = []
        for text in dict.fromkeys(filter(None, item.strength)):
            name = f"STR-{substance_name}"
            if result:
                name = f"{name}-{self._label_to_name(text)}"
            strength = self._build_strength(text, item.name, name)
            if strength is not None:
                result.append(strength)
        return result

    def _build_strength(self, text: str, substance: str, name: str) -> Strength | None:
        """Parse a strength's text into a ``Strength``. Unparseable input is
        dropped with a warning."""
        numerator, denominator = self._strength_quantities(text)
        if numerator is None:
            self._errors.warning(
                f"Could not parse strength '{text}' for substance "
                f"'{substance}'; dropping.",
                KlassMethodLocation(self.MODULE, "_build_strength"),
            )
            return None
        return self._builder.create(
            Strength,
            {
                "name": name,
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

    # Provenance for a defaulted dose form.
    DOSE_FORM_NOT_SUPPLIED = "defaulted: no dose form supplied"
    DOSE_FORM_NOT_DECODED = "defaulted: dose form not decoded: "

    def _dose_form(
        self, text: str, product_name: str
    ) -> tuple[AliasCode | None, list[ExtensionAttribute]]:
        """Dose form label → AliasCode (codelist C66726) with warned default,
        and the extension attribute that marks a default.

        M11 allows "IDMP (ISO 11239) or CDISC SDTM Terminology" (GitHub 104).
        A CDISC term is coded as it is; an EDQM (ISO 11239) term keeps the
        EDQM term as an alias code.
        """
        code = self._cdisc_dose_form(text)
        alias = None
        defaulted = []
        if code is None:
            code, alias = self._edqm_dose_form(text, product_name)
        if code is None:
            self._errors.warning(
                f"Dose form '{text}' for product '{product_name}' not "
                f"decoded; defaulting to 'Unknown'.",
                KlassMethodLocation(self.MODULE, "_dose_form"),
            )
            code = self._unknown_dose_form()
            defaulted = self._dose_form_defaulted(text)
        alias_code = self._builder.alias_code(code)
        if alias is not None and alias_code is not None:
            alias_code.standardCodeAliases.append(alias)
        return alias_code, defaulted

    def _dose_form_defaulted(self, text: str) -> list[ExtensionAttribute]:
        """Why the dose form is Unknown: none supplied, or the text that is in
        neither code list."""
        text = text.strip()
        value = (
            self.DOSE_FORM_NOT_DECODED + text if text else self.DOSE_FORM_NOT_SUPPLIED
        )
        return self._created(
            [
                self._builder.create(
                    ExtensionAttribute, {"url": DFP_EXT_URL, "valueString": value}
                )
            ]
        )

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
        return self._builder.cdisc_code(codes.UNKNOWN)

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
            code = self._builder.cdisc_code(codes.INVESTIGATIONAL_MEDICINAL_PRODUCT)
        return code
