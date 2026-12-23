from collections.abc import Iterator
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.population_assembler import PopulationAssembler
from usdm4.assembler.timeline_assembler import TimelineAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.intervention_assembler import InterventionAssembler
from usdm4.assembler.product_assembler import ProductAssembler
from usdm4.assembler.quantity_assembler import QuantityAssembler
from usdm4.assembler.schema.study_design_schema import (
    AdministrationDurationInput,
    ArmInput,
    CellInput,
    ElementInput,
    StudyDesignInput,
)
from usdm4.builder.builder import Builder
from usdm4.api.code import Code
from usdm4.api.schedule_timeline import ScheduleTimeline
from usdm4.api.study_design import InterventionalStudyDesign
from usdm4.api.study_arm import StudyArm
from usdm4.api.study_cell import StudyCell
from usdm4.api.study_element import StudyElement
from usdm4.api.study_epoch import StudyEpoch
from usdm4.api.study_intervention import StudyIntervention
from usdm4.api.administrable_product import AdministrableProduct
from usdm4.api.medical_device import MedicalDevice
from usdm4.api.extension import ExtensionAttribute
from usdm4.api.indication import Indication
from usdm4.api.study_role import StudyRole
from usdm4.api.masking import Masking
from usdm4.api.extensions_d4k import (
    IMP_EXT_URL,
    EPP_EXT_URL,
    CT_EXT_URL,
    IA_EXT_URL,
    IAM_EXT_URL,
    IAS_EXT_URL,
    IAO_EXT_URL,
    IAR_EXT_URL,
)


class StudyDesignAssembler(BaseAssembler):
    """
    Builds the ``InterventionalStudyDesign``, and the interventions, products,
    devices and roles that go with it, from a validated ``StudyDesignInput``.
    """

    MODULE = "usdm4.assembler.study_design_assembler.StudyDesignAssembler"

    # Default dataOriginType for StudyArm — codelist C188727.
    # "Data Generated Within Study" (C188866) is the sensible default for
    # a freshly-assembled interventional protocol: we always assume arm
    # data originates in the current study unless told otherwise.
    DATA_ORIGIN_TYPE_CODE = "C188866"
    DATA_ORIGIN_TYPE_DECODE = "Data Generated Within Study"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the StudyDesignAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self._product_assembler = ProductAssembler(builder, errors)
        self._intervention_assembler = InterventionAssembler(builder, errors)
        self._quantities = QuantityAssembler(builder, errors)
        self.clear()

    def clear(self):
        self._study_design = None
        self._study_interventions: list[StudyIntervention] = []
        self._administrable_products: list[AdministrableProduct] = []
        self._medical_devices: list[MedicalDevice] = []
        self._roles: list[StudyRole] = []

    def execute(
        self,
        data: StudyDesignInput,
        population_assembler: PopulationAssembler,
        timeline_assembler: TimelineAssembler,
    ) -> None:
        """
        Creates an InterventionalStudyDesign object from study design data.

        Args:
            data (StudyDesignInput): The validated study design.
            population_assembler (PopulationAssembler): Assembler containing the study
                population definition. Cohorts live on that assembler and are wired
                back onto ``StudyArm.populationIds`` here.
            timeline_assembler (TimelineAssembler): Assembler containing the timelines
                — epochs in particular are resolved by label for cell construction.

        Returns:
            None: The created study design is stored in ``self._study_design``; the
            intervention list is additionally exposed via ``self.study_interventions``
            so ``StudyAssembler`` can thread it onto ``StudyVersion.studyInterventions``.
        """
        try:
            interventions_by_name = self._build_interventions(data)
            elements_by_name = self._build_elements(
                data.elements, interventions_by_name
            )
            arms_by_name = self._build_arms(data.arms)
            epochs = timeline_assembler.epochs or self._synthesised_epochs(
                data, arms_by_name, interventions_by_name
            )
            cells = self._build_cells(
                data.cells, arms_by_name, elements_by_name, epochs
            )
            self._wire_arm_interventions(
                data, arms_by_name, interventions_by_name, elements_by_name, cells
            )
            self._wire_cohorts_to_arms(population_assembler, arms_by_name)
            self._study_design = self._builder.create(
                InterventionalStudyDesign,
                {
                    **self._stated_params(data),
                    "arms": list(arms_by_name.values()),
                    "studyCells": cells,
                    "elements": list(elements_by_name.values()),
                    "epochs": epochs,
                    "encounters": timeline_assembler.encounters,
                    "activities": timeline_assembler.activities,
                    "scheduleTimelines": timeline_assembler.timelines,
                    "population": population_assembler.population,
                    "eligibilityCriteria": population_assembler.criteria,
                    "studyInterventionIds": [i.id for i in self._study_interventions],
                    # Attached by ObjectivesAssembler.
                    "objectives": [],
                    "estimands": [],
                    "analysisPopulations": [],
                },
            )
            self._roles = self._build_roles(data)
            self._set_participation_duration(
                data.participation_duration, timeline_assembler.timelines
            )
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "execute")
            self._errors.exception(
                "Failed during creation of study design", e, location
            )

    def _build_interventions(
        self, data: StudyDesignInput
    ) -> dict[str, StudyIntervention]:
        """The interventions, by the name the input gives each.

        Products and devices are built first, because administrations refer to
        them by name. All three are kept for ``StudyAssembler``: their home is
        StudyVersion, and the design holds only the intervention ids.
        """
        products_by_name, devices_by_name = self._product_assembler.execute(
            data.products, data.devices
        )
        self._administrable_products = list(products_by_name.values())
        self._medical_devices = list(devices_by_name.values())
        interventions_by_name = self._intervention_assembler.execute(
            data.interventions, products_by_name, devices_by_name
        )
        self._study_interventions = list(interventions_by_name.values())
        return interventions_by_name

    def _stated_params(self, data: StudyDesignInput) -> dict:
        """The design attributes that come from the input's own values, not
        from the structure, population or timelines.

        ``model`` is required and validated against C99076, so a design whose
        model was never stated still carries a term; ``_model_extensions``
        records that it was defaulted. ``studyType`` is required by DDF00227
        and is always Interventional Study: this assembler builds no other.
        """
        return {
            "name": self._label_to_name(data.label),
            "label": data.label,
            "description": "A study design",
            "rationale": data.rationale,
            "model": self._encoder.intervention_model(data.intervention_model or ""),
            "studyType": self._builder.cdisc_code("C98388", "Interventional Study"),
            "studyPhase": self._encoder.phase(data.trial_phase),
            "extensionAttributes": self._model_extensions(data.intervention_model)
            + self._control_type_extensions(data.control_type)
            + self._intervention_assignment_extensions(data),
            "indications": self._build_indications(data.indications),
            "characteristics": self._build_characteristics(data),
            "blindingSchema": self._encoder.blinding_schema(data.blinding_schema),
        }

    # ------------------------------------------------------------------
    # M11 1.1.2 (Overall Design)

    # Other Committees: the usdm4_protocol 1.1.2 view reads role code
    # C142489 with the committee name as label (DDF-RA lists C142489 among
    # the committee codes). C215480 has no generic "committee" term.
    OTHER_COMMITTEE = {"code": "C142489", "decode": "Data Monitoring Committee"}
    # Adaptive Trial Design Indicator Yes: StudyDesign characteristic C98704
    # (C207416 Study Design Characteristics), the DDF-RA home (GitHub 90).
    ADAPTIVE_DESIGN = {"code": "C98704", "decode": "Adaptive Design"}

    def _build_indications(self, items: list[str]) -> list[Indication]:
        """One Indication per stated condition, label = the text.

        ``isRareDisease`` is required on the API model and M11 does not state
        it, so it is False.
        """
        result = []
        for index, text in enumerate(items):
            text = text.strip()
            if not text:
                continue
            try:
                indication = self._builder.create(
                    Indication,
                    {
                        "name": f"INDICATION_{index + 1}",
                        "label": text,
                        "description": "",
                        "codes": [],
                        "isRareDisease": False,
                    },
                )
                if indication:
                    result.append(indication)
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of indication '{text}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_indications"),
                )
        return result

    def _control_type_extensions(self, text: str | None) -> list[ExtensionAttribute]:
        """The M11 control type (C217279) as one CT_EXT_URL extension, or
        none when not stated. A value that does not decode is warned and
        dropped by the encoder (GitHub 86)."""
        code = self._encoder.control_type(text)
        if code is None:
            return []
        try:
            extension = self._builder.create(
                ExtensionAttribute,
                {"url": CT_EXT_URL, "valueCode": self._base_code(code)},
            )
            return [extension] if extension else []
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of control type '{text}'",
                e,
                KlassMethodLocation(self.MODULE, "_control_type_extensions"),
            )
            return []

    def _stratified(self, data: StudyDesignInput) -> bool | None:
        """As stated; when not stated, True if the method text says stratified,
        otherwise ``None``. Never defaulted to False."""
        if data.stratified is not None:
            return data.stratified
        text = data.intervention_assignment_method
        return True if self._encoder.assignment_is_stratified(text) else None

    def _assignment_text(
        self, text: str | None, method: Code | None, code: str, label: str
    ) -> str | None:
        """The stripped text, kept only when the method's term is ``code``.
        Stated with any other method it is warned and dropped."""
        text = (text or "").strip()
        if not text:
            return None
        if method is not None and method.code == code:
            return text
        self._errors.warning(
            f"{label} '{text}' stated but the intervention assignment method "
            "does not call for it; not recorded",
            location=KlassMethodLocation(self.MODULE, "_assignment_text"),
        )
        return None

    def _intervention_assignment_extensions(
        self, data: StudyDesignInput
    ) -> list[ExtensionAttribute]:
        """The M11 intervention assignment values as one IA_EXT_URL extension
        holding a child for each stated value, or none when nothing is stated
        (GitHub 98)."""
        try:
            method = self._encoder.intervention_assignment_term(
                data.intervention_assignment_method
            )
            stratified = self._stratified(data)
            other = self._assignment_text(
                data.other_assignment_method, method, "C17649", "Other method"
            )
            randomisation = self._assignment_text(
                data.randomisation_type, method, "C25196", "Randomisation type"
            )
            values = [
                (IAM_EXT_URL, "valueCode", self._base_code(method) if method else None),
                (IAS_EXT_URL, "valueBoolean", stratified),
                (IAO_EXT_URL, "valueString", other),
                (IAR_EXT_URL, "valueString", randomisation),
            ]
            children = [
                self._builder.create(ExtensionAttribute, {"url": url, name: value})
                for url, name, value in values
                if value is not None
            ]
            children = [child for child in children if child]
            if not children:
                return []
            extension = self._builder.create(
                ExtensionAttribute,
                {"url": IA_EXT_URL, "extensionAttributes": children},
            )
            return [extension] if extension else []
        except Exception as e:
            self._errors.exception(
                "Failed during creation of intervention assignment",
                e,
                KlassMethodLocation(self.MODULE, "_intervention_assignment_extensions"),
            )
            return []

    def _build_characteristics(self, data: StudyDesignInput) -> list[Code]:
        """Site distribution, geographic scope and assignment method, each
        one StudyDesign characteristic when stated and decoded; Adaptive
        Design when ``adaptive_design`` is True (False and None add nothing:
        no characteristic is No)."""
        codes = [
            self._encoder.site_distribution(data.site_distribution),
            self._encoder.site_geographic_scope(data.site_geographic_scope),
            self._encoder.intervention_assignment_method(
                data.intervention_assignment_method,
                self._stratified(data) is True,
            ),
        ]
        if data.adaptive_design:
            codes.append(
                self._builder.cdisc_code(
                    self.ADAPTIVE_DESIGN["code"], self.ADAPTIVE_DESIGN["decode"]
                )
            )
        return [c for c in codes if c is not None]

    def _build_roles(self, data: StudyDesignInput) -> list[StudyRole]:
        """Blinded roles (masked) and committees, as StudyRoles.

        ``appliesToIds`` is set by ``StudyAssembler`` once the StudyVersion
        exists, as for the identification roles.
        """
        roles: list[StudyRole] = []
        for code, label, masking in self._stated_roles(data):
            role = self._create(
                StudyRole,
                {
                    "name": f"DESIGN_ROLE_{len(roles) + 1}",
                    "label": label.strip(),
                    "code": code,
                    "masking": masking,
                },
            )
            if role:
                roles.append(role)
        return roles

    def _stated_roles(
        self, data: StudyDesignInput
    ) -> Iterator[tuple[Code, str, Masking | None]]:
        """The code, label and masking of each role the input states. One whose
        text the encoder does not know is warned there and left out."""
        for text in data.blinded_roles:
            code = self._encoder.blinded_role(text)
            if code:
                masking = self._create(
                    Masking, {"text": f"{code.decode} blinded", "isMasked": True}
                )
                yield code, text, masking
        for text in data.independent_committees:
            code = self._encoder.independent_committee(text)
            if code:
                yield code, text, None
        for text in data.other_committees:
            if (
                text.strip()
                and self._encoder._normalise_label(text)
                not in self._encoder.NOT_APPLICABLE
            ):
                code = self._builder.cdisc_code(
                    self.OTHER_COMMITTEE["code"], self.OTHER_COMMITTEE["decode"]
                )
                yield code, text, None

    def _create(self, klass, params: dict):
        try:
            return self._builder.create(klass, params)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of {klass.__name__}",
                e,
                KlassMethodLocation(self.MODULE, "_create"),
            )
            return None

    def _set_participation_duration(
        self,
        duration: AdministrationDurationInput | None,
        timelines: list[ScheduleTimeline],
    ) -> None:
        """Planned duration of trial participation -> main timeline."""
        if duration is None or not (duration.quantity or duration.will_vary):
            return
        main = next((t for t in timelines if t.mainTimeline), None)
        if main is None:
            self._errors.warning(
                "Planned duration of trial participation supplied but there is no "
                "main timeline to hold it; not recorded",
                KlassMethodLocation(self.MODULE, "_set_participation_duration"),
            )
            return
        main.plannedDuration = self._quantities.duration(duration)

    @property
    def roles(self) -> list[StudyRole]:
        return self._roles

    # Provenance for a defaulted ``model``. Emitted only when the assembler
    # had to default it; a design whose model was decoded from the caller's
    # input carries no attribute, which is what every design carried before.
    MODEL_NOT_SUPPLIED = "defaulted: no intervention model supplied"
    MODEL_NOT_DECODED = "defaulted: intervention model not decoded: "

    def _model_extensions(self, text: str | None) -> list[ExtensionAttribute]:
        """Why ``model`` holds the value it does, as a d4k extension attribute.

        Returns an empty list for input the encoder decodes — the common case,
        and the one that must not fire. A stated label that does not decode is
        reported with the label, because "the caller said something we could
        not read" is a different fact from "the caller said nothing".
        """
        try:
            if not (text or "").strip():
                value = self.MODEL_NOT_SUPPLIED
            elif self._encoder.decodes_intervention_model(text):
                return []
            else:
                value = self.MODEL_NOT_DECODED + text.strip()
            return [
                self._builder.create(
                    ExtensionAttribute, {"url": IMP_EXT_URL, "valueString": value}
                )
            ]
        except Exception as e:
            self._errors.exception(
                "Failed during creation of intervention model provenance",
                e,
                KlassMethodLocation(self.MODULE, "_model_extensions"),
            )
            return []

    # Provenance for a synthesised epoch, and its name / label.
    EPOCH_SYNTHESISED = (
        "synthesised: no epochs supplied; holds the arm to intervention link"
    )
    SYNTHESISED_EPOCH_LABEL = "Treatment Epoch"

    def _synthesised_epochs(
        self,
        data: StudyDesignInput,
        arms_by_name: dict[str, StudyArm],
        interventions_by_name: dict[str, StudyIntervention],
    ) -> list[StudyEpoch]:
        """One Treatment Epoch when arms name interventions and no epoch exists.

        USDM links an arm to its interventions only through
        ``StudyCell`` → ``StudyElement``, and ``StudyCell.epochId`` is
        required. A source that states arm → intervention with no schedule
        (an M11 FHIR import, an extraction without an SoA) would otherwise
        get no cells and lose the link. The epoch makes the arm×epoch grid,
        and ``_wire_arm_interventions`` then places each arm's element on it.

        Called only when the timeline build made no epochs. Fires only when
        the input has no explicit cells and no explicit elements, and at
        least one built arm names an intervention that resolves. Explicit
        elements are authoritative and are only checked for reachability, so
        they are left alone.

        The epoch carries ``EPP_EXT_URL``: its type, Treatment Epoch, is the
        type every built epoch has, so the extension is the only marker that
        it was not stated.
        """
        if data.cells or data.elements:
            return []
        wanted = any(
            arm.name in arms_by_name
            and any(name in interventions_by_name for name in arm.intervention_names)
            for arm in data.arms
        )
        if not wanted:
            return []
        try:
            extension = self._builder.create(
                ExtensionAttribute,
                {"url": EPP_EXT_URL, "valueString": self.EPOCH_SYNTHESISED},
            )
            epoch = self._builder.create(
                StudyEpoch,
                {
                    "name": self._label_to_name(self.SYNTHESISED_EPOCH_LABEL),
                    "description": None,
                    "label": self.SYNTHESISED_EPOCH_LABEL,
                    "type": self._builder.klass_and_attribute_value(
                        StudyEpoch, "type", "Treatment Epoch"
                    ),
                    "extensionAttributes": [extension] if extension else [],
                },
            )
            if epoch is None:
                return []
            self._errors.info(
                "No epochs supplied; synthesised one Treatment Epoch to hold "
                "the arm to intervention link",
                KlassMethodLocation(self.MODULE, "_synthesised_epochs"),
            )
            return [epoch]
        except Exception as e:
            self._errors.exception(
                "Failed during synthesis of the treatment epoch",
                e,
                KlassMethodLocation(self.MODULE, "_synthesised_epochs"),
            )
            return []

    @property
    def study_design(self) -> InterventionalStudyDesign:
        return self._study_design

    @property
    def study_interventions(self) -> list[StudyIntervention]:
        """Interventions assembled here — consumed by ``StudyAssembler`` for
        placement on ``StudyVersion.studyInterventions`` (the canonical home
        for ``StudyIntervention`` objects in the USDM v4 model).
        """
        return self._study_interventions

    @property
    def administrable_products(self) -> list[AdministrableProduct]:
        """Products assembled here — consumed by ``StudyAssembler`` for
        placement on ``StudyVersion.administrableProducts`` (their canonical
        home), mirroring how ``study_interventions`` flows.
        """
        return self._administrable_products

    @property
    def medical_devices(self) -> list[MedicalDevice]:
        """Devices assembled here — consumed by ``StudyAssembler`` for
        placement on ``StudyVersion.medicalDevices``, as products are.
        """
        return self._medical_devices

    # ------------------------------------------------------------------
    # StudyElement
    # ------------------------------------------------------------------

    def _build_elements(
        self,
        items: list[ElementInput],
        interventions_by_name: dict[str, StudyIntervention],
    ) -> dict[str, StudyElement]:
        """Build one ``StudyElement`` per input item; return ``{name: obj}``.

        ``intervention_names`` are resolved to intervention ids.
        """
        result: dict[str, StudyElement] = {}
        for item in items:
            try:
                params = {
                    "name": self._label_to_name(item.name),
                    "label": item.label or item.name,
                    "description": item.description,
                    "studyInterventionIds": self._intervention_ids(
                        f"Element '{item.name}'",
                        item.intervention_names,
                        interventions_by_name,
                    ),
                }
                obj = self._builder.create(StudyElement, params)
                if obj is not None:
                    result[item.name] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of element '{item.name}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_elements"),
                )
        return result

    def _intervention_ids(
        self,
        owner: str,
        names: list[str],
        interventions_by_name: dict[str, StudyIntervention],
    ) -> list[str]:
        """The ids of the interventions ``owner`` names. A name with no built
        intervention is warned and skipped."""
        ids: list[str] = []
        for name in names:
            intervention = interventions_by_name.get(name)
            if intervention is None:
                self._errors.warning(
                    f"{owner} references undeclared intervention '{name}'; "
                    "skipping reference.",
                    KlassMethodLocation(self.MODULE, "_intervention_ids"),
                )
                continue
            ids.append(intervention.id)
        return ids

    # ------------------------------------------------------------------
    # StudyArm
    # ------------------------------------------------------------------

    def _build_arms(self, items: list[ArmInput]) -> dict[str, StudyArm]:
        """Build one ``StudyArm`` per input item; return ``{name: obj}``.

        ``populationIds`` is seeded empty here and finalised in
        ``_wire_cohorts_to_arms`` once cohort ids are known.
        """
        result: dict[str, StudyArm] = {}
        for item in items:
            try:
                # Build a fresh dataOriginType Code per arm. Sharing one
                # Code instance across arms produces the same ``id`` at
                # every arm's ``dataOriginType`` path, which DDF00083 /
                # CORE-001015 flag as a uniqueness violation.
                data_origin_type = self._builder.cdisc_code(
                    self.DATA_ORIGIN_TYPE_CODE, self.DATA_ORIGIN_TYPE_DECODE
                )
                params = {
                    "name": self._label_to_name(item.name),
                    "label": item.label or item.name,
                    "description": item.description or item.label or item.name,
                    "type": self._encoder.arm_type(item.type),
                    "dataOriginDescription": item.description,
                    "dataOriginType": data_origin_type,
                    "populationIds": [],
                }
                obj = self._builder.create(StudyArm, params)
                if obj is not None:
                    result[item.name] = obj
            except Exception as e:
                self._errors.exception(
                    f"Failed during creation of arm '{item.name}'",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_arms"),
                )
        return result

    # ------------------------------------------------------------------
    # StudyCell
    # ------------------------------------------------------------------

    def _build_cells(
        self,
        items: list[CellInput],
        arms_by_name: dict[str, StudyArm],
        elements_by_name: dict[str, StudyElement],
        epochs: list[StudyEpoch],
    ) -> list[StudyCell]:
        """Build ``StudyCell``s from explicit input, or synthesise a full
        arm×epoch grid when ``items`` is empty but arms and epochs exist.

        Name lookups for arm / epoch / element are case-insensitive to match
        the ``_add_epochs`` convention in ``TimelineAssembler``.
        """
        if not items and arms_by_name and epochs:
            return self._synthesise_cell_grid(arms_by_name, epochs)

        # Case-insensitive lookup helpers.
        arms_ci = {name.upper(): arm for name, arm in arms_by_name.items()}
        elements_ci = {name.upper(): el for name, el in elements_by_name.items()}
        epochs_ci = {(epoch.label or "").upper(): epoch for epoch in epochs}

        result: list[StudyCell] = []
        for item in items:
            try:
                arm = arms_ci.get(item.arm.upper())
                epoch = epochs_ci.get(item.epoch.upper())
                if arm is None:
                    self._errors.warning(
                        f"Cell references unknown arm '{item.arm}'; skipping.",
                        KlassMethodLocation(self.MODULE, "_build_cells"),
                    )
                    continue
                if epoch is None:
                    self._errors.warning(
                        f"Cell ({item.arm}, {item.epoch}) references unknown "
                        f"epoch '{item.epoch}'; skipping.",
                        KlassMethodLocation(self.MODULE, "_build_cells"),
                    )
                    continue
                element_ids: list[str] = []
                for ref in item.elements:
                    element = elements_ci.get(ref.upper())
                    if element is None:
                        # Declared (StudyDesignInput checks that) but not built.
                        self._errors.warning(
                            f"Cell ({item.arm}, {item.epoch}) references "
                            f"unknown element '{ref}'; skipping reference.",
                            KlassMethodLocation(self.MODULE, "_build_cells"),
                        )
                        continue
                    element_ids.append(element.id)
                cell = self._builder.create(
                    StudyCell,
                    {
                        "armId": arm.id,
                        "epochId": epoch.id,
                        "elementIds": element_ids,
                    },
                )
                if cell is not None:
                    result.append(cell)
            except Exception as e:
                self._errors.exception(
                    "Failed during creation of cell",
                    e,
                    KlassMethodLocation(self.MODULE, "_build_cells"),
                )
        return result

    def _synthesise_cell_grid(
        self,
        arms_by_name: dict[str, StudyArm],
        epochs: list[StudyEpoch],
    ) -> list[StudyCell]:
        """Create the default arm×epoch grid with empty element lists.

        Kept behind a named helper because the caller logic ("arms exist
        but cells don't") is easier to read when the branch is a single
        line.
        """
        cells: list[StudyCell] = []
        for arm in arms_by_name.values():
            for epoch in epochs:
                try:
                    cell = self._builder.create(
                        StudyCell,
                        {
                            "armId": arm.id,
                            "epochId": epoch.id,
                            "elementIds": [],
                        },
                    )
                    if cell is not None:
                        cells.append(cell)
                except Exception as e:
                    self._errors.exception(
                        "Failed during synthesis of arm×epoch cell",
                        e,
                        KlassMethodLocation(self.MODULE, "_synthesise_cell_grid"),
                    )
        return cells

    # ------------------------------------------------------------------
    # Arm → intervention wiring
    # ------------------------------------------------------------------

    def _wire_arm_interventions(
        self,
        data: StudyDesignInput,
        arms_by_name: dict[str, StudyArm],
        interventions_by_name: dict[str, StudyIntervention],
        elements_by_name: dict[str, StudyElement],
        cells: list[StudyCell],
    ) -> None:
        """Encode ``ArmInput.intervention_names`` into the design.

        The API ``StudyArm`` has no intervention reference; USDM expresses
        arm → intervention through cell → element → ``studyInterventionIds``.
        Two modes:

        - The input declared explicit elements: those are authoritative.
          Each arm's named interventions are checked for reachability via
          the arm's cells and a warning is raised for any that are not —
          no mutation.
        - No explicit elements (the common extraction path): one element
          per arm (``EL-<ARM>``) is synthesised to carry the resolved
          intervention ids and attached to every one of the arm's cells.
          With no cells (no epochs available) the element is still created
          on the design so the linkage survives, just without cell
          placement.
        """
        for item in data.arms:
            arm = arms_by_name.get(item.name)
            if arm is None:
                continue  # Arm creation already failed and was logged.
            intervention_ids = self._intervention_ids(
                f"Arm '{item.name}'", item.intervention_names, interventions_by_name
            )
            if not intervention_ids:
                continue
            arm_cells = [c for c in cells if c.armId == arm.id]
            if data.elements:
                self._check_arm_intervention_reachability(
                    item.name, intervention_ids, arm_cells, elements_by_name
                )
            else:
                self._attach_arm_element(
                    item.name, arm_cells, intervention_ids, elements_by_name
                )

    def _check_arm_intervention_reachability(
        self,
        arm_name: str,
        intervention_ids: list[str],
        arm_cells: list[StudyCell],
        elements_by_name: dict[str, StudyElement],
    ) -> None:
        """Explicit-elements mode: verify, never mutate.

        An arm's named interventions should already be reachable through
        its cells' elements; anything unreachable indicates inconsistent
        input worth surfacing.
        """
        elements_by_id = {e.id: e for e in elements_by_name.values()}
        reachable: set[str] = set()
        for cell in arm_cells:
            for element_id in cell.elementIds:
                element = elements_by_id.get(element_id)
                if element is not None:
                    reachable.update(element.studyInterventionIds)
        missing = [i for i in intervention_ids if i not in reachable]
        if missing:
            self._errors.warning(
                f"Arm '{arm_name}' names {len(missing)} intervention(s) not "
                f"reachable through its cells' elements; explicit elements "
                f"are authoritative — check the element definitions.",
                KlassMethodLocation(
                    self.MODULE, "_check_arm_intervention_reachability"
                ),
            )

    def _attach_arm_element(
        self,
        arm_name: str,
        arm_cells: list[StudyCell],
        intervention_ids: list[str],
        elements_by_name: dict[str, StudyElement],
    ) -> None:
        """Synthesise the per-arm element and place it on the arm's cells."""
        try:
            element_name = f"EL-{self._label_to_name(arm_name)}"
            element = self._builder.create(
                StudyElement,
                {
                    "name": element_name,
                    "label": f"{arm_name} interventions",
                    "description": f"Interventions administered in arm '{arm_name}'",
                    "studyInterventionIds": intervention_ids,
                },
            )
            if element is None:
                return
            elements_by_name[element_name] = element
            for cell in arm_cells:
                if element.id not in cell.elementIds:
                    cell.elementIds.append(element.id)
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of arm element for '{arm_name}'",
                e,
                KlassMethodLocation(self.MODULE, "_attach_arm_element"),
            )

    # ------------------------------------------------------------------
    # Cohort → arm wiring
    # ------------------------------------------------------------------

    def _wire_cohorts_to_arms(
        self,
        population_assembler: PopulationAssembler,
        arms_by_name: dict[str, StudyArm],
    ) -> None:
        """Append each cohort id onto the arms named in its ``arm_names``.

        The PopulationAssembler keeps the input cohorts so the arm mapping
        can be reconstructed here — the API-level ``StudyCohort`` does not
        carry a back-reference to arms, so wiring has to live at a point with
        visibility into both sides of the cross-reference.
        """
        cohort_objs = {c.name: c for c in population_assembler.cohorts}
        arms_ci = {name.upper(): arm for name, arm in arms_by_name.items()}
        for raw in population_assembler.raw_cohorts:
            cohort = cohort_objs.get(self._label_to_name(raw.name))
            if cohort is None:
                continue
            for arm_name in raw.arm_names:
                arm = arms_ci.get(arm_name.upper())
                if arm is None:
                    self._errors.warning(
                        f"Cohort '{raw.name}' references unknown arm "
                        f"'{arm_name}'; skipping reference.",
                        KlassMethodLocation(self.MODULE, "_wire_cohorts_to_arms"),
                    )
                    continue
                if cohort.id not in arm.populationIds:
                    arm.populationIds.append(cohort.id)
