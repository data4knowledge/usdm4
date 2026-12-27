from typing import Annotated

from pydantic import BeforeValidator, model_validator

from usdm4.assembler.schema.input_model import InputModel, as_list


class SubstanceInput(InputModel):
    """Maps to usdm4.api.substance.Substance (+ Strength) inside an
    Ingredient on an AdministrableProduct.

    ``strength`` is a human-readable string: "10 mg" (numerator only),
    "50 mg/5 mL" or "50 mg/mL" (numerator/denominator), or a list of them
    when the substance comes in several strengths. Unparseable strengths are
    dropped with a warning.
    """

    name: str
    label: str = ""
    description: str = ""
    strength: Annotated[list[str], BeforeValidator(as_list)] = []


class ProductInput(InputModel):
    """Maps to usdm4.api.administrable_product.AdministrableProduct.

    ``label`` is the proprietary name (M11 C71898), left empty when there is
    none (GitHub 126).

    ``dose_form`` (e.g. "Tablet", "Injection") and
    ``product_designation`` ("IMP" / "NIMP") resolve against CDISC CT;
    both are required on the API model, so unresolvable or empty input
    degrades to warned defaults (Unknown dose form, IMP). ``sourcing``
    ("Centrally Sourced", "Locally Sourced") resolves against C215483 and
    has no default: one that does not decode is left unset, with a warning
    (GitHub 96). Each substance
    becomes an Ingredient with the Active Ingredient role — richer
    ingredient roles and pharmacologic class codes are out of scope for
    assembler input.
    """

    name: str
    label: str = ""
    description: str = ""
    dose_form: str = ""
    product_designation: str = ""
    sourcing: str = ""
    substances: list[SubstanceInput] = []


class DeviceInput(InputModel):
    """Maps to usdm4.api.medical_device.MedicalDevice.

    ``embedded_product`` names a ``ProductInput`` on the same design: the
    device holds that product, as in a drug/device combination product
    (e.g. a pre-filled inhaler). ``sourcing`` resolves against C215483 as
    product sourcing does: one that does not decode is left unset, with a
    warning.
    """

    name: str
    label: str = ""
    description: str = ""
    embedded_product: str = ""
    sourcing: str = ""


class AdministrationDurationInput(InputModel):
    """Maps to usdm4.api.duration.Duration on an Administration.

    ``quantity`` is a human-readable value+unit string (e.g. "1 min",
    "6 weeks"); the assembler parses it into a USDM ``Quantity`` where the
    unit resolves against CDISC CT, falling back to carrying the raw string
    on ``Duration.text`` when it does not.
    """

    description: str = ""
    will_vary: bool = False
    will_vary_reason: str = ""
    quantity: str | None = None


class AdministrationInput(InputModel):
    """Maps to usdm4.api.administration.Administration.

    ``dose`` is a human-readable value+unit string (e.g. "10 mg",
    "2.5 mg/kg") parsed to a ``Quantity`` at assembly time, with the raw
    text preserved on the administration description when it does not
    parse; ``route`` and ``frequency`` are encoded via the C66729 / C71113
    codelists. ``name`` is optional — the assembler generates one when
    absent.
    """

    name: str = ""
    label: str = ""
    description: str = ""
    dose: str | None = None
    route: str | None = None
    frequency: str | None = None
    duration: AdministrationDurationInput | None = None
    # Label-based reference into ``StudyDesignInput.products``; resolved to
    # ``administrableProductId`` at assembly time.
    product_name: str = ""
    # Label-based reference into ``StudyDesignInput.devices``; resolved to
    # ``medicalDeviceId`` at assembly time. When the device embeds the
    # product named in ``product_name``, the product is reached through the
    # device and ``administrableProductId`` is not set (DDF00205).
    device_name: str = ""


class InterventionInput(InputModel):
    """Maps to usdm4.api.study_intervention.StudyIntervention + Administration.

    Human-readable strings in, CDISC codes out: the assembler is responsible
    for looking up codes via cdisc_code(...) / encoder.* methods.

    Administrations can be supplied two ways:

    - ``administrations``: the full multi-administration list; or
    - flat ``dose`` / ``route`` / ``frequency``: back-compat sugar that the
      assembler collapses into a single ``Administration``.

    Supplying both is rejected — the flat fields would be ambiguous
    (a fourth administration? an override of the first?).
    """

    name: str
    label: str = ""
    description: str = ""
    type: str = ""
    role: str = ""
    dose: str | None = None
    route: str | None = None
    frequency: str | None = None
    administrations: list[AdministrationInput] = []

    @model_validator(mode="after")
    def _check_flat_vs_administrations(self) -> "InterventionInput":
        if self.administrations and (self.dose or self.route or self.frequency):
            raise ValueError(
                f"intervention {self.name!r} supplies both flat "
                f"dose/route/frequency and an administrations list; "
                f"use one or the other"
            )
        return self


class ArmInput(InputModel):
    """Maps to usdm4.api.study_arm.StudyArm.

    ``intervention_names`` holds label-based references into the sibling
    ``StudyDesignInput.interventions`` list; IDs are a post-assembly concern.
    """

    name: str
    label: str = ""
    description: str = ""
    type: str = ""
    intervention_names: list[str] = []
    planned_enrollment: int | None = None


class ElementInput(InputModel):
    """Maps to usdm4.api.study_element.StudyElement.

    Elements typically carry load-bearing regimen information (dose schedules
    that vary across cycles, combination vs. monotherapy, de-escalation
    doses). Cells reference elements by name via ``CellInput.elements``; the
    ``StudyDesignInput`` validator enforces that every cell reference
    resolves to a declared element.
    """

    name: str
    label: str = ""
    description: str = ""
    intervention_names: list[str] = []


class CellInput(InputModel):
    """Maps to usdm4.api.study_cell.StudyCell.

    ``arm`` and ``epoch`` are label-based references (case-insensitive match,
    same convention as ``_add_epochs``). If ``StudyDesignInput.cells`` is
    empty the assembler derives a default arm x epoch grid.
    """

    arm: str
    epoch: str
    elements: list[str] = []


class CodeInput(InputModel):
    """A code of a terminology that is not CDISC's, as the source gives it."""

    code: str
    system: str
    version: str = ""
    decode: str = ""


class IndicationInput(InputModel):
    """Maps to usdm4.api.indication.Indication: ``text`` is its label, and
    ``codes`` the SNOMED or MedDRA codes of the condition (GitHub 126)."""

    text: str
    codes: list[CodeInput] = []


class StudyDesignInput(InputModel):
    label: str = ""
    rationale: str = ""
    trial_phase: str = ""
    # ``None`` is the caller stating no model, and is now distinct from a
    # label the encoder cannot decode. Both still reach a C99076 term, because
    # ``model`` is required on InterventionalStudyDesign; the assembler records
    # which of the two it was on the design itself.
    intervention_model: str | None = None
    arms: list[ArmInput] = []
    interventions: list[InterventionInput] = []
    cells: list[CellInput] = []
    elements: list[ElementInput] = []
    products: list[ProductInput] = []
    devices: list[DeviceInput] = []

    # M11 1.1.2 (Overall Design). Human-readable M11 terms in, CDISC codes
    # out (``Encoder``). A value the encoder does not know is warned and
    # dropped, never defaulted. "Not applicable" / empty means not stated.
    #
    # Population Diagnosis or Condition -> StudyDesign.indications, one
    # Indication per entry (label = the text), a plain string or with codes.
    indications: list[IndicationInput | str] = []
    # Site Distribution / Site Geographic Scope / Intervention Assignment
    # Method -> StudyDesign.characteristics (C207416).
    site_distribution: str | None = None
    site_geographic_scope: str | None = None
    intervention_assignment_method: str | None = None
    # Intervention Assignment Method (C217280), Randomisation Type, Other
    # Intervention Assignment Method and Stratification Indicator -> one
    # StudyDesign extension attribute, url IA_EXT_URL, holding a child for each
    # stated value (GitHub 98). Randomisation type is kept only when the method
    # is Randomisation, other method only when it is Other. "Stratified
    # Randomisation" as the method means stratified when ``stratified`` is None.
    randomisation_type: str | None = None
    other_assignment_method: str | None = None
    stratified: bool | None = None
    # Adaptive Trial Design Indicator (C218706): True -> StudyDesign
    # characteristic C98704 Adaptive Design (GitHub 90). False / None add
    # nothing; no characteristic is No.
    adaptive_design: bool | None = None
    # Control Type (C217279) -> one StudyDesign extension attribute, url
    # CT_EXT_URL, valueCode (GitHub 86). M11 cardinality is One to one.
    control_type: str | None = None
    # Trial Blind Schema -> InterventionalStudyDesign.blindingSchema (C66735).
    blinding_schema: str | None = None
    # Blinded Roles -> StudyRole (C215480) with masking.isMasked = True. A
    # role the identification input already created (e.g. Sponsor) gets the
    # masking rather than a second role.
    blinded_roles: list[str] = []
    # Independent Committees -> StudyRole, code from the M11 Independent
    # Committee Name terms, label = the text.
    independent_committees: list[str] = []
    # Other Committees -> StudyRole, code C142489, label = the committee name.
    other_committees: list[str] = []
    # Planned duration of trial participation -> plannedDuration on the main
    # ScheduleTimeline. ``will_vary`` + ``will_vary_reason`` carry M11's
    # alternate description. With no timeline a blank main timeline is made to
    # hold it (GitHub 126).
    participation_duration: AdministrationDurationInput | None = None

    @model_validator(mode="after")
    def _check_administration_product_references(self) -> "StudyDesignInput":
        """Every ``AdministrationInput.product_name`` must resolve to a
        declared ``ProductInput.name`` on this model."""
        product_names = {p.name for p in self.products}
        for intervention in self.interventions:
            for admin in intervention.administrations:
                if admin.product_name and admin.product_name not in product_names:
                    declared = sorted(product_names) if product_names else "(none)"
                    raise ValueError(
                        f"intervention {intervention.name!r} administration "
                        f"references undeclared product {admin.product_name!r}; "
                        f"declared products: {declared}"
                    )
        return self

    @model_validator(mode="after")
    def _check_device_references(self) -> "StudyDesignInput":
        """Every ``DeviceInput.embedded_product`` must resolve to a declared
        ``ProductInput.name``, and every ``AdministrationInput.device_name``
        to a declared ``DeviceInput.name``, on this model."""
        product_names = {p.name for p in self.products}
        for device in self.devices:
            if device.embedded_product and device.embedded_product not in product_names:
                declared = sorted(product_names) if product_names else "(none)"
                raise ValueError(
                    f"device {device.name!r} embeds undeclared product "
                    f"{device.embedded_product!r}; declared products: {declared}"
                )
        device_names = {d.name for d in self.devices}
        for intervention in self.interventions:
            for admin in intervention.administrations:
                if admin.device_name and admin.device_name not in device_names:
                    declared = sorted(device_names) if device_names else "(none)"
                    raise ValueError(
                        f"intervention {intervention.name!r} administration "
                        f"references undeclared device {admin.device_name!r}; "
                        f"declared devices: {declared}"
                    )
        return self

    @model_validator(mode="after")
    def _check_arm_intervention_references(self) -> "StudyDesignInput":
        """Every ``ArmInput.intervention_names`` entry must resolve to a
        declared ``InterventionInput.name`` on this model.

        Same-model sibling of the cell -> element check below; the assembler
        additionally guards the reference at build time for direct dict use.
        """
        intervention_names = {i.name for i in self.interventions}
        for arm in self.arms:
            for ref in arm.intervention_names:
                if ref not in intervention_names:
                    declared = (
                        sorted(intervention_names) if intervention_names else "(none)"
                    )
                    raise ValueError(
                        f"arm {arm.name!r} references undeclared intervention "
                        f"{ref!r}; declared interventions: {declared}"
                    )
        return self

    @model_validator(mode="after")
    def _check_cell_element_references(self) -> "StudyDesignInput":
        """Every ``CellInput.elements`` entry must resolve to an
        ``ElementInput.name`` declared on this model.

        Captures the Step 5 invariant that elements carry load-bearing design
        information and cannot be synthesised from cells: when any cell lists
        element names, those names must refer to explicitly declared elements.
        """
        element_names = {e.name for e in self.elements}
        for cell in self.cells:
            for ref in cell.elements:
                if ref not in element_names:
                    declared = sorted(element_names) if element_names else "(none)"
                    raise ValueError(
                        f"cell ({cell.arm!r}, {cell.epoch!r}) references "
                        f"undeclared element {ref!r}; declared elements: {declared}"
                    )
        return self
