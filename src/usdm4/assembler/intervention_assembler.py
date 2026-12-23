from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.quantity_assembler import QuantityAssembler
from usdm4.assembler.schema.study_design_schema import (
    AdministrationInput,
    InterventionInput,
)
from usdm4.builder.builder import Builder
from usdm4.api.administrable_product import AdministrableProduct
from usdm4.api.administration import Administration
from usdm4.api.medical_device import MedicalDevice
from usdm4.api.quantity_range import Quantity
from usdm4.api.study_intervention import StudyIntervention


class InterventionAssembler(BaseAssembler):
    """
    Assembler responsible for the study interventions and their
    administrations.
    """

    MODULE = "usdm4.assembler.intervention_assembler.InterventionAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self._quantities = QuantityAssembler(builder, errors)

    def execute(
        self,
        items: list[InterventionInput],
        products_by_name: dict[str, AdministrableProduct],
        devices_by_name: dict[str, MedicalDevice],
    ) -> dict[str, StudyIntervention]:
        """The interventions, by the name the input gives each.

        Administrations come from the ``administrations`` list, or from the
        flat ``dose``/``route``/``frequency`` back-compat fields collapsed
        into a single ``Administration`` — see ``_build_administrations``.
        They refer to the products and devices by name.
        """
        result: dict[str, StudyIntervention] = {}
        for item in items:
            try:
                params = {
                    "administrations": self._build_administrations(
                        item, products_by_name, devices_by_name
                    ),
                    "name": self._label_to_name(item.name),
                    "label": item.label or item.name,
                    "description": item.description,
                    "role": self._encoder.intervention_role(item.role),
                    "type": self._encoder.intervention_type(item.type),
                }
                obj = self._builder.create(StudyIntervention, params)
                if obj is not None:
                    result[item.name] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of intervention '{item.name}'",
                    e,
                    KlassMethodLocation(self.MODULE, "execute"),
                )
        return result

    def _build_administrations(
        self,
        item: InterventionInput,
        products_by_name: dict[str, AdministrableProduct],
        devices_by_name: dict[str, MedicalDevice],
    ) -> list[Administration]:
        """Assemble the ``Administration`` list for one intervention.

        Two input styles are supported (mutually exclusive, enforced by
        ``InterventionInput``):

        - ``administrations``: a list, each with an optional ``duration``;
        - flat ``dose`` / ``route`` / ``frequency``: back-compat sugar,
          collapsed into a single administration.

        Returns an empty list when neither style supplies anything —
        existing interventions without administration details should not
        synthesise a stub.
        """
        admin_items = item.administrations
        if not admin_items and (item.dose or item.route or item.frequency):
            admin_items = [
                AdministrationInput(
                    dose=item.dose, route=item.route, frequency=item.frequency
                )
            ]
        multiple = len(admin_items) > 1
        result: list[Administration] = []
        for index, admin in enumerate(admin_items, start=1):
            suffix = f"-{index}" if multiple else ""
            administration = self._build_one_administration(
                item, admin, suffix, products_by_name, devices_by_name
            )
            if administration is not None:
                result.append(administration)
        return result

    def _build_one_administration(
        self,
        item: InterventionInput,
        admin: AdministrationInput,
        suffix: str,
        products_by_name: dict[str, AdministrableProduct],
        devices_by_name: dict[str, MedicalDevice],
    ) -> Administration | None:
        """Build a single ``Administration`` from its input.

        One with no name is named after its intervention, with ``suffix`` to
        tell several apart.
        """
        try:
            input_name = admin.name.strip()
            name = (
                self._label_to_name(input_name)
                if input_name
                else f"ADM-{self._label_to_name(item.name)}{suffix}"
            )
            dose, description = self._dose(admin)
            product_id, device_id = self._product_and_device_ids(
                item.name, admin, products_by_name, devices_by_name
            )
            params = {
                "name": name,
                "label": admin.label or input_name or item.label or item.name,
                "description": description,
                "duration": self._quantities.duration(admin.duration),
                "dose": dose,
                "route": self._encoder.route(admin.route) if admin.route else None,
                "frequency": self._encoder.frequency(admin.frequency)
                if admin.frequency
                else None,
                "administrableProductId": product_id,
                "medicalDeviceId": device_id,
            }
            return self._builder.create(Administration, params)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of administration for '{item.name}'",
                e,
                KlassMethodLocation(self.MODULE, "_build_one_administration"),
            )
            return None

    def _dose(self, admin: AdministrationInput) -> tuple[Quantity | None, str]:
        """The dose, and the administration's description.

        ``Administration`` has no dose-text field, so a dose that does not
        parse is kept on the description rather than dropped.
        """
        description = admin.description
        raw = admin.dose
        dose = self._quantities.quantity(raw, "dose", warn_no_match=True)
        if raw and dose is None:
            description = (
                f"{description} [Dose: {raw}]" if description else f"Dose: {raw}"
            )
        return dose, description

    def _product_and_device_ids(
        self,
        intervention_name: str,
        admin: AdministrationInput,
        products_by_name: dict[str, AdministrableProduct],
        devices_by_name: dict[str, MedicalDevice],
    ) -> tuple[str | None, str | None]:
        """The ids of the product and device an administration names.

        When the device embeds the product, the product is reached through
        the device and its own id is left unset (DDF00205).
        """
        product = self._named(
            "product", admin.product_name, products_by_name, intervention_name
        )
        device = self._named(
            "device", admin.device_name, devices_by_name, intervention_name
        )
        if product and device and device.embeddedProductId == product.id:
            product = None
        return product.id if product else None, device.id if device else None

    def _named(
        self,
        kind: str,
        name: str,
        by_name: dict[str, AdministrableProduct] | dict[str, MedicalDevice],
        intervention_name: str,
    ) -> AdministrableProduct | MedicalDevice | None:
        """The product or device of that name; one not declared is warned."""
        if not name:
            return None
        found = by_name.get(name)
        if found is None:
            self._errors.warning(
                f"Administration for '{intervention_name}' references "
                f"undeclared {kind} '{name}'; skipping reference.",
                KlassMethodLocation(self.MODULE, "_named"),
            )
        return found
