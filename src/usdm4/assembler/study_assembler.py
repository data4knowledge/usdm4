import re
from uuid import uuid4
from simple_error_log.errors import Errors
from simple_error_log.error_location import KlassMethodLocation
from usdm4.assembler.base_assembler import BaseAssembler
from usdm4.assembler.encoder import Encoder
from usdm4.assembler.identification_assembler import IdentificationAssembler
from usdm4.assembler.document_assembler import DocumentAssembler
from usdm4.assembler.amendments_assembler import AmendmentsAssembler
from usdm4.assembler.design_assemblers import DesignAssemblers
from usdm4.assembler.schema.study_schema import (
    SafetyEventReportingInput,
    StudyInput,
    StudyName,
)
from usdm4.builder.builder import Builder
from usdm4.api.study import Study
from usdm4.api.study_role import StudyRole
from usdm4.api.study_version import (
    StudyVersion,
    CS_EXT_URL,
    OV_EXT_URL,
    CC_EXT_URL,
    CN_EXT_URL,
    MECDL_EXT_URL,
    SSL_EXT_URL,
    SAL_EXT_URL,
    PADL_EXT_URL,
)
from usdm4.api.geographic_scope import GeographicScope
from usdm4.api.governance_date import GovernanceDate
from usdm4.api.extension import ExtensionAttribute, ExtensionClass
from usdm4.api.extensions_d4k import (
    SER_EXT_URL,
    SERC_EXT_URL,
    SERT_EXT_URL,
    SER_TEXT_URLS,
)


class StudyAssembler(BaseAssembler):
    """
    Builds the top-level ``Study`` and its ``StudyVersion`` from a validated
    ``StudyInput`` and what the other assemblers built.
    """

    MODULE = "usdm4.assembler.study_assembler.StudyAssembler"

    def __init__(self, builder: Builder, errors: Errors):
        """
        Initialize the StudyAssembler.

        Args:
            builder (Builder): The builder instance for creating USDM objects
            errors (Errors): Error handling instance for logging issues
        """
        super().__init__(builder, errors)
        self._encoder = Encoder(builder, errors)
        self.clear()

    def clear(self):
        self._study: Study | None = None

    def execute(
        self,
        data: StudyInput,
        identification_assembler: IdentificationAssembler,
        document_assembler: DocumentAssembler,
        amendments_assembler: AmendmentsAssembler,
        designs: list[DesignAssemblers],
    ) -> None:
        """
        Creates the top-level Study object and its associated StudyVersion.

        Args:
            data (StudyInput): The validated core study information.
            identification_assembler (IdentificationAssembler): Assembler containing study
                identifiers, titles, roles and organization information
            document_assembler (DocumentAssembler): Assembler containing the protocol document
            amendments_assembler (AmendmentsAssembler): Assembler containing the amendments
            designs (list[DesignAssemblers]): The assemblers of each study
                design, in design order (GitHub 108). What a design builds
                that lives on the StudyVersion (criterion items,
                interventions, products, devices, conditions, BCs, roles) is
                gathered from every design.

        Returns:
            None: The created study is exposed via the ``study`` property.
        """
        self.clear()
        try:
            approval_date = self._create_date(data.sponsor_approval_date)
            study_version = self._builder.create(
                StudyVersion,
                {
                    "versionIdentifier": data.version,
                    "rationale": data.rationale,
                    # Dates about the study version. The document's own dates
                    # stay on the document version.
                    "dateValues": [approval_date] if approval_date else [],
                    "extensionAttributes": self._extensions(
                        data,
                        identification_assembler,
                        amendments_assembler,
                        approval_date,
                    ),
                    "titles": identification_assembler.titles,
                    "studyIdentifiers": identification_assembler.identifiers,
                    "organizations": identification_assembler.organizations,
                    "documentVersionIds": [document_assembler.document_version.id]
                    if document_assembler.document_version
                    else [],
                    "narrativeContentItems": document_assembler.contents,
                    "amendments": amendments_assembler.amendments,
                    **self._design_params(designs, identification_assembler.roles),
                },
            )
            if study_version is not None:
                self._apply_roles(study_version, designs)
            study_name, study_label = self._get_study_name_label(data.name)
            self._study = self._builder.create(
                Study,
                {
                    "id": uuid4(),
                    "name": study_name,
                    "label": study_label,
                    "description": "The top-level study container",
                    "versions": [study_version],
                    "documentedBy": [document_assembler.document]
                    if document_assembler.document
                    else [],
                },
            )
        except Exception as e:
            location = KlassMethodLocation(self.MODULE, "execute")
            self._errors.exception("Failed during creation of study", e, location)

    def _design_params(
        self, designs: list[DesignAssemblers], identification_roles: list[StudyRole]
    ) -> dict:
        """The study designs, and what each builds that lives on the
        StudyVersion because a design holds only references to it."""

        def gather(read) -> list:
            return [x for design in designs for x in read(design)]

        return {
            "studyDesigns": [d.study_design.study_design for d in designs],
            "eligibilityCriterionItems": gather(lambda d: d.population.criteria_items),
            "conditions": gather(lambda d: d.timeline.conditions),
            "biomedicalConcepts": gather(lambda d: d.timeline.biomedical_concepts),
            "bcSurrogates": gather(lambda d: d.timeline.biomedical_concept_surrogates),
            "studyInterventions": gather(lambda d: d.study_design.study_interventions),
            "administrableProducts": gather(
                lambda d: d.study_design.administrable_products
            ),
            "medicalDevices": gather(lambda d: d.study_design.medical_devices),
            "roles": self._merge_roles(
                identification_roles, gather(lambda d: d.study_design.roles)
            ),
        }

    def _apply_roles(
        self, study_version: StudyVersion, designs: list[DesignAssemblers]
    ) -> None:
        """Set what each role applies to, now the StudyVersion has an id.

        Every role must apply to a version or to designs (DDF00189), and the
        sponsor role to a version (DDF00203), so a role applies to the version.
        The exception, in a study with several designs (GitHub 108), is a role
        one design's input stated (blinded roles, committees): it applies to
        that design.
        """
        design_ids = {}
        if len(designs) > 1:
            # Every design was built: a failed one would have failed the
            # StudyVersion.
            design_ids = {
                role.id: design.study_design.study_design.id
                for design in designs
                for role in design.study_design.roles
            }
        for role in study_version.roles:
            role.appliesToIds = [design_ids.get(role.id, study_version.id)]

    @property
    def study(self) -> Study:
        return self._study

    def _extensions(
        self,
        data: StudyInput,
        identification_assembler: IdentificationAssembler,
        amendments_assembler: AmendmentsAssembler,
        approval_date: GovernanceDate | None,
    ) -> list[ExtensionAttribute]:
        """The extensions on the StudyVersion, one for each value there is. The
        sponsor approval text is held as the approval location when it is not a
        date."""
        texts = [
            (SAL_EXT_URL, None if approval_date else data.sponsor_approval_date),
            (CS_EXT_URL, data.confidentiality),
            (OV_EXT_URL, data.original_protocol),
            (CC_EXT_URL, identification_assembler.compound_codes),
            (CN_EXT_URL, identification_assembler.compound_names),
            (SSL_EXT_URL, identification_assembler.sponsor_signatory_location),
            (
                MECDL_EXT_URL,
                identification_assembler.medical_expert_contact_details_location,
            ),
            (PADL_EXT_URL, amendments_assembler.prior_amendments_location),
        ]
        result = [self._create_extension(url, text) for url, text in texts if text]
        return [
            extension for extension in result if extension
        ] + self._safety_event_reporting_extensions(data.safety_event_reporting)

    def _create_extension(self, url: str, text: str) -> ExtensionAttribute | None:
        """The text as an extension. The original protocol answer is a boolean."""
        value = (
            {"valueBoolean": self._encoder.to_boolean(text)}
            if url == OV_EXT_URL
            else {"valueString": text}
        )
        try:
            return self._builder.create(ExtensionAttribute, {"url": url, **value})
        except Exception as e:
            self._errors.exception(
                f"Failed during creation of extension '{url}'",
                e,
                KlassMethodLocation(self.MODULE, "_create_extension"),
            )
            return None

    def _safety_event_reporting_extensions(
        self, rows: list[SafetyEventReportingInput]
    ) -> list[ExtensionAttribute]:
        """The M11 9.2 reporting table as one SER_EXT_URL extension per row, or
        none when there are no rows (GitHub 109)."""
        try:
            result = [self._safety_event_row(row) for row in rows]
            return [extension for extension in result if extension]
        except Exception as e:
            self._errors.exception(
                "Failed during creation of safety event reporting",
                e,
                KlassMethodLocation(self.MODULE, "_safety_event_reporting_extensions"),
            )
            return []

    def _safety_event_row(
        self, row: SafetyEventReportingInput
    ) -> ExtensionAttribute | None:
        """One row as a SER_EXT_URL extension whose value is a SERC_EXT_URL
        extension class holding the event type and an attribute per stated
        column. A row with a blank event type is warned and dropped: the event
        type is required."""
        location = KlassMethodLocation(self.MODULE, "_safety_event_row")
        texts = {name: getattr(row, name).strip() for name in SER_TEXT_URLS}
        event_type = row.event_type.strip()
        if not event_type:
            self._errors.warning(
                f"Safety event reporting row has no event type; not recorded: {texts}",
                location=location,
            )
            return None
        code, other = self._encoder.safety_event_type(event_type)
        given = texts["other_event_type"]
        if given and (other or code.code != "C17649"):
            self._errors.warning(
                f"Other event type '{given}' stated but the event type "
                f"'{event_type}' is not Other; not recorded",
                location=location,
            )
            texts["other_event_type"] = ""
        if other:
            texts["other_event_type"] = other
        values = [(SERT_EXT_URL, "valueCode", self._base_code(code))]
        values += [
            (url, "valueString", texts[name])
            for name, url in SER_TEXT_URLS.items()
            if texts[name]
        ]
        attributes = [
            self._builder.create(ExtensionAttribute, {"url": url, name: value})
            for url, name, value in values
        ]
        row_class = self._builder.create(
            ExtensionClass,
            {
                "url": SERC_EXT_URL,
                "extensionAttributes": [x for x in attributes if x],
            },
        )
        return self._builder.create(
            ExtensionAttribute,
            {"url": SER_EXT_URL, "valueExtensionClass": row_class},
        )

    def _create_date(self, text: str) -> GovernanceDate | None:
        """The sponsor approval date, or ``None`` when the text is not a date."""
        location = KlassMethodLocation(self.MODULE, "_create_date")
        try:
            date = self._encoder.to_date(text)
            if date is None:
                self._errors.warning("No sponsor approval date detected", location)
                return None
            type_code = self._builder.cdisc_code("C71476", "Approval Date")
            global_code = self._builder.cdisc_code("C68846", "Global")
            scope = self._builder.create(GeographicScope, {"type": global_code})
            return self._builder.create(
                GovernanceDate,
                {
                    "name": "SPONSOR-APPROVAL-DATE",
                    "type": type_code,
                    "dateValue": date,
                    "geographicScopes": [scope],
                },
            )
        except Exception as e:
            self._errors.exception(
                "Failed during creation of governance date", e, location
            )
            return None

    SPONSOR_ROLE = "C70793"

    def _merge_roles(
        self, identification_roles: list[StudyRole], design_roles: list[StudyRole]
    ) -> list[StudyRole]:
        """Identification roles plus the M11 1.1.2 design roles.

        A blinded design role whose code matches an identification role
        with no masking (e.g. the sponsor) puts its masking on that role
        instead of adding a second role with the same code. A blinded
        sponsor with no sponsor role to mask is dropped with a warning: the
        sponsor role belongs to the sponsor organisation (DDF00201 /
        DDF00202), which only the identification input creates.
        """
        roles = list(identification_roles)
        for role in design_roles:
            if role.masking is not None:
                existing = next(
                    (
                        r
                        for r in roles
                        if r.masking is None and r.code.code == role.code.code
                    ),
                    None,
                )
                if existing is not None:
                    existing.masking = role.masking
                    continue
                if role.code.code == self.SPONSOR_ROLE:
                    self._errors.warning(
                        "Blinded role 'Sponsor' supplied but there is no sponsor "
                        "role to mask; not recorded",
                        KlassMethodLocation(self.MODULE, "_merge_roles"),
                    )
                    continue
            roles.append(role)
        return roles

    def _get_study_name_label(self, data: StudyName) -> tuple[str, str]:
        """The name and label of the study, from the first of its identifier,
        acronym and compound code that is stated."""
        label = data.identifier or data.acronym or data.compound_code
        if not label:
            return "", ""
        name = re.sub(r"[\W_]+", "", label.upper())
        self._errors.info(
            f"Study name set to '{name}'",
            location=KlassMethodLocation(self.MODULE, "_get_study_name_label"),
        )
        return name, label
